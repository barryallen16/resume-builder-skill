#!/usr/bin/env python3
"""
scripts/pipeline.py

Unified execution pipeline for ATS resume generation, automated verification,
and durable application recording.

Replaces multi-turn manual tool-calling with a single automated pass:
  1. Compiles ATS-safe .docx and .pdf (via build_resume_docx).
  2. Deterministically verifies page budget (target 1 page) with 0 vision tokens.
  3. Audits keyword coverage and detects excluded skill leaks.
  4. Verifies PDF text-layer hyphenation survival (ats_hyphen_check).
  5. Records application to persistent index and stores artifacts (resume_store).
  6. Archives PDF to candidate's dated Desktop folder (~/Desktop/resume-applications/<DD>-<mmm>/).
  7. Preserves .docx, .md, .txt, JSON, and companion files under ~/Desktop/resume-applications/temp/<DD>-<mmm>/.
  8. Syncs with Grey Matter web tracker (graceful if offline).

Usage:
    # 1. Pre-draft check (duplicate check & candidate history summary)
    python3 scripts/pipeline.py check --company "Acme Corp" --role "Backend Engineer"

    # 2. Complete compilation, verification, and recording pipeline
    python3 scripts/pipeline.py run --content resume_content.json --jd job_description.txt \\
        --company "Acme Corp" --role "Backend Engineer"
"""

import argparse
import contextlib
import datetime
import json
import math
import os
import re
import shutil
import subprocess
import sys

from typing import Optional

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import axi  # noqa: E402
import keyword_audit  # noqa: E402
import resume_store  # noqa: E402
from tracker_push import friendly_stem  # noqa: E402

DESCRIPTION = "Unified resume compilation, automated layout check, audit, and recording pipeline"

_HOME_RESUME_DATA = os.path.expanduser(os.path.join("~", "resume_data"))
DEFAULT_DATA_DIR = os.environ.get("RESUME_DATA_DIR") or (
    _HOME_RESUME_DATA
    if os.path.isfile(os.path.join(_HOME_RESUME_DATA, "profile.json"))
    else "resume_data"
)
DEFAULT_DEST_DIR = os.path.join(os.path.expanduser("~"), "Desktop", "resume-applications")


def get_pdf_page_count(pdf_path: str) -> int:
    """Extract page count from PDF using pdfinfo or regex fallback.

    Requires zero vision/multimodal tokens.
    """
    if not os.path.exists(pdf_path):
        return 0
    # Try pdfinfo first if installed
    try:
        res = subprocess.run(["pdfinfo", pdf_path], capture_output=True, text=True, timeout=5)
        if res.returncode == 0:
            for line in res.stdout.splitlines():
                if line.startswith("Pages:"):
                    return int(line.split(":")[1].strip())
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass

    # Pure Python regex fallback
    try:
        with open(pdf_path, "rb") as f:
            data = f.read()
        matches = re.findall(rb"/Type\s*/Pages.*?/Count\s+(\d+)", data, re.DOTALL)
        if matches:
            return int(matches[0])
        pages = re.findall(rb"/Type\s*/Page\b", data)
        if pages:
            return len(pages)
    except Exception:
        pass
    return 1


def check_hyphen_survival(content_path: str, pdf_path: str):
    """Run ats_hyphen_check logic and return list of broken hyphenated words."""
    try:
        cmd = [sys.executable, os.path.join(_HERE, "ats_hyphen_check.py"), "--content", content_path, "--pdf", pdf_path]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            lines = [line.strip() for line in res.stdout.splitlines() if line.strip()]
            return lines
    except Exception:
        pass
    return []


