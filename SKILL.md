---
name: resume-builder
description: Create a tailored, ATS-friendly software engineer resume (and optional cover letter) as .docx/.pdf. Trigger on requests to write, build, or tailor a resume for a job posting, manage the candidate's persistent work-history profile, or log sent applications. Do not use for reviewing, critiquing, or scoring an existing resume.
---

# Resume Builder

Creates tailored, ATS-friendly resumes end to end: tailors background to a job description, compiles `.docx` and `.pdf`, checks page limits with zero vision tokens, audits keywords and benchmarks, and archives the output.

> [!IMPORTANT]
> **Token Contract**: All drafting rules and schemas are in this file.
> Do **not** read `references/` during routine runs.
> Do **not** generate `strategy.txt`, `gaps.txt`, or `changelog.txt` unless asked.

---

## 2-Turn Workflow

### Turn 1: Check Duplicates & Load Profile Digest
```bash
python3 scripts/pipeline.py check --company "Acme Corp" --role "Backend Engineer" --jd job_description.txt
```
- Exit code 1 (`duplicate_found`): Stop and confirm with the user (or pass `--force` to `run`).
- Missing profile: Interview candidate, write `new_info.json`, and run `python3 scripts/resume_store.py profile update --json new_info.json`.
- Passing `--jd` returns `profile_digest` (core history, top matching projects, and `description` + `jd_hits` for `other_projects`) so you do not need to read all of `profile.json`.
- If an `other_projects` entry looks relevant to the JD, inspect its facets with `python3 scripts/resume_store.py profile show --projects name1,name2`.
- **Locked Profile Path**: Read candidate history only from `resume_data/profile.json` (or `~/resume_data/profile.json`), never from old application archives or scratch files.

### Turn 2: Draft & Run Pipeline
Draft `resume_content.json`, then run:
```bash
python3 scripts/pipeline.py run --content resume_content.json --jd job_description.txt \
  --company "Acme Corp" --role "Backend Engineer" [--job-id "<source:ext_id>"]
```
This automatically:
1. Builds `.docx` and `.pdf` via LibreOffice (add `--md` or `--txt` if requested).
2. Verifies page count deterministically (0 vision tokens; exits 1 on overflow).
3. Checks PDF line-end hyphens, crown-jewel signal retention, and JD keyword/slop/excluded-skill audits.
4. Records the application under `resume_data/applications/<id>/` and archives the PDF to `~/Desktop/resume-applications/<DD>-<mmm>/` (non-PDF artifacts go to `temp/<DD>-<mmm>/`).
5. Syncs web tracker and marks `is_applied = 1` in `jobs.db` if `--job-id` is given.

Before listing a missing JD requirement under **Gaps & Verification Notes**, check `other_projects` and run `python3 scripts/resume_store.py profile show --search term1,term2` to confirm it is absent from `profile.json`.
End your reply with a concise summary and 2-4 bullets under **Gaps & Verification Notes** for any unverified numbers or confirmed missing JD requirements.

---

## Writing Rules

### Formatting & Trimming Ladder
- **Page Budget**: 1 page for <8 years experience.
  2 pages allowed only for Staff+/8+ years (page 2 must be >=60% full).
- **Trimming Order on Overflow**:
  1. Remove cross-section duplicates.
  2. Tighten headers that wrap onto a second line.
  3. Drop secondary bullets from lower-priority projects.
  4. Never drop crown-jewel comparative benchmarks (e.g. `OpenAI o200k`, `mBERT`, `arXiv`, `IEEE`, `AUC`).
- **ATS Safety**: Single-column body only; no tables, text boxes, columns, headers/footers, or graphics; use Calibri, Arial, or Garamond at >=10pt.

### Section Order & Headings
Use exact headings: `Skills`, `Work Experience`, `Education`, `Projects`, `Awards, Accolades and Certifications`.

| Seniority Signal | Section Order (after contact + headline/summary) |
|---|---|
| New Grad / Intern / <3y | Skills, Education, Projects, Work Experience, Awards |
| Mid-level / Default | Skills, Work Experience, Education, Projects, Awards |
| Senior / Staff / 8+y | Skills, Work Experience, Projects, Education, Awards |

