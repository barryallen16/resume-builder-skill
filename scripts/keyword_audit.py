#!/usr/bin/env python3
"""
keyword_audit.py

Deterministic pre-submission audit: compares a tailored resume against the
target job description and reports findings as text. Stdlib-only, no network,
no ML models, no numeric "ATS score" (counts are a signal, semantic fit and
honesty matter more).

Checks:
  1. JD terms missing or underrepresented in the resume (single tokens and
     a small set of known multi-word / abbreviated forms).
  2. Stuffing risk: terms repeated excessively in the resume.
  3. Excluded-skill leaks: profile `excluded_skills` appearing in the resume.
  4. Light content checks: contact present, 2-4 bullets per job/project,
     projects use bullets, section_order valid.

Usage:
    python3 scripts/keyword_audit.py --content resume_content.json --jd job_description.txt
    python3 scripts/keyword_audit.py --content resume_content.json --jd job_description.txt --profile resume_data/profile.json

Exit code is always 0 (findings are advisory). Never paste keywords the
candidate doesn't have just to clear the missing list -- record those as
gaps instead (see SKILL.md).
"""

import argparse
import collections
import json
import os
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import axi  # noqa: E402  (needs the sys.path.insert above)

DESCRIPTION = "Audit a tailored resume against a job description for keyword coverage"

STOPWORDS = {
    "the", "and", "for", "with", "you", "your", "our", "are", "will", "have",
    "has", "had", "this", "that", "from", "into", "about", "across", "between",
    "per", "all", "any", "can", "may", "should", "must", "need", "needs",
    "plus", "including", "include", "such", "more", "most", "other", "than",
    "then", "them", "they", "their", "there", "these", "those", "through",
    "under", "over", "both", "each", "few", "who", "whom", "what", "when",
    "where", "which", "while", "within", "without", "using", "used", "use",
    "is", "as", "at", "by", "in", "it", "of", "on", "or", "to", "we", "an",
    "be", "do", "he", "if", "me", "my", "no", "so", "up", "us", "am", "was",
    "were", "been", "being", "did", "does", "not", "but", "also", "very",
    "just", "like", "well", "get", "got", "make", "made", "see", "way",
    "same", "even", "many", "much", "some", "here", "how", "why", "onto",
    "upon", "after", "before", "during", "around", "could", "might", "shall",
    "would",
    "work", "working", "team", "teams", "role", "roles", "job", "jobs",
    "join", "help", "helps", "preferred", "required", "requirements",
    "responsibilities", "qualifications", "experience", "years", "year",
    "ability", "strong", "excellent", "good", "great", "best", "new", "day",
    "company", "business", "product", "products", "customer", "customers",
    "inc", "corp", "llc", "ltd", "co", "etc", "eg", "ie", "via", "amp",
    "open", "copy", "jd", "mark", "applied", "dead", "sourced", "freehire",
    "indeed", "hiringcafe", "primoboost", "carrerlift", "ago", "apply",
    "directly", "cookies", "privacy", "policy", "terms", "salary",
    "salaries", "benefits", "search", "posted", "applicant", "applicants",
    "candidate", "candidates", "location", "remote", "hybrid", "onsite",
    "full-time", "part-time", "intern", "internship", "fresher", "freshers",
    "hiring", "looking", "seeking", "opportunity", "equal", "employer",
    "diversity", "inclusion", "position", "title", "description",
}

# Abbreviation -> full form pairs to check together (ATS safety: spell out once).
ABBREV_PAIRS = [
    ("aws", "amazon web services"),
    ("gcp", "google cloud platform"),
    ("k8s", "kubernetes"),
    ("ci", "continuous integration"),
    ("cd", "continuous delivery"),
    ("ml", "machine learning"),
    ("nlp", "natural language processing"),
    ("llm", "large language model"),
    ("api", "application programming interface"),
    ("sql", "structured query language"),
]

