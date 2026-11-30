#!/usr/bin/env python3
"""
signal_audit.py

Deterministic audit verifying that high-signal comparative benchmarks,
frontier model comparisons, and candidate crown jewels from profile.json
are retained in resume_content.json.

Prevents agents and layout optimizers from quietly dropping tier-1 metrics
(e.g. "50.2% fewer tokens than OpenAI o200k" or "First-author IEEE")
to satisfy single-page budget constraints.

Usage:
    python3 signal_audit.py --content resume_content.json --profile ~/resume_data/profile.json
    python3 signal_audit.py --content resume_content.json --profile ~/resume_data/profile.json --json

Exit codes:
    0  all crown jewels and flagship comparative anchors preserved
    1  one or more flagship anchors were dropped from the resume
    2  usage error
"""

import argparse
import json
import os
import re
import sys
from typing import Dict, List, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import axi  # noqa: E402


DESCRIPTION = "Verify retention of candidate crown-jewel benchmarks from profile.json"

# Auto-detected high-signal patterns in profile bullets if not explicitly tagged
FRONTIER_ANCHOR_PATTERNS = [
    re.compile(r"\bOpenAI(?:\s+o200k)?\b", re.IGNORECASE),
    re.compile(r"\barXiv:\d+\.\d+\b", re.IGNORECASE),
    re.compile(r"\bIEEE\s+[A-Z0-9-]+\b", re.IGNORECASE),
    re.compile(r"\b0\.\d{3,4}\s+AUC\b", re.IGNORECASE),
    re.compile(r"\b(?:36\.9%|50\.2%)\b"),
    re.compile(r"\b3\.1x\s+VRAM\b", re.IGNORECASE),
]


def normalize_slug(text: str) -> str:
    """Normalize project/company names for fuzzy matching."""
    return re.sub(r"[^a-z0-9]", "", text.lower())


def extract_item_text(item: dict) -> str:
    """Flatten all text fields inside a resume or profile section."""
    parts = []
    if "headline" in item:
        parts.append(item["headline"])
    if "summary" in item:
        parts.append(item["summary"])
    if "bullets" in item and isinstance(item["bullets"], list):
        parts.extend(item["bullets"])
    if "description" in item:
        parts.append(item["description"])
    return " ".join(parts)


def find_crown_jewels_for_project(proj: dict) -> List[str]:
    """Retrieve explicit crown jewels or auto-extract high-signal frontier anchors."""
    jewels = []
    # 1. Explicitly configured crown jewels
    if "crown_jewels" in proj and isinstance(proj["crown_jewels"], list):
        jewels.extend(proj["crown_jewels"])

    # 2. Extract from bullets marked crown_jewel
    for b in proj.get("bullets", []):
        if isinstance(b, dict) and b.get("crown_jewel"):
            jewels.append(b.get("text", ""))

    # 3. Auto-detect frontier anchors if no explicit jewels are configured
    if not jewels:
        full_text = extract_item_text(proj)
        for pattern in FRONTIER_ANCHOR_PATTERNS:
            match = pattern.search(full_text)
            if match:
                jewels.append(match.group(0))

    return list(dict.fromkeys(jewels))  # deduplicate preserving order