### Content Standards
- **Contact**: Single pipe-separated line (`Name | Phone | City, State | Email | LinkedIn | GitHub/Website`).
  No street address, company email, or photo.
- **Headline & Summary**: Headline <10 words (`Role | Core Strength`).
  Summary <=50 words written last: `[Title] + [Credibility] + [Quantified Proof]`.
- **Skills**: Group by category, front-load JD stack, back every primary skill with a bullet, and omit `excluded_skills` unless the JD asks for them.
- **Experience**: Header `Company, Location | Title | MM/YYYY - MM/YYYY`.
  Use `[Technical Verb] -> [Task/Problem] -> [Metric/Business Logic] -> [Outcome]` when verified metrics exist, or `[Technical Verb] -> [Action] -> [Impact]` when no metric exists.
  Put tools at the end of bullets, respect `agent_notes`, and never invent numbers or scope.
  Ask the candidate for verifiable metrics (time saved, speed, scale, accuracy) before falling back to metric-less bullets.
  When the JD values AI or LLM skills, lead relevant roles or projects with a verified AI outcome backed by metrics, and keep AI tools in Skills tied to those bullets.
- **Projects / Education / Awards**: Pick projects matching the JD stack and pull bullets from the matching `facets` entry in `profile.json` (2-4 bullets per project, heading `Name, Tech1, Tech2`).
  Include the repo or live `url` from `profile.json` when present, especially on AI projects.
  Include GPA only if >=3.5/4.0.
  Omit Awards if none are relevant.
- **Keywords & Hygiene**: Map core JD terms naturally into bullets without chasing 100% JD coverage or forcing terms to clear `missing_jd_terms`.
  Keep only wording and terms the candidate can defend with a concrete story in an interview.
  Spell out acronyms once (e.g. `Amazon Web Services (AWS)`), and omit PII, hobbies, and "References available on request".
- **Anti-Slop**: Never use `leveraged`, `spearheaded`, `orchestrated`, `championed`, `pioneered`, `utilized`, `delve`, `tapestry`, `multifaceted`, `game-changer`, or `cutting-edge`.
  Ban generic summary clichés such as `results-driven`, `proven track record`, and `operational excellence`.
  Prefer `Architected`, `Profiled`, `Refactored`, `Migrated`, `Benchmarked`, `Decomposed`, `Hardened`, `Provisioned`, `Automated`.
  Drop `I`, `my`, `we`, `our`, vary opening verbs, never round numbers up, and cut filler (`in order to` -> `to`, `responsible for` -> `built/led`).
- **Cover Letter (if requested)**: <1 page, named recipient if known, one concrete story, date-owned next step.

---

## `resume_content.json` Schema
```jsonc
{
  "contact": {"name": "", "phone": "", "location": "", "email": "", "linkedin": "", "github": ""},
  "headline": "",
  "summary": "",
  "skills": [{"category": "Languages", "items": ["Go", "Python"]}],
  "experience": [{"company": "", "location": "", "title": "", "start": "MM/YYYY", "end": "Present", "bullets": [""]}],
  "education": [{"degree": "", "school": "", "location": "", "grad_year": "", "achievements": []}],
  "projects": [{"name": "", "tech": ["Go"], "url": "", "bullets": [""]}],
  "awards": [{"year": "", "achievement": "", "name": ""}],
  "section_order": ["contact", "headline_summary", "skills", "experience", "education", "projects", "awards"]
}
```

## Scripts Reference
- `scripts/pipeline.py` - `check` (duplicates + `--jd` profile digest) and `run` (build, page check, audits, archive, sync).
- `scripts/resume_store.py` - `profile show [--summary] [--fields a,b] [--projects a,b] [--search term1,term2]`, `profile update --json <file>`, `app list`, `app view`.
- `scripts/build_resume_docx.py`, `scripts/keyword_audit.py`, `scripts/signal_audit.py`, `scripts/tracker_push.py`, `scripts/archive_resume.py`.
