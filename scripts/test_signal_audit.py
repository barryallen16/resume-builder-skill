"""
test_signal_audit.py

Unit tests for signal_audit.py ensuring crown-jewel benchmarks from profile.json
are strictly preserved in resume_content.json.
"""

import json
import os
import subprocess
import sys
import tempfile
import pytest

from signal_audit import audit_signal_retention, find_crown_jewels_for_project


def test_find_crown_jewels_explicit():
    proj = {
        "name": "partha-tamil-tokenizer",
        "crown_jewels": ["OpenAI o200k", "mBERT", "1,135-token"],
        "bullets": ["Some bullet"]
    }
    jewels = find_crown_jewels_for_project(proj)
    assert jewels == ["OpenAI o200k", "mBERT", "1,135-token"]


def test_find_crown_jewels_auto_detection():
    proj = {
        "name": "partha-tamil-tokenizer",
        "description": "Yields 50.2% fewer tokens than OpenAI o200k on corpora, outperforms mBERT by 36.9%",
        "bullets": []
    }
    jewels = find_crown_jewels_for_project(proj)
    assert any("OpenAI" in j for j in jewels)


def test_audit_signal_retention_passes_when_jewels_present():
    profile = {
        "projects": [
            {
                "name": "partha-tamil-tokenizer",
                "crown_jewels": ["OpenAI o200k", "mBERT"],
                "bullets": ["Yielding 50.2% fewer tokens than OpenAI o200k on foundation corpora"]
            }
        ]
    }
    content = {
        "projects": [
            {
                "name": "partha-tamil-tokenizer",
                "bullets": [
                    "Engineered 1,135-token vocabulary in Rust, yielding 50.2% fewer tokens than OpenAI o200k.",
                    "Outperformed mBERT by 36.9% on Tamil wiki."
                ]
            }
        ]
    }
    passed, violations = audit_signal_retention(content, profile)
    assert passed is True
    assert len(violations) == 0


def test_audit_signal_retention_fails_when_jewel_missing():
    profile = {
        "projects": [
            {
                "name": "partha-tamil-tokenizer",
                "crown_jewels": ["OpenAI o200k", "mBERT"],
                "bullets": ["Yielding 50.2% fewer tokens than OpenAI o200k on foundation corpora"]
            }
        ]
    }
    # Deliberately omit OpenAI o200k to simulate agent cutting it to fit page budget
    content = {
        "projects": [
            {
                "name": "partha-tamil-tokenizer",
                "bullets": [
                    "Engineered 1,135-token vocabulary in Rust.",
                    "Outperformed mBERT by 36.9% on Tamil wiki."
                ]
            }
        ]
    }
    passed, violations = audit_signal_retention(content, profile)
    assert passed is False
    assert len(violations) == 1
    assert violations[0]["missing_anchor"] == "OpenAI o200k"
    assert violations[0]["item"] == "partha-tamil-tokenizer"


def test_cli_signal_audit_exit_code():
    here = os.path.dirname(os.path.abspath(__file__))
    script_path = os.path.join(here, "signal_audit.py")

    profile_data = {
        "projects": [
            {
                "name": "partha-tamil-tokenizer",
                "crown_jewels": ["OpenAI o200k"],
                "bullets": ["Beat OpenAI o200k"]
            }
        ]
    }
    passing_content = {
        "projects": [
            {"name": "partha-tamil-tokenizer", "bullets": ["Beats OpenAI o200k easily."]}
        ]
    }
    failing_content = {
        "projects": [
            {"name": "partha-tamil-tokenizer", "bullets": ["Just a tokenizer."]}
        ]
    }

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f_prof, \
         tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f_pass, \
         tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f_fail:
        json.dump(profile_data, f_prof)
        json.dump(passing_content, f_pass)
        json.dump(failing_content, f_fail)
        p_prof, p_pass, p_fail = f_prof.name, f_pass.name, f_fail.name

    try:
        # 1. Passing case
        res_pass = subprocess.run([sys.executable, script_path, "--content", p_pass, "--profile", p_prof], capture_output=True, text=True)
        assert res_pass.returncode == 0, f"Expected 0, got {res_pass.returncode}: {res_pass.stdout} {res_pass.stderr}"

        # 2. Failing case
        res_fail = subprocess.run([sys.executable, script_path, "--content", p_fail, "--profile", p_prof], capture_output=True, text=True)
        assert res_fail.returncode == 1, f"Expected 1, got {res_fail.returncode}: {res_fail.stdout}"
        assert "OpenAI o200k" in res_fail.stdout
    finally:
        for p in [p_prof, p_pass, p_fail]:
            if os.path.exists(p):
                os.remove(p)