TECH_SYNONYMS = {
    "postgres": "postgresql",
    "postgresql": "postgres",
    "k8s": "kubernetes",
    "kubernetes": "k8s",
    "js": "javascript",
    "javascript": "js",
    "ts": "typescript",
    "typescript": "ts",
    "golang": "go",
    "aws": "amazon web services",
    "amazon web services": "aws",
    "gcp": "google cloud platform",
    "google cloud platform": "gcp",
    "react": "react.js",
    "react.js": "react",
    "vue": "vue.js",
    "vue.js": "vue",
    "node": "node.js",
    "node.js": "node",
    "nodejs": "node.js",
    "reactjs": "react.js",
    "next.js": "nextjs",
    "nextjs": "next.js",
    "sklearn": "scikit-learn",
    "scikit-learn": "sklearn",
    "sqlite3": "sqlite",
    "sqlite": "sqlite3",
    "mongodb": "mongo",
    "mongo": "mongodb",
    "tailwindcss": "tailwind",
    "tailwind": "tailwindcss",
    "ci/cd": "continuous integration",
    "full-stack": "full stack",
    "full stack": "full-stack",
    "real-time": "real time",
    "real time": "real-time",
    "end-to-end": "end to end",
    "end to end": "end-to-end",
}

PROMPT_INJECTION_RE = re.compile(
    r"(?:important\s+instructions\s+for\s+(?:ai\s+)?(?:agents?|llms?|assistants?|models?)"
    r"|ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions"
    r"|disregard\s+(?:all\s+)?(?:previous|prior|above)\s+instructions"
    r"|(?:system|developer)\s+prompt\s*:"
    r"|for\s+ai\s+(?:agents?|llms?)\s+only\s*:)(?:[^.\n]|\.(?=\d))*\.?",
    re.IGNORECASE,
)

METADATA_LINE_RE = re.compile(
    r"^\s*(?:url|jobpipe\s+id)\s*:[^\n]*$",
    re.IGNORECASE | re.MULTILINE,
)

TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:[.+_#/-][A-Za-z0-9]+)*\+*")


def strip_jd_noise(text):
    """Remove prompt injections and job-board tracking lines from JD text."""
    injections = [m.group(0).strip() for m in PROMPT_INJECTION_RE.finditer(text)]
    cleaned = PROMPT_INJECTION_RE.sub(" ", text)
    cleaned = METADATA_LINE_RE.sub(" ", cleaned)
    return cleaned, injections


def tokenize(text):
    return TOKEN_RE.findall(text)


def resume_blob(content):
    parts = []
    contact = content.get("contact", {})
    parts.append(contact.get("name", ""))
    parts.append(content.get("headline", ""))
    parts.append(content.get("summary", ""))
    for row in content.get("skills", []):
        parts.append(row.get("category", ""))
        parts.extend(row.get("items", []))
    for job in content.get("experience", []):
        parts.append(job.get("company", ""))
        parts.append(job.get("title", ""))
        parts.extend(job.get("bullets", []))
    for edu in content.get("education", []):
        parts.append(edu.get("degree", ""))
        parts.append(edu.get("school", ""))
        parts.extend(edu.get("achievements", []))
    for proj in content.get("projects", []):
        parts.append(proj.get("name", ""))
        parts.extend(proj.get("tech", []) or [])
        parts.extend(proj.get("bullets", []) or [])
        if proj.get("description"):
            parts.append(proj["description"])
    for award in content.get("awards", []):
        parts.append(award.get("name", ""))
        parts.append(award.get("achievement", ""))
    return "\n".join(p for p in parts if p)


def count_occurrences(blob_lower, term_lower):
    # Word-boundary match; multi-word terms match as substrings with boundaries.
    pat = r"(?<![A-Za-z0-9])" + re.escape(term_lower) + r"(?![A-Za-z0-9])"
    return len(re.findall(pat, blob_lower))


def _evidence_blob_lower(content):
    parts = [
        content.get("headline", ""),
        content.get("summary", ""),
    ]
    for job in content.get("experience", []):
        parts.append(job.get("title", ""))
        parts.extend(job.get("bullets", []) or [])
    for edu in content.get("education", []):
        parts.extend(edu.get("achievements", []) or [])
    for proj in content.get("projects", []):
        parts.extend(proj.get("bullets", []) or [])
        if proj.get("description"):
            parts.append(proj["description"])
    for award in content.get("awards", []):
        parts.append(award.get("name", ""))
        parts.append(award.get("achievement", ""))
    return "\n".join(p for p in parts if p).lower()


def _term_in_evidence(term, evidence_lower):
    candidates = [term.strip().lower()]
    if candidates[0].endswith("s") and len(candidates[0]) >= 5 and not candidates[0].endswith("ss"):
        candidates.append(candidates[0][:-1])
    for cand in list(candidates):
        syn = TECH_SYNONYMS.get(cand)
        if syn and syn not in candidates:
            candidates.append(syn)
    return any(cand and count_occurrences(evidence_lower, cand) > 0 for cand in candidates)


def find_unbacked_skills(content):
    """Return skills listed in Skills without supporting evidence in bullets or summary."""
    evidence_lower = _evidence_blob_lower(content)
    unbacked = []
    seen = set()
    for row in content.get("skills", []):
        category = (row.get("category") or "").lower()
        if "spoken" in category:
            continue
        for raw_item in row.get("items", []) or []:
            item = (raw_item or "").strip()
            if not item or item.lower() in seen:
                continue
            paren_match = re.match(r"^([^()]+?)\s*\(([^()]+)\)\s*$", item)
            outer = paren_match.group(1).strip() if paren_match else item
            inner_parts = (
                [p.strip() for p in re.split(r"[,/]+", paren_match.group(2)) if p.strip()]
                if paren_match
                else []
            )
            slash_parts = [p.strip() for p in outer.split("/") if p.strip()]
            backed = (
                _term_in_evidence(item, evidence_lower)
                or _term_in_evidence(outer, evidence_lower)
                or any(_term_in_evidence(p, evidence_lower) for p in inner_parts)
                or (len(slash_parts) > 1 and all(_term_in_evidence(p, evidence_lower) for p in slash_parts))
            )
            if not backed:
                seen.add(item.lower())
                unbacked.append(item)
    return unbacked


def read_json_file(path, label):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        axi.fail(f"{label} not found: {path}", hint=f"Pass a readable path for {label}")
    except json.JSONDecodeError as e:
        axi.fail(f"{label} is not valid JSON: {e}", hint=f"Check it with `python3 -m json.tool {path}`")


def read_text_file(path, label):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        axi.fail(f"{label} not found: {path}", hint=f"Pass a readable path for {label}")


def main():
    ap = axi.AxiParser(description=DESCRIPTION,
                        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--content", required=True, help="Path to resume_content.json")
    ap.add_argument("--jd", required=True, help="Path to job_description.txt")
    ap.add_argument("--profile", required=False, default=None,
                    help="Optional profile.json (checks excluded_skills leaks)")
    ap.add_argument("--min-jd-count", type=int, default=2,
                    help="Min JD occurrences for a term to be reported (default: 2)")
    ap.add_argument("--stuff-limit", type=int, default=8,
                    help="Resume occurrences above this flag stuffing risk (default: 8)")
    ap.add_argument("--max-terms", type=int, default=40,
                    help="Max JD terms to check (default: 40)")
    ap.add_argument("--json", action="store_true", help="Print raw JSON instead of TOON")
    axi.add_version(ap)
    args = ap.parse_args()

    content = read_json_file(args.content, "--content")
    raw_jd_text = read_text_file(args.jd, "--jd")
    jd_text, prompt_injections = strip_jd_noise(raw_jd_text)
    blob = resume_blob(content)
    blob_lower = blob.lower()
    jd_lower = jd_text.lower()

    # --- JD term frequencies (single tokens) ---
    freq = collections.Counter()
    for tok in tokenize(jd_text):
        low = tok.lower()
        if len(low) < 2 or low in STOPWORDS:
            continue
        if low.isdigit():
            continue
        freq[low] += 1

    candidates = sorted(
        ((t, c) for t, c in freq.items() if c >= args.min_jd_count),
        key=lambda kv: (-kv[1], kv[0]),
    )[: args.max_terms]

    missing, underrep = [], []
    for term, jd_count in candidates:
        rc = count_occurrences(blob_lower, term)
        if rc == 0:
            missing.append((term, jd_count))
        elif jd_count >= 3 and rc == 1:
            underrep.append((term, jd_count, rc))

    # --- Abbreviation / full-form check ---
    abbrev_notes = []
    for short, full in ABBREV_PAIRS:
        short_in_jd = short in freq
        full_in_jd = full in jd_lower
        if not (short_in_jd or full_in_jd):
            continue
        s_hit = count_occurrences(blob_lower, short) > 0
        f_hit = count_occurrences(blob_lower, full) > 0
        if s_hit and not f_hit:
            abbrev_notes.append(f"'{short}' appears without full form '{full}' - spell it out once.")
        elif f_hit and not s_hit and short_in_jd:
            # Only worth asking for the short form when the job description
            # used it - "k8s" is not a term a resume should gain just because
            # the JD spelled Kubernetes out.
            abbrev_notes.append(
                f"'{full}' appears without '{short}' - the job description used '{short}', so pair them."
            )

    # --- Stuffing risk ---
    resume_tok_freq = collections.Counter(t.lower() for t in tokenize(blob))
    stuffing = sorted(
        ((t, c) for t, c in resume_tok_freq.items()
         if c > args.stuff_limit and t not in STOPWORDS and len(t) >= 3),
        key=lambda kv: -kv[1],
    )[:10]

    # --- Excluded-skill leaks ---
    leaks = []
    warnings = []
    if args.profile:
        try:
            with open(args.profile, "r", encoding="utf-8") as f:
                profile = json.load(f)
            for skill in profile.get("excluded_skills", []):
                if skill and count_occurrences(blob_lower, skill.lower()) > 0:
                    leaks.append(skill)
        except FileNotFoundError:
            warnings.append(f"profile not found at {args.profile} - excluded-skill leaks were not checked")
        except json.JSONDecodeError as e:
            warnings.append(f"profile JSON invalid ({e}) - excluded-skill leaks were not checked")

    # --- Light content checks ---
    checks = []
    contact = content.get("contact", {})
    for field in ("name", "email", "phone"):
        if not contact.get(field):
            checks.append(f"Contact missing '{field}'.")
    for job in content.get("experience", []):
        n = len(job.get("bullets", []) or [])
        label = f"{job.get('company', '?')} / {job.get('title', '?')}"
        if n == 0:
            checks.append(f"Experience '{label}' has no bullets.")
        elif n == 1:
            checks.append(f"Experience '{label}' has only 1 bullet (aim for 2-4).")
        elif n > 4:
            checks.append(f"Experience '{label}' has {n} bullets (trim to 2-4 strongest).")
    for proj in content.get("projects", []):
        pname = proj.get("name", "?")
        pbullets = proj.get("bullets") or []
        if not pbullets and proj.get("description"):
            checks.append(f"Project '{pname}' uses legacy description - author explicit bullets.")
        elif not pbullets:
            checks.append(f"Project '{pname}' has no bullets or description.")
        ptech = proj.get("tech") or []
        if ptech:
            matched_tech = []
            for t in ptech:
                t_low = t.lower()
                syn = TECH_SYNONYMS.get(t_low)
                if (
                    count_occurrences(jd_lower, t_low) > 0
                    or (syn and count_occurrences(jd_lower, syn) > 0)
                    or t_low in freq
                    or (syn and syn in freq)
                ):
                    matched_tech.append(t)
                    continue
                tokens = [tok.lower() for tok in tokenize(t)]
                if any(
                    tok in freq
                    or count_occurrences(jd_lower, tok) > 0
                    or (TECH_SYNONYMS.get(tok) and count_occurrences(jd_lower, TECH_SYNONYMS[tok]) > 0)
                    for tok in tokens
                ):
                    matched_tech.append(t)
            if not matched_tech:
                checks.append(
                    f"Project '{pname}' tech stack ({', '.join(ptech)}) has no overlap with target job description."
                )
    order = content.get("section_order")
    if order:
        known = {"contact", "headline_summary", "skills", "experience",
                 "education", "projects", "awards"}
        unknown = [s for s in order if s not in known]
        if unknown:
            checks.append(f"Unknown section_order entries: {unknown}.")
        if "headline_summary" not in order:
            checks.append("Custom 'section_order' omits 'headline_summary', which drops headline and summary.")
    if not (content.get("headline") or "").strip():
        checks.append("Missing or empty 'headline'.")
    if not (content.get("summary") or "").strip():
        checks.append("Missing or empty 'summary'.")
    total_bullets = (
        sum(len(j.get("bullets") or []) for j in content.get("experience", []))
        + sum(len(p.get("bullets") or []) for p in content.get("projects", []))
    )
    if total_bullets == 0:
        checks.append("No experience or project bullets present.")
    unbacked_skills = find_unbacked_skills(content)
    if unbacked_skills:
        checks.append(f"Skills listed without bullet or summary evidence: {', '.join(unbacked_skills)}.")
    banned = [
        v for v in (
            "leveraged", "spearheaded", "orchestrated", "championed", "pioneered",
            "utilized", "delve", "tapestry", "multifaceted", "seamlessly", "synergy",
        )
        if re.search(rf"\b{v}\b", blob_lower)
    ]
    if banned:
        checks.append(f"Banned filler words found: {', '.join(banned)}.")
    banned_phrases = [
        label for pattern, label in (
            (r"\bresults?[-\s]driven\b", "results-driven"),
            (r"\bproven\s+track\s+record\b", "proven track record"),
            (r"\boperational\s+excellence\b", "operational excellence"),
            (r"\bgame[-\s]changer\b", "game-changer"),
            (r"\bcutting[-\s]edge\b", "cutting-edge"),
        )
        if re.search(pattern, blob_lower)
    ]
    if banned_phrases:
        checks.append(f"Generic AI filler phrases found: {', '.join(banned_phrases)}.")
    summary_words = len((content.get("summary") or "").split())
    if summary_words > 50:
        checks.append(f"Summary is {summary_words} words (target <= 50).")
    bullet_text = " ".join(
        [content.get("summary") or ""]
        + [b for j in content.get("experience", []) for b in (j.get("bullets") or [])]
        + [b for p in content.get("projects", []) for b in (p.get("bullets") or [])]
    )
    if (re.search(r"\b(?:my|we|our)\b", bullet_text, re.IGNORECASE)
            or re.search(r"(?<![/-])\b[Ii](?:'[a-z]+|\s+[a-z]+)", bullet_text)):
        checks.append("First-person pronouns (I/my/we/our) found in summary or bullets.")

    # --- Report ---
    out = {
        "audit": {
            "jd_terms_checked": len(candidates),
            "min_jd_count": args.min_jd_count,
            "missing": len(missing),
            "underrepresented": len(underrep),
            "abbreviation_notes": len(abbrev_notes),
            "stuffing_risk": len(stuffing),
            "excluded_skill_leaks": len(leaks),
            "content_checks": len(checks),
        },
        "note": "No numeric ATS score is given - semantic fit and honesty outrank counts.",
    }
    if warnings:
        out["warnings"] = warnings
    if missing:
        out["missing"] = [{"term": t, "jd_count": c} for t, c in missing]
    if underrep:
        out["underrepresented"] = [
            {"term": t, "jd_count": jc, "resume_count": rc} for t, jc, rc in underrep
        ]
    if abbrev_notes:
        out["abbreviation_hygiene"] = abbrev_notes
    if stuffing:
        out["stuffing_risk"] = [{"term": t, "resume_count": c} for t, c in stuffing]
    if leaks:
        out["excluded_skill_leaks"] = leaks
    if unbacked_skills:
        out["unbacked_skills"] = unbacked_skills
    if prompt_injections:
        out["prompt_injections"] = prompt_injections
    if checks:
        out["content_checks"] = checks
    if not (missing or underrep or abbrev_notes or stuffing or leaks or checks or warnings):
        out["clean"] = True

    if args.json:
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0

    hints = []
    if missing or underrep:
        hints.append("Add a term only when the candidate genuinely has that experience - "
                     "otherwise record it as a gap in the change log")
    if checks:
        hints.append("Fix the content checks in resume_content.json, then re-run this audit")
    hints.append("Run `python3 scripts/build_resume_docx.py --content <file> --pdf` once the content is settled")
    axi.emit(out, hints=hints)
    return 0


if __name__ == "__main__":
    sys.exit(main())