def run_signal_audit(content_path: str, profile_path: Optional[str] = None) -> Optional[str]:
    if not profile_path or not os.path.exists(profile_path):
        return None
    cmd = [
        sys.executable,
        os.path.join(_HERE, "signal_audit.py"),
        "--content", content_path,
        "--profile", profile_path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        return res.stdout or res.stderr or "Missing crown-jewel benchmarks."
    return None


_ML_TITLE_RE = re.compile(
    r"\b(?:ai|ml|machine\s+learning|deep\s+learning|nlp|llm|data\s+scientist|"
    r"research|compiler|applied\s+scientist|computer\s+vision|generative)\b",
    re.IGNORECASE,
)

_ML_BODY_TERMS = (
    "pytorch", "tensorflow", "scikit-learn", "huggingface", "transformers",
    "llm", "rag", "fine-tuning", "fine tuning", "machine learning",
    "deep learning", "nlp", "computer vision", "mlir", "llvm", "compiler",
    "tokenizer", "embedding", "evals",
)


def classify_jd_category(jd_text: str, role: str = "") -> str:
    """Classify target JD as 'research_ml' or 'engineering'."""
    if role and _ML_TITLE_RE.search(role):
        return "research_ml"
    low = jd_text.lower()
    hits = sum(1 for term in _ML_BODY_TERMS if keyword_audit.count_occurrences(low, term) > 0)
    return "research_ml" if hits >= 3 else "engineering"


_BATCH_PHRASE_RE = re.compile(
    r"(?:class\s+of|batch(?:\s+of)?|graduat(?:e|ing|ion)(?:\s+in|\s+year)?|"
    r"pass[- ]?outs?|only\s+for|open\s+to)\s*(?:in|:)?\s*"
    r"((?:20\d{2})(?:\s*(?:/|,|\bor\b|\band\b|-)\s*20\d{2})*)"
    r"|\b(20\d{2})\s+(?:batch|pass[- ]?outs?|graduat(?:es?|ing))\b",
    re.IGNORECASE,
)

_INDIA_HINTS = (
    "india", "chennai", "bengaluru", "bangalore", "hyderabad", "mumbai",
    "pune", "delhi", "noida", "gurgaon", "coimbatore", "tamil nadu",
    "karnataka", "maharashtra", "kolkata",
)

_US_ONLY_RE = re.compile(
    r"(?:legally\s+(?:eligible|authorized)\s+to\s+work\s+in\s+the\s+u\.?s\.?|"
    r"work\s+authorization\s+(?:for|in)\s+the\s+(?:u\.?s\.?|united\s+states)|"
    r"must\s+reside\s+in\s+the\s+(?:u\.?s\.?|united\s+states)|"
    r"u\.?s\.?\s+citizens?\s+only|u\.?s\.?\s+persons?\s+only|"
    r"remote,\s*usa\b|remote\s*\(\s*u\.?s\.?(?:a)?\s*(?:only)?\s*\)|"
    r"\bus\s+remote\s+only\b)",
    re.IGNORECASE,
)

_YOE_RE = re.compile(
    r"(?:(?:minimum|min\.?|at\s+least)\s+)?(\d{1,2})\s*"
    r"(?:\+|-\s*\d{1,2}|to\s+\d{1,2})?\s+years?\s+"
    r"(?:of\s+)?(?:[a-z]+\s+){0,4}?(?:experience|industry\s+experience)"
    r"|experience\s*:\s*(\d{1,2})\s*(?:\+|-\s*\d{1,2}|to\s+\d{1,2})?\s+years?",
    re.IGNORECASE,
)

_YOE_WAIVER_RE = re.compile(
    r"fresher|freshers|fresh\s+graduates?|new\s+grad|recent\s+graduates?|may\s+also\s+apply",
    re.IGNORECASE,
)

_CORE_ECOSYSTEMS = (
    ("C# / .NET", (r"\.net\b", r"\basp\.net\b", r"\bc#\b")),
    ("Java / Spring", (r"\bjava\b(?!script)", r"\bspring\s*boot\b", r"\bspring\b")),
    ("Angular", (r"\bangular\b",)),
    ("PowerShell", (r"\bpowershell\b",)),
    ("IIS", (r"\biis\b",)),
    ("SQL Server", (r"\bsql\s+server\b", r"\bt-sql\b", r"\bmssql\b")),
    ("Kubernetes", (r"\bkubernetes\b", r"\bk8s\b")),
    ("Apache Spark", (r"\bapache\s+spark\b", r"\bpyspark\b", r"\bspark\b")),
    ("Tableau", (r"\btableau\b",)),
    ("Power BI", (r"\bpower\s*bi\b",)),
    ("Airflow", (r"\bairflow\b",)),
    ("Kubeflow", (r"\bkubeflow\b",)),
    ("Cloudflare", (r"\bcloudflare\b",)),
    ("AWS Bedrock", (r"\bbedrock\b",)),
    ("GCP Vertex AI", (r"\bvertex\s*ai\b",)),
    ("Go", (r"\bgolang\b", r"\bgo\b(?=\s+(?:developer|engineer|backend|microservices|services|programming))")),
)


def _estimate_experience_months(experience_list: list) -> int:
    today = datetime.date.today()
    cur_ym = today.year * 12 + today.month

    def parse_ym(val: str) -> Optional[int]:
        s = (val or "").strip().lower()
        if not s:
            return None
        if s in ("present", "current", "now"):
            return cur_ym
        m = re.match(r"^(\d{1,2})/(\d{4})$", s)
        if m:
            return int(m.group(2)) * 12 + int(m.group(1))
        m = re.match(r"^(\d{4})$", s)
        if m:
            return int(m.group(1)) * 12 + 6
        return None

    total = 0
    for exp in experience_list or []:
        s_ym = parse_ym(exp.get("start", ""))
        e_ym = parse_ym(exp.get("end", ""))
        if s_ym is not None and e_ym is not None and e_ym >= s_ym:
            total += (e_ym - s_ym) + 1
    return total


def _profile_evidence_text(profile: dict) -> str:
    parts = [profile.get("headline", ""), profile.get("summary", "")]
    for row in profile.get("skills", []) or []:
        parts.extend(row.get("items", []) or [])
    for job in profile.get("experience", []) or []:
        parts.append(job.get("title", ""))
        parts.extend(job.get("bullets", []) or [])
    for proj in profile.get("projects", []) or []:
        parts.append(proj.get("name", ""))
        parts.append(proj.get("description", ""))
        parts.extend(proj.get("tech", []) or [])
        parts.extend(proj.get("bullets", []) or [])
        for bl in (proj.get("facets") or {}).values():
            parts.extend(bl or [])
    for edu in profile.get("education", []) or []:
        parts.append(edu.get("degree", ""))
        parts.extend(edu.get("achievements", []) or [])
    return "\n".join(p for p in parts if p).lower()


def assess_jd_fit(profile: dict, jd_text: str, role: str = "") -> dict:
    """Detect prompt injections, hard eligibility blockers, and unbacked core stack gaps."""
    cleaned_jd, injections = keyword_audit.strip_jd_noise(jd_text)
    role_category = classify_jd_category(cleaned_jd, role)
    blockers = []
    notes = []
    stack_gaps = []

    cand_grads = {
        int(str(e["grad_year"]).strip())
        for e in (profile.get("education") or [])
        if str(e.get("grad_year", "")).strip().isdigit()
    }
    if cand_grads:
        jd_batches = set()
        for m in _BATCH_PHRASE_RE.finditer(cleaned_jd):
            span = m.group(1) or m.group(2) or ""
            jd_batches.update(int(y) for y in re.findall(r"20\d{2}", span))
        if jd_batches and not (cand_grads & jd_batches):
            years_str = "/".join(str(y) for y in sorted(jd_batches))
            blockers.append(
                f"Batch year mismatch: JD targets {years_str}; candidate grad_year is {max(cand_grads)}."
            )

    cand_loc = ((profile.get("contact") or {}).get("location") or "").lower()
    if any(tok in cand_loc for tok in _INDIA_HINTS):
        us_match = _US_ONLY_RE.search(cleaned_jd)
        if us_match:
            blockers.append(f"Location/work-auth blocker for India candidate: '{us_match.group(0).strip()}'.")

    exp_list = profile.get("experience") or []
    total_months = _estimate_experience_months(exp_list)
    cand_years = None if exp_list and total_months == 0 else round(total_months / 12.0, 1)
    if cand_years is not None and (exp_list or profile.get("education") or profile.get("projects")):
        required_yoe = []
        waived_yoe = []
        for m in _YOE_RE.finditer(cleaned_jd):
            num_str = m.group(1) or m.group(2)
            if not num_str:
                continue
            yrs = int(num_str)
            window = cleaned_jd[max(0, m.start() - 25):min(len(cleaned_jd), m.end() + 140)]
            if _YOE_WAIVER_RE.search(window) or ("preferred" in window.lower() and "required" not in window.lower()):
                waived_yoe.append(yrs)
            else:
                required_yoe.append(yrs)
        blocking_yoe = [y for y in required_yoe if y >= 2 and (y - cand_years) >= 1.5]
        if blocking_yoe:
            req = min(blocking_yoe)
            blockers.append(
                f"Experience requirement gap: JD asks for {req}+ years; profile shows ~{cand_years}y ({total_months} months)."
            )
        elif waived_yoe and max(waived_yoe) >= 2:
            notes.append(f"JD mentions {max(waived_yoe)}+ years as preferred with fresh-grad/project exception.")

    if profile.get("skills") or profile.get("projects"):
        prof_text = _profile_evidence_text(profile)
        role_low = (role or "").lower()
        title_gaps = []
        for label, patterns in _CORE_ECOSYSTEMS:
            in_role = any(re.search(pat, role_low, re.IGNORECASE) for pat in patterns)
            jd_hits = sum(len(re.findall(pat, cleaned_jd, re.IGNORECASE)) for pat in patterns)
            if not in_role and jd_hits < 2:
                continue
            in_prof = any(re.search(pat, prof_text, re.IGNORECASE) for pat in patterns)
            if not in_prof:
                stack_gaps.append(label)
                if in_role:
                    title_gaps.append(label)
        if title_gaps:
            blockers.append(f"Role title requires stack absent from profile: {', '.join(title_gaps)}.")
        elif len(stack_gaps) >= 2:
            blockers.append(f"Multiple core JD ecosystems absent from profile: {', '.join(stack_gaps)}.")

    out = {
        "fit_status": "blockers_found" if blockers else "clear",
        "role_category": role_category,
    }
    if blockers:
        out["blockers"] = blockers
    if stack_gaps:
        out["stack_gaps"] = stack_gaps
    if notes:
        out["notes"] = notes
    if injections:
        out["prompt_injections_stripped"] = len(injections)
    return out


def run_keyword_audit(content_path: str, jd_path: str, profile_path: Optional[str] = None):
    """Run keyword_audit and extract key advisory findings."""
    cmd = [
        sys.executable,
        os.path.join(_HERE, "keyword_audit.py"),
        "--content", content_path,
        "--jd", jd_path,
        "--json"
    ]
    if profile_path and os.path.exists(profile_path):
        cmd.extend(["--profile", profile_path])
    try:
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0:
            return json.loads(res.stdout)
    except Exception:
        pass
    return None


def sync_tracker(data_dir: str):
    """Sync to tracker gracefully without crashing the pipeline if unreachable."""
    try:
        cmd = [sys.executable, os.path.join(_HERE, "tracker_push.py"), "--data-dir", data_dir]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        return res.returncode == 0, res.stdout.strip()
    except Exception as e:
        return False, str(e)


# ------------------------------------------------------------------ Subcommands

_DIGEST_STOPWORDS = keyword_audit.STOPWORDS | {
    "re", "vs", "into", "using", "built", "build",
    "agent", "agents", "application", "applications", "audit", "automated",
    "code", "data", "deterministic", "developer", "engineer", "engineering",
    "feature", "features", "file", "files", "github", "json", "linkedin",
    "matching", "model", "models", "open", "optimization", "performance",
    "pipeline", "pipelines", "portfolio", "profile", "project", "projects",
    "real", "resume", "cv", "schema", "service", "services", "skill",
    "skills", "software", "solution", "solutions", "submit", "system",
    "systems", "time", "tool", "tools", "validation", "workflow", "workflows",
}

_DOMAIN_JD_EXPANSIONS = {
    "audio": ("speech", "voice", "whisper", "asr", "transcription"),
    "voice": ("speech", "audio", "whisper", "asr", "transcription"),
    "speech": ("audio", "voice", "whisper", "asr", "transcription"),
    "asr": ("speech", "whisper", "transcription"),
    "etl": ("extraction", "jsonl", "dataset", "ingestion"),
    "warehouse": ("sql", "sqlite", "etl", "analytics"),
    "chatbot": ("rag", "llm", "conversational"),
    "conversational": ("rag", "llm", "speech", "voice"),
}


def _compact_profile_for_jd(profile: dict, jd_text: str, top_n: int = 3) -> dict:
    cleaned_jd, _ = keyword_audit.strip_jd_noise(jd_text)

    def norm_tokens(text: str, expand_domain: bool = False) -> set:
        toks = set()
        for raw in keyword_audit.tokenize(text):
            tl = raw.lower()
            parts = [tl, *re.split(r"[-_/]+", tl)]
            for p in parts:
                if len(p) < 2 or p in _DIGEST_STOPWORDS or p.isdigit():
                    continue
                toks.add(p)
                if p.endswith("s") and len(p) >= 4 and not p.endswith("ss"):
                    stem = p[:-1]
                    if stem not in _DIGEST_STOPWORDS:
                        toks.add(stem)
        expanded = set(toks)
        for t in toks:
            if t in keyword_audit.TECH_SYNONYMS:
                expanded.add(keyword_audit.TECH_SYNONYMS[t])
            if expand_domain and t in _DOMAIN_JD_EXPANSIONS:
                expanded.update(_DOMAIN_JD_EXPANSIONS[t])
        return expanded

    jd_tokens = norm_tokens(cleaned_jd, expand_domain=True)

    digest = {
        k: profile[k]
        for k in ("contact", "headline", "summary", "skills", "excluded_skills", "experience", "education", "awards")
        if profile.get(k)
    }
    projects = profile.get("projects") or []
    if projects:
        proj_tokens = []
        df = {}
        for p in projects:
            tech_toks = set()
            for t in p.get("tech") or []:
                tech_toks |= norm_tokens(t)
            body_text = " ".join(
                [p.get("name", ""), p.get("description", "")]
                + list((p.get("facets") or {}).keys())
                + [b for bl in (p.get("facets") or {}).values() for b in (bl or [])]
                + (p.get("bullets") or [])
                + (p.get("crown_jewels") or [])
            )
            body_toks = norm_tokens(body_text)
            for tok in tech_toks | body_toks:
                df[tok] = df.get(tok, 0) + 1
            proj_tokens.append((p, tech_toks, body_toks))

        n_projs = len(projects)

        def idf(tok: str) -> float:
            return math.log((1.0 + n_projs) / df.get(tok, 1))

        def score_project(tech_toks: set, body_toks: set) -> tuple:
            tech_matched = tech_toks & jd_tokens
            body_matched = (body_toks - tech_toks) & jd_tokens
            score = sum(idf(t) * 1.5 for t in tech_matched) + sum(idf(t) for t in body_matched)
            return (round(score, 6), len(tech_matched), tech_matched | body_matched)

        scored = sorted(
            ((score_project(tech_toks, body_toks), i, p) for i, (p, tech_toks, body_toks) in enumerate(proj_tokens)),
            key=lambda t: (-t[0][0], -t[0][1], t[1]),
        )
        matched, other = [], []
        for rank_pos, ((_, _, all_matched), _, p) in enumerate(scored):
            if rank_pos < top_n:
                entry = dict(p)
                if entry.get("facets"):
                    entry.pop("description", None)
                    entry.pop("bullets", None)
                elif entry.get("bullets"):
                    entry.pop("description", None)
                matched.append(entry)
            else:
                item = {
                    "name": p.get("name", ""),
                    "tech": p.get("tech") or [],
                    "facets": list((p.get("facets") or {}).keys()),
                }
                desc = (p.get("description") or "").strip()
                if desc:
                    item["description"] = desc[:280] + ("..." if len(desc) > 280 else "")
                if len(projects) <= 12:
                    raw_bullets = list(p.get("bullets") or [])
                    if not raw_bullets and p.get("facets"):
                        first_facet = next(iter((p.get("facets") or {}).values()), [])
                        raw_bullets = list(first_facet or [])
                    if raw_bullets:
                        item["bullet_preview"] = [
                            b[:160] + ("..." if len(b) > 160 else "") for b in raw_bullets[:2]
                        ]
                if all_matched:
                    item["jd_hits"] = sorted(all_matched, key=lambda t: (-idf(t), t))[:8]
                if p.get("crown_jewels"):
                    item["crown_jewels"] = p["crown_jewels"]
                if p.get("agent_notes"):
                    item["agent_notes"] = p["agent_notes"]
                other.append(item)
        digest["matched_projects"] = matched
        if other:
            digest["other_projects"] = other
    return digest


def cmd_check(args):
    """Pre-drafting check: verify duplicate status and candidate profile."""
    data_dir = getattr(args, "data_dir", DEFAULT_DATA_DIR)
    index = resume_store.load_json(resume_store.applications_index_path(data_dir), [])
    profile = resume_store.load_json(resume_store.profile_path(data_dir), None)

    out = {
        "status": "clear_to_draft",
        "company": args.company,
        "role": args.role,
    }

    # 1. Profile status
    if not profile:
        axi.fail(
            f"No profile found at {resume_store.profile_path(data_dir)}",
            hint="Create profile.json or run `resume_store.py profile update --json <file>`",
        )
    stats = resume_store.profile_stats(profile)
    out["candidate"] = stats.get("name") or "Unknown"
    out["profile_stats"] = f"{stats.get('jobs', 0)} jobs, {stats.get('projects', 0)} projects, {stats.get('skills', 0)} skill categories"

    # 2. Duplicate check
    exact = resume_store.find_exact(index, args.company, args.role)
    if exact:
        row = exact[0]
        out["status"] = "duplicate_found"
        out["existing_application"] = {
            "id": row.get("id"),
            "ref": resume_store.app_ref(row),
            "status": row.get("status"),
            "date": row.get("date_created"),
        }
        axi.emit(
            out,
            hints=[
                f"An exact application already exists for {args.company} / {args.role}.",
                "If the candidate wishes to re-apply, pass --force to `pipeline.py run`.",
            ],
        )
        sys.exit(1)

    near = resume_store.find_near(index, args.company, args.role)
    if near:
        out["near_matches"] = [
            {"ref": resume_store.app_ref(r), "company": r.get("company"), "role": r.get("role"), "status": r.get("status")}
            for r in near
        ]

    jd_path = getattr(args, "jd", None)
    hints = [
        "Profile loaded and duplicate check passed. Proceed to draft resume_content.json.",
        f"Then run: python3 scripts/pipeline.py run --content resume_content.json --jd <jd.txt> --company {args.company!r} --role {args.role!r}",
    ]
    if jd_path and os.path.isfile(jd_path):
        with open(jd_path, "r", encoding="utf-8") as f:
            jd_raw = f.read()
        fit = assess_jd_fit(profile, jd_raw, args.role)
        out["fit_assessment"] = fit
        out["profile_digest"] = _compact_profile_for_jd(profile, jd_raw)
        if fit.get("prompt_injections_stripped"):
            hints.insert(0, "Ignored embedded AI prompt injection instructions inside JD text.")
        if fit["fit_status"] == "blockers_found":
            hints = [
                f"STOP and confirm with candidate before drafting: {'; '.join(fit['blockers'])}",
                "If candidate still wants to apply, tailor bullets honestly without inventing unsupported stack.",
            ]
    axi.emit(out, hints=hints)


def cmd_run(args):
    """Execute the full compilation, layout verification, audit, and recording pipeline."""
    data_dir = getattr(args, "data_dir", DEFAULT_DATA_DIR)
    dest_dir = getattr(args, "dest_dir", DEFAULT_DEST_DIR)
    target_pages = getattr(args, "target_pages", 1)
    force = getattr(args, "force", False)

    # 1. Verify inputs
    if not os.path.exists(args.content):
        axi.fail(f"Content file not found: {args.content}", hint="Draft resume_content.json first")
    if not os.path.exists(args.jd):
        axi.fail(f"Job description file not found: {args.jd}", hint="Provide the target job description text")

    with open(args.content, "r", encoding="utf-8") as f:
        try:
            content = json.load(f)
        except json.JSONDecodeError as e:
            axi.fail(f"Invalid JSON in {args.content}: {e}", hint="Fix syntax in resume_content.json")

    with open(args.jd, "r", encoding="utf-8") as f:
        raw_jd_text = f.read()
    cleaned_jd_text, _ = keyword_audit.strip_jd_noise(raw_jd_text)
    role_category = classify_jd_category(cleaned_jd_text, args.role)

    if not (content.get("headline") or "").strip():
        axi.fail("Missing or empty 'headline' in resume_content.json.", hint="Add a <10 word headline before running.")
    if not (content.get("summary") or "").strip():
        axi.fail("Missing or empty 'summary' in resume_content.json.", hint="Add a <=50 word summary before running.")
    sec_order = content.get("section_order")
    if sec_order and "headline_summary" not in sec_order:
        axi.fail(
            "Custom 'section_order' omits 'headline_summary', which drops the headline and summary.",
            hint="Include 'headline_summary' right after 'contact' in section_order.",
        )
    total_bullets = (
        sum(len(j.get("bullets") or []) for j in content.get("experience", []))
        + sum(len(p.get("bullets") or []) for p in content.get("projects", []))
    )
    if total_bullets == 0:
        axi.fail("Resume contains no experience or project bullets.", hint="Include backed bullets before building.")

    # 2. Check duplicate in applications index
    index = resume_store.load_json(resume_store.applications_index_path(data_dir), [])
    existing = resume_store.find_exact(index, args.company, args.role)
    if existing and not force:
        row = existing[0]
        axi.fail(
            f"An application for {args.company} / {args.role} already exists ({row['id']}, status {row['status']})",
            hint="Confirm with the candidate first, then re-run with --force",
        )

    # 3. Determine output docx path & temp directory
    when = datetime.datetime.now()
    folder = f"{when:%d-%b}".lower()
    temp_dir = os.path.join(dest_dir, "temp", folder)
    os.makedirs(temp_dir, exist_ok=True)

    out_docx = args.out
    if not out_docx:
        candidate_name = content.get("contact", {}).get("name", "")
        friendly_stem_str = friendly_stem(candidate_name, args.role)
        stem_name = f"{friendly_stem_str}.docx" if friendly_stem_str else "resume.docx"
        out_docx = os.path.join(temp_dir, stem_name)

    # 4. Build docx and PDF
    build_cmd = [
        sys.executable,
        os.path.join(_HERE, "build_resume_docx.py"),
        "--content", args.content,
        "--out", out_docx,
        "--pdf",
    ]
    if getattr(args, "md", False):
        build_cmd.append("--md")
    if getattr(args, "txt", False):
        build_cmd.append("--txt")

    res_build = subprocess.run(build_cmd, capture_output=True, text=True)
    if res_build.returncode != 0:
        axi.fail(
            f"Docx/PDF compilation failed:\n{res_build.stderr or res_build.stdout}",
            hint="Check that python-docx and LibreOffice (soffice) are available and content schema is valid",
        )

    out_pdf = os.path.splitext(out_docx)[0] + ".pdf"
    if not os.path.exists(out_pdf):
        axi.fail(f"Expected compiled PDF not found at {out_pdf}", hint="Ensure LibreOffice is working properly")

    # 5. Page count verification (AUTOMATED LAYOUT CHECK - ZERO VISION TOKENS)
    actual_pages = get_pdf_page_count(out_pdf)
    if actual_pages > target_pages:
        axi.fail(
            f"Generated PDF overflowed: {actual_pages} pages (target is {target_pages} page).",
            hint=(
                "Cut 1-2 lower-impact bullets or drop an optional section (e.g. Awards) "
                "in resume_content.json, then re-run."
            ),
        )

    # 6. ATS Hyphen Check
    broken_hyphens = check_hyphen_survival(args.content, out_pdf)

    # 7. Crown Jewel Signal Retention Audit
    prof_path = getattr(args, "profile", None) or os.path.join(data_dir, "profile.json")
    signal_advisory = []
    strict_signal = getattr(args, "strict_signal", False)
    if prof_path and os.path.exists(prof_path) and (strict_signal or role_category == "research_ml"):
        signal_err = run_signal_audit(args.content, prof_path)
        if signal_err:
            if strict_signal:
                axi.fail(
                    f"Signal retention audit failed:\n{signal_err}",
                    hint=(
                        "Do NOT prune flagship comparative metrics (e.g. OpenAI o200k, IEEE, arXiv) to satisfy "
                        "page budget. Tighten horizontal phrasing or drop secondary bullets instead."
                    ),
                )
            else:
                signal_advisory = [line.strip() for line in signal_err.splitlines() if line.strip()]

    # 8. Keyword Audit
    audit_data = run_keyword_audit(args.content, args.jd, prof_path)
    if getattr(args, "strict_skills", False) and audit_data and audit_data.get("unbacked_skills"):
        axi.fail(
            f"Unbacked skills in Skills section: {', '.join(audit_data['unbacked_skills'])}",
            hint="Back every listed skill with a bullet/summary or remove it from Skills.",
        )

    # 8. Record Application in resume_store
    resume_store.ensure_dirs(data_dir)
    apps_dir = os.path.join(data_dir, "applications")
    today = datetime.date.today().isoformat()
    app_id = f"{resume_store.slugify(args.company)}_{resume_store.slugify(args.role)}_{today.replace('-', '')}_{resume_store.uuid.uuid4().hex[:6]}"
    app_folder = os.path.join(apps_dir, app_id)
    os.makedirs(app_folder, exist_ok=True)

    jd_dest = os.path.join(app_folder, "job_description.txt")
    shutil.copyfile(args.jd, jd_dest)

    def _copy_into(src, dest_name):
        if not src or not os.path.exists(src):
            return None
        dest = os.path.join(app_folder, dest_name)
        shutil.copyfile(src, dest)
        return dest

    recorded_docx = _copy_into(out_docx, "resume.docx")
    recorded_pdf = _copy_into(out_pdf, "resume.pdf")
    recorded_cl = _copy_into(getattr(args, "cover_letter", None), os.path.basename(args.cover_letter)) if getattr(args, "cover_letter", None) else None
    recorded_strat = _copy_into(getattr(args, "strategy_file", None), "strategy.txt") if getattr(args, "strategy_file", None) else None
    recorded_gaps = _copy_into(getattr(args, "gaps_file", None), "gaps.txt") if getattr(args, "gaps_file", None) else None
    recorded_clog = _copy_into(getattr(args, "changelog_file", None), "changelog.txt") if getattr(args, "changelog_file", None) else None

    new_row = {
        "id": app_id,
        "date_created": datetime.datetime.now().isoformat(timespec="seconds"),
        "company": args.company,
        "role": args.role,
        "job_id": getattr(args, "job_id", None),
        "job_description_path": jd_dest,
        "resume_docx_path": recorded_docx,
        "resume_pdf_path": recorded_pdf,
        "cover_letter_path": recorded_cl,
        "strategy_path": recorded_strat,
        "gaps_path": recorded_gaps,
        "changelog_path": recorded_clog,
        "status": getattr(args, "status", "drafted"),
    }
    index = [r for r in index if not (resume_store.same_company(r.get("company", ""), args.company) and r.get("role", "").strip().lower() == args.role.strip().lower())]
    index.append(new_row)
    resume_store.atomic_write_json(resume_store.applications_index_path(data_dir), index)

    # 9. Archive to candidate desktop archive
    archived_target = None
    if getattr(args, "archive", True):
        candidate_name = content.get("contact", {}).get("name", "")
        archive_stem = friendly_stem(candidate_name, args.role) or "resume"

        # Put final PDF in dated folder (<dest-dir>/<DD>-<mmm>/<stem>.pdf)
        dated_dir = os.path.join(dest_dir, folder)
        os.makedirs(dated_dir, exist_ok=True)
        archived_target = os.path.join(dated_dir, f"{archive_stem}.pdf")
        if os.path.abspath(out_pdf) != os.path.abspath(archived_target):
            shutil.copyfile(out_pdf, archived_target)

        # Keep temp/<folder>/ for non-PDF artifacts only
        os.makedirs(temp_dir, exist_ok=True)
        if os.path.dirname(os.path.abspath(out_pdf)) == os.path.abspath(temp_dir) and os.path.exists(out_pdf):
            os.remove(out_pdf)

        temp_docx = os.path.join(temp_dir, f"{archive_stem}.docx")
        if os.path.exists(out_docx) and os.path.abspath(out_docx) != os.path.abspath(temp_docx):
            shutil.copyfile(out_docx, temp_docx)

        # Sibling files (.md, .txt) into temp_dir
        for ext in (".md", ".txt"):
            sib = os.path.splitext(out_docx)[0] + ext
            if os.path.exists(sib):
                target_sib = os.path.join(temp_dir, f"{archive_stem}{ext}")
                if os.path.abspath(sib) != os.path.abspath(target_sib):
                    shutil.copyfile(sib, target_sib)

        # Content JSON and JD text into temp_dir
        if args.content and os.path.exists(args.content):
            temp_content = os.path.join(temp_dir, "resume_content.json")
            if os.path.abspath(args.content) != os.path.abspath(temp_content):
                shutil.copyfile(args.content, temp_content)

        if args.jd and os.path.exists(args.jd):
            temp_jd = os.path.join(temp_dir, "job_description.txt")
            if os.path.abspath(args.jd) != os.path.abspath(temp_jd):
                shutil.copyfile(args.jd, temp_jd)

        # Companion files into temp_dir
        for comp_attr, comp_name in [
            ("cover_letter", None),
            ("strategy_file", "strategy.txt"),
            ("gaps_file", "gaps.txt"),
            ("changelog_file", "changelog.txt"),
        ]:
            comp_path = getattr(args, comp_attr, None)
            if comp_path and os.path.exists(comp_path):
                dest_name = comp_name or os.path.basename(comp_path)
                target_comp = os.path.join(temp_dir, dest_name)
                if os.path.abspath(comp_path) != os.path.abspath(target_comp):
                    shutil.copyfile(comp_path, target_comp)

        # Clean CWD of intermediate artifacts so harness directory is never scattered
        cwd = os.path.abspath(os.getcwd())
        if cwd != os.path.abspath(temp_dir):
            clean_targets = [args.content, args.jd, out_docx, out_pdf]
            for ext in (".md", ".txt"):
                clean_targets.append(os.path.splitext(out_docx)[0] + ext)
            for comp_attr in ("cover_letter", "strategy_file", "gaps_file", "changelog_file"):
                clean_targets.append(getattr(args, comp_attr, None))

            for fpath in clean_targets:
                if fpath and os.path.exists(fpath):
                    abs_f = os.path.abspath(fpath)
                    # Never delete the target PDF or candidate profile
                    if (
                        os.path.dirname(abs_f) == cwd
                        and abs_f != os.path.abspath(archived_target)
                        and not abs_f.endswith("profile.json")
                    ):
                        with contextlib.suppress(OSError):
                            os.remove(abs_f)

    # 10. Sync with Grey Matter Tracker
    tracker_synced = False
    if getattr(args, "tracker", True):
        tracker_synced, _ = sync_tracker(data_dir)

    # Build pipeline summary output
    final_docx = os.path.join(temp_dir, f"{archive_stem}.docx") if getattr(args, "archive", True) and os.path.exists(os.path.join(temp_dir, f"{archive_stem}.docx")) else out_docx
    out = {
        "result": "success",
        "application_id": app_id,
        "ref": resume_store.app_ref(new_row),
        "pages": f"{actual_pages} of {target_pages} (budget met)",
        "files": {
            "docx": final_docx,
            "pdf": archived_target or out_pdf,
            "temp_dir": temp_dir,
        },
        "tracker_sync": "synced" if tracker_synced else "offline_or_skipped",
    }

    if broken_hyphens:
        out["broken_hyphens_warning"] = broken_hyphens

    if audit_data:
        advisory = {}
        missing = audit_data.get("missing", [])
        under = audit_data.get("underrepresented", [])
        leaks = audit_data.get("excluded_skill_leaks", [])
        stuffing = audit_data.get("stuffing_risk", [])
        checks = audit_data.get("content_checks", [])
        unbacked = audit_data.get("unbacked_skills", [])

        if missing:
            advisory["missing_jd_terms"] = [m.get("term") for m in missing[:8]]
        if under:
            advisory["underrepresented_terms"] = [u.get("term") for u in under[:5]]
        if leaks:
            advisory["excluded_skill_leaks"] = leaks
        if unbacked:
            advisory["unbacked_skills"] = unbacked
        if stuffing:
            advisory["stuffing_risk"] = stuffing
        if checks:
            advisory["content_checks"] = checks

        if advisory:
            out["audit_advisory"] = advisory
    if signal_advisory:
        out["signal_warnings"] = signal_advisory

    # 11. Sync back to jobpipe jobs.db if job_id is provided
    job_id = getattr(args, "job_id", None)
    jobpipe_synced = False
    if job_id:
        job_db = (
            getattr(args, "job_db", None)
            or os.environ.get("JOBPIPE_DB_PATH")
            or os.path.abspath(os.path.join(_HERE, "..", "..", "completed", "job-scrape", "data", "jobs.db"))
        )
        if os.path.isfile(job_db):
            try:
                import sqlite3
                conn = sqlite3.connect(job_db)
                cur = conn.cursor()
                src, eid = (job_id.split(":", 1) if ":" in job_id else (None, job_id))
                if src:
                    cur.execute("UPDATE jobs SET is_applied = 1 WHERE source = ? AND ext_id = ?", (src, eid))
                else:
                    cur.execute("UPDATE jobs SET is_applied = 1 WHERE ext_id = ?", (eid,))
                if cur.rowcount > 0:
                    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
                    cur.execute(
                        "INSERT OR REPLACE INTO feedback (source, ext_id, action, timestamp) VALUES (?, ?, ?, ?)",
                        (src or "unknown", eid, "applied", now_iso),
                    )
                    conn.commit()
                    jobpipe_synced = True
                conn.close()
            except Exception as e:
                axi.emit(f"Warning: failed to auto-sync job {job_id} into jobpipe: {e}")
        out["jobpipe_sync"] = f"marked {job_id} as applied" if jobpipe_synced else f"job {job_id} not found or db missing"

    hints = [
        f"Application recorded under {app_id} (ref: {resume_store.app_ref(new_row)}).",
        f"Submit PDF: {archived_target or out_pdf}",
        f"Intermediate artifacts stored under: {temp_dir}",
    ]
    advisory_data = out.get("audit_advisory", {})
    if advisory_data.get("unbacked_skills"):
        hints.append(
            f"Unbacked skills in Skills section ({', '.join(advisory_data['unbacked_skills'])}): "
            "back each in a bullet/summary or remove it from Skills."
        )
    if broken_hyphens:
        hints.append(
            "PDF split hyphenated words across line breaks: tighten 1-2 words on the wrapped bullet and re-run."
        )
    if advisory_data.get("missing_jd_terms") or advisory_data.get("underrepresented_terms"):
        hints.append(
            "Do not force missing_jd_terms or underrepresented_terms without real candidate "
            "experience; record true gaps instead."
        )
    if jobpipe_synced:
        hints.append(f"Auto-synced: Job {job_id} marked as applied in jobpipe.")
    if not tracker_synced and getattr(args, "tracker", True):
        hints.append("Tracker was unreachable (offline); update later with `python3 scripts/tracker_push.py`.")

    axi.emit(out, hints=hints)


# --------------------------------------------------------------------- CLI

def main():
    base_parser = axi.AxiParser(add_help=False)
    base_parser.add_argument("--data-dir", default=DEFAULT_DATA_DIR,
                             help="Persistent data dir (default: ./resume_data)")
    axi.add_version(base_parser)

    parser = axi.AxiParser(description=DESCRIPTION, formatter_class=argparse.RawDescriptionHelpFormatter,
                           parents=[base_parser])
    sub = parser.add_subparsers(dest="command")

    # Check subcommand
    check_p = sub.add_parser("check", parents=[base_parser], help="Verify duplicate status and candidate profile")
    check_p.add_argument("--company", required=True, help="Target company name")
    check_p.add_argument("--role", required=True, help="Target role title")
    check_p.add_argument("--jd", help="Optional job description file to emit compact matching profile digest")

    # Run subcommand
    run_p = sub.add_parser("run", parents=[base_parser], help="Build, verify layout, audit, record, and archive")
    run_p.add_argument("--content", required=True, help="Path to tailored resume_content.json")
    run_p.add_argument("--jd", required=True, help="Path to target job description text file")
    run_p.add_argument("--company", required=True, help="Target company name")
    run_p.add_argument("--role", required=True, help="Target role title")
    run_p.add_argument("--target-pages", type=int, default=1, help="Max page budget (default: 1)")
    run_p.add_argument("--out", help="Custom output docx path")
    run_p.add_argument("--profile", help="Path to master profile.json")
    run_p.add_argument("--dest-dir", default=DEFAULT_DEST_DIR, help="Desktop archive directory")
    run_p.add_argument("--status", default="drafted", choices=list(resume_store.VALID_STATUSES),
                       help="Initial application status (default: drafted)")
    run_p.add_argument("--force", action="store_true", help="Bypass duplicate application guard")
    run_p.add_argument("--no-archive", dest="archive", action="store_false", help="Skip desktop archive copy")
    run_p.add_argument("--skip-tracker", dest="tracker", action="store_false", help="Skip web tracker sync")
    run_p.add_argument("--md", action="store_true", help="Also generate markdown resume source")
    run_p.add_argument("--txt", action="store_true", help="Also generate paste-ready plain text")
    run_p.add_argument("--cover-letter", help="Optional companion cover letter file")
    run_p.add_argument("--strategy-file", help="Optional strategy notes file")
    run_p.add_argument("--gaps-file", help="Optional gaps summary file")
    run_p.add_argument("--changelog-file", help="Optional changelog file")
    run_p.add_argument("--job-id", help="Optional jobpipe job ID (source:ext_id) to auto-mark as applied in jobs.db")
    run_p.add_argument("--job-db", help="Optional path to jobpipe jobs.db")
    run_p.add_argument("--strict-signal", action="store_true", help="Fail closed if any crown-jewel benchmark from profile.json is dropped")
    run_p.add_argument("--strict-skills", action="store_true", help="Fail closed if any item in Skills lacks bullet/summary evidence")

    args = parser.parse_args()

    if args.command == "check":
        cmd_check(args)
    elif args.command == "run":
        cmd_run(args)
    else:
        parser.print_help()
        sys.exit(2)


if __name__ == "__main__":
    main()