def audit_signal_retention(content: dict, profile: dict) -> Tuple[bool, List[Dict[str, str]]]:
    """
    Compare drafted resume_content against profile.
    Returns (passed, list_of_violations).
    """
    violations = []

    # 1. Audit Projects
    profile_projects = {
        normalize_slug(p.get("name", "")): p
        for p in profile.get("projects", [])
    }
    content_projects = content.get("projects", [])

    for drafted in content_projects:
        draft_slug = normalize_slug(drafted.get("name", ""))
        matched_profile_proj = profile_projects.get(draft_slug)
        if not matched_profile_proj:
            # Try partial matching (e.g. tamil-tokenizer vs partha-tamil-tokenizer)
            for p_slug, p_obj in profile_projects.items():
                if draft_slug in p_slug or p_slug in draft_slug:
                    matched_profile_proj = p_obj
                    break

        if matched_profile_proj:
            required_jewels = find_crown_jewels_for_project(matched_profile_proj)
            draft_text = extract_item_text(drafted)

            for jewel in required_jewels:
                # Check presence case-insensitively
                escaped = re.escape(jewel)
                if not re.search(escaped, draft_text, re.IGNORECASE):
                    # Also check if it was promoted to the top-level summary
                    summary_text = content.get("summary", "")
                    if not re.search(escaped, summary_text, re.IGNORECASE):
                        violations.append({
                            "section": "projects",
                            "item": drafted.get("name", "Unknown Project"),
                            "missing_anchor": jewel,
                            "reason": f"Flagship anchor '{jewel}' from profile was omitted in draft bullets.",
                        })

    # 2. Audit Experience (e.g. arXiv paper identifiers, compiler architectures)
    profile_exp = {
        normalize_slug(e.get("company", "")): e
        for e in profile.get("experience", [])
    }
    for drafted_job in content.get("experience", []):
        job_slug = normalize_slug(drafted_job.get("company", ""))
        matched_prof_job = profile_exp.get(job_slug)
        if matched_prof_job:
            exp_jewels = matched_prof_job.get("crown_jewels", [])
            if not exp_jewels:
                job_full = extract_item_text(matched_prof_job)
                for pattern in FRONTIER_ANCHOR_PATTERNS:
                    match = pattern.search(job_full)
                    if match:
                        exp_jewels.append(match.group(0))

            draft_job_text = extract_item_text(drafted_job)
            for jewel in exp_jewels:
                escaped = re.escape(jewel)
                if not re.search(escaped, draft_job_text, re.IGNORECASE):
                    violations.append({
                        "section": "experience",
                        "item": drafted_job.get("company", "Unknown Company"),
                        "missing_anchor": jewel,
                        "reason": f"Flagship anchor '{jewel}' from profile was omitted in job bullets.",
                    })

    passed = len(violations) == 0
    return passed, violations


def main():
    parser = argparse.ArgumentParser(description=DESCRIPTION)
    parser.add_argument("--content", required=True, help="Path to resume_content.json")
    parser.add_argument("--profile", required=False, help="Path to profile.json (defaults to ~/resume_data/profile.json)")
    parser.add_argument("--json", action="store_true", help="Emit raw JSON instead of TOON")
    axi.add_version(parser)
    args = parser.parse_args()

    # Resolve profile path
    prof_path = args.profile
    if not prof_path:
        home_prof = os.path.expanduser("~/resume_data/profile.json")
        local_prof = os.path.join(_HERE, "..", "resume_data", "profile.json")
        prof_path = home_prof if os.path.isfile(home_prof) else local_prof

    if not os.path.isfile(args.content):
        axi.fail(f"Content file not found: {args.content}", hint="Provide a valid path to resume_content.json")
    if not os.path.isfile(prof_path):
        axi.fail(f"Profile file not found: {prof_path}", hint="Provide a valid path to candidate profile.json")

    try:
        with open(args.content, "r", encoding="utf-8") as f:
            content = json.load(f)
        with open(prof_path, "r", encoding="utf-8") as f:
            profile = json.load(f)
    except json.JSONDecodeError as e:
        axi.fail(f"JSON decode error: {e}", hint="Ensure content and profile are valid JSON")

    passed, violations = audit_signal_retention(content, profile)

    if args.json:
        result = {
            "passed": passed,
            "violations_count": len(violations),
            "violations": violations,
        }
        print(json.dumps(result, indent=2))
        sys.exit(0 if passed else 1)

    if not passed:
        lines = [
            f"FAIL: {v['item']} ({v['section']}): {v['reason']}"
            for v in violations
        ]
        axi.fail(
            "Flagship crown jewel benchmarks were dropped from resume:\n  - " + "\n  - ".join(lines),
            hint=(
                "Do NOT cut top comparative anchors (e.g. OpenAI o200k, arXiv paper IDs, AUC metrics) "
                "to fit the 1-page budget. Tighten horizontal phrasing or drop secondary bullets instead."
            ),
        )

    axi.emit({
        "status": "PASS",
        "anchors_verified": "All flagship benchmarks and crown-jewel comparisons preserved.",
    })
    sys.exit(0)


if __name__ == "__main__":
    main()
