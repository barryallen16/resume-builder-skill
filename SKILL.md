---
name: resume-builder
description: Use this skill to CREATE a tailored, ATS-friendly software engineer resume (and optionally a cover letter) as a .docx/.pdf file - not to review, critique, or score an existing one. Trigger on requests like "write my resume for this job", "build me a FAANG-style resume", "tailor my resume to this job description", "make a resume for [Company]'s [Role] posting", "create an ATS-friendly resume", or any request whose deliverable is a new or updated resume file. Also handles keeping a persistent profile of the candidate's full work history so future resumes can be tailored quickly without re-collecting everything from scratch, and logging every resume actually generated (with company, role, job description, and date) so past applications can be tracked and duplicate applications flagged. Do not use this for resume review/feedback/ATS-scoring of an already-written resume - that is a different task.
---

# Resume Builder (Fast 2-Step Agent Architecture)

Creates tailored, ATS-friendly resumes for software engineering (and adjacent) roles end to end:
tailors background to a job description, compiles `.docx` and `.pdf`, verifies page limits deterministically with **zero vision tokens**, records the application, and archives the output.

> [!IMPORTANT]
> **Token Optimization Contract**: All critical drafting rules, banned verbs, engineering bullet formulas, and data schemas are **fully self-contained in this file**. You do **NOT** need to read external files in `references/` during routine drafting. Do **NOT** generate separate `strategy.txt`, `gaps.txt`, or `changelog.txt` files unless the user explicitly asks for them.

---

## Fast 2-Turn Workflow

```mermaid
flowchart LR
    A["1. Check & Load<br><code>pipeline.py check</code>"] --> B["2. Tailor Content<br>Draft <code>resume_content.json</code>"]
    B --> C["3. Execute Pipeline<br><code>pipeline.py run</code>"]
    C --> D["Done!<br>Verified 1-page PDF"]
```

### Turn 1: Pre-Draft Check & Load Candidate Profile
Run the pre-draft check to confirm profile availability and verify no duplicate application exists:

```bash
python3 scripts/pipeline.py check --company "Acme Corp" --role "Backend Engineer"
```
- If an exact duplicate exists (exit code 1): Stop and confirm with candidate before proceeding (or pass `--force` to `run`).
- If profile is missing: Interview candidate, write `new_info.json`, and run `python3 scripts/resume_store.py profile update --json new_info.json`.
- **Locked Profile Path Constraint**: The candidate master profile is locked strictly to `resume_data/profile.json` (or `~/resume_data/profile.json`).
Never search, scrape, or load candidate profiles from previous application archives, git history, or scratch directories.
All tailoring must originate exclusively from this single locked master record.

### Turn 2: Tailor & Execute Unified Pipeline
Draft `resume_content.json` following the writing rules below. Then run the automated build, layout verification, audit, and recording pipeline in **one single command**:

```bash
python3 scripts/pipeline.py run --content resume_content.json --jd job_description.txt \
  --company "Acme Corp" --role "Backend Engineer" [--job-id "<source:ext_id>"]
```

What `pipeline.py run` executes automatically:
1. Compiles ATS-compliant `.docx` and `.pdf` (via LibreOffice). Add `--md` or `--txt` if requested.
2. **Deterministic Page-Budget Check**: Verifies PDF page count (target 1 page). If it overflows, exits code 1 with exact advice on trimming bullets - **no vision or image tokens needed**.
3. **ATS Hyphen Check**: Ensures line-end hyphens survived PDF extraction intact.
4. **Crown Jewel Signal Retention Audit**: Scans `profile.json` for high-impact comparative benchmarks (e.g. OpenAI o200k, IEEE, arXiv, AUC) and fails closed if any flagship metric was omitted.
5. **Keyword Audit**: Reports missing must-have terms and flags any `excluded_skills` leaks.
6. **Durable Recording**: Stores copy under `resume_data/applications/<id>/` and updates tracker index.
7. **Desktop Archive**: Copies PDF directly to `~/Desktop/resume-applications/<First_Last>_<Role>.pdf`.
Only the PDF file is placed in `~/Desktop/resume-applications/`.
All other artifacts (.docx, .md, .txt, JSON, JD) are placed under `~/Desktop/resume-applications/temp/<DD>-<mmm>/`.
Working directory stays clean with zero scattered artifacts.
8. **Web Tracker Sync**: Updates phone tracker at `/tracker/` (gracefully skips if offline).
9. **Jobpipe Sync**: Auto-marks `is_applied = 1` in `jobs.db` when `--job-id` is provided.

In your final response to the user, provide a friendly completion summary and include 2-4 bullet points under **Gaps & Verification Notes** if any unverified numbers or missing JD requirements exist.

---

## Resume Writing Rules & Quality Standards

### 1. Formatting Constraints & The Trimming Ladder
- **Page Budget**: Strict **1 page** for early-to-mid career (<8 years).
**2 pages permitted only for Staff+, Principal, Architects, or 8+ years** (page 2 must fill at least 60%; never allow a 2-3 line spillover).
- **The Trimming Ladder (When Overflow Occurs)**:
When content spills onto page 2, follow this ladder to bring it to 1 page without degrading quality:
  1. **Level 1 (Cross-Section Deduplication)**: Strip duplicate details across sections (e.g. do not duplicate an IEEE publication in both Education and Awards).
  2. **Level 2 (Horizontal Spacing)**: Tighten company/location/date headers that cause single words or dates to wrap onto a second line.
  3. **Level 3 (Prune Secondary Bullets)**: Drop secondary bullets from lower-priority projects (e.g. reduce a project from 2 bullets to 1 bullet).
  4. **Strictly Banned**: Never compress a bullet by dropping a crown-jewel comparative benchmark (e.g. "OpenAI o200k", "mBERT", "arXiv", "IEEE", "0.8372 AUC"). Signal density always takes precedence over generic filler.
- **ATS Safety**: Single-column body layout only.
No tables, text boxes, columns, headers/footers, or graphics.
Standard fonts only (Calibri, Arial, Garamond), 10pt minimum body text.

### 2. Section Order by Seniority

ATS parsers require standard headings. Choose `section_order` based on JD seniority:

| Seniority Signal | Section Order (after contact + headline/summary) |
|---|---|
| **New Grad / Intern / <3 years** | Skills, Education, Projects, Work Experience, Awards |
| **Mid-level / Default** | Skills, Work Experience, Education, Projects, Awards |
| **Senior / Staff / 8+ years** | Skills, Work Experience, Projects (architecture-heavy first), Education, Awards |

Standard heading names: `Skills`, `Work Experience`, `Education`, `Projects`, `Awards, Accolades and Certifications`.

### 3. Headline & Summary Formula (The 6-Second Screen)
Recruiters spend an average of 6 to 7 seconds on an initial screen before deciding whether to keep reading.
The top of the resume must hook the reader immediately with three elements: **[Title] + [Credibility] + [Proof]**.
- **Headline**: Replaces generic "Professional Summary".
Aim for under 10 words, role-first, signaling depth:
*e.g. "Senior Backend Engineer | Distributed Systems & High-Throughput Pipelines"*
- **Summary**: Maximum 40-50 words written LAST.
Combines target title, scope of credibility (years, scale, or domain depth), and a quantifiable proof anchor:
*e.g. "Senior Backend Engineer with 6 years scaling distributed payment systems. Architected event-driven Kafka pipelines handling 80k QPS while cutting P99 latency by 40% and saving $35k/year in cloud infrastructure."*

### 4. Contact Information
Single line, pipe-separated (`|`): Full Name, personal phone, city/state, personal email, LinkedIn, optional GitHub/portfolio.
Never include full street addresses, company emails, or photos.

### 5. Skills Section (Organized & Front-Loaded)
Engineering managers spend roughly 40 seconds reviewing a resume and increasingly distrust stacked skills lists that lack demonstrated depth.
Treat this section as an index of verified capabilities, not an ungrounded keyword dump.
- **Front-Load Target Skills**: Order skill categories and items so the exact technologies demanded by the target job description appear first.
- **Group by Category**: Separate categories cleanly:
`Languages: Go | Python | Java | SQL`
`Cloud & Data: AWS | PostgreSQL | Kafka | Redis`
- **Evidence Requirement**: Every primary skill listed here must appear inside at least one Work Experience or Projects bullet with context.
- **Excluded Skills**: Suppress technologies listed in `excluded_skills` (e.g. jQuery, SVN) unless explicitly required by the job posting.

---

### 6. Work Experience: Problem-Consequence Framing & Google XYZ

Format header: `Company, Location | Title | MM/YYYY - MM/YYYY (or Present)`.
Engineering managers look for candidates who write resumes like a list of problems they solved or made smaller.
Every bullet must show the business consequence attached to the engineering effort.

#### Bullet Sequence Formulas

- **Tool Placement Rule**: Place tools at the end as supporting detail, never at the start as the headline.
- **Project Origin Clause**: When noted in candidate profile notes, include why the work was prioritized without inventing backstory.

1. **Primary Sequence (Google XYZ with Business Logic)**:
Use whenever a verified metric exists.
Follow: **[Active Technical Verb] -> [Task / Problem Solved] -> [Metric / Business Logic] -> [Outcome / Consequence]**.
*Formula: Accomplished [X], as measured by [Y], by doing [Z].*

2. **Fallback Sequence (No Metric Available - Never Force or Fabricate)**:
If a metric does not exist, do not invent one.
Follow: **[Active Technical Verb] -> [Contribution / Architectural Action] -> [Impact / Business Consequence]**.

#### Quantify Time and Money Saved via Business Logic
Anchor accomplishments with real financial and operational impact:
- **Money Saved**: Cloud infrastructure (AWS/GCP spend cut by $X/month), database rightsizing, licensing costs eliminated.
- **Time Saved**: Engineering toil eliminated (e.g. saving 15 engineering hours/week), CI/CD deploy cycle cut from 45m to 6m.
- **System Scale & Latency**: Throughput (QPS), P95/P99 latency reductions in ms, concurrent active connections.
- **Reliability & Risk**: Outage frequency reduced, data loss prevented during peak sales, SLA uptime maintained at 99.99%.

#### Zero Fabrication Policy (Hard Constraint)
Never invent numbers, tools, or ownership.
Every metric must trace to `profile.json` or candidate confirmation.
If a metric is unverified, keep the honest qualitative wording using the Fallback Sequence, or flag it under **Verification Notes**.

#### Anti-"AI Slop" Guidelines (2026 Standards)
- **Banned Generic Filler Verbs**: Do NOT use *"leveraged"*, *"spearheaded"*, *"orchestrated"*, *"championed"*, *"pioneered"*, or *"utilized"*.
Avoid robotic buzzwords: *"delve"*, *"tapestry"*, *"multifaceted"*, *"game-changer"*, *"cutting-edge"*.
- **Required Technical Verbs**: Use precise engineering action verbs: *"Architected"*, *"Profiled"*, *"Refactored"*, *"Migrated"*, *"Benchmarked"*, *"Decomposed"*, *"Hardened"*, *"Provisioned"*, *"Automated"*.
- **Consequence-Driven "Why"**: State the problem and consequence clearly (e.g., *"decoupled billing via Kafka to eliminate synchronous database locks, preventing checkout drop-offs"*).

#### Humanization / De-AI Checklist
- [ ] No banned filler verbs in any section.
- [ ] No two adjacent bullets open with the same verb or grammatical structure.
- [ ] Sentence lengths vary; rhythmic variety across bullets.
- [ ] Third-person telegraphic: drop "I", "my", "we", and needless articles.
- [ ] Understated numbers: never round up (e.g., 6.7 is "over 6.5", never "nearly 7").
- [ ] Cut filler phrases on sight: *in order to* $\rightarrow$ *to*, *responsible for* $\rightarrow$ *built/led*, *at this point in time* $\rightarrow$ *now*.

---

### 7. Projects, Education, Awards
- **Projects**: Filter and select projects sharing the **exact tech stack** described or demanded by the target job description.
Do not select generic or mismatched projects when matching technical work exists in the profile.
- **Faceted Selection**: Projects in `profile.json` contain structured `facets` (e.g. `systems_performance`, `backend_distributed`, `ml_nlp`, `application_security`).
Inspect the target JD and select bullets directly from the matching facet (e.g. use `systems_performance` for Rust/low-level roles, `backend_distributed` for FastAPI/Docker/concurrency roles, and `ml_nlp` for LLM/evaluation roles).
Provide 2-4 achievement bullets per project using the problem-outcome sequence.
Heading: `Name, Tech1, Tech2` with optional hyperlink.
- **Education**: Degree, grad year, school, location.
Include GPA only if $\ge 3.5/4.0$.
- **Awards**: `Year | Notable quantified win | Name of award`.
Skip section if nothing genuinely relevant exists.

### 8. Keyword Optimization & The Top-Third Test
- **Contextual Co-occurrence**: Embed must-have JD tools and domain concepts inside concrete Work Experience bullets, not in disconnected keyword dumps.
- **Surface 2026 Competencies**: Cloud FinOps / spend optimization, AI/vector search, and modern observability (OpenTelemetry, SLO/SLA management).
- **Abbreviations**: Spell out acronyms at least once: *"Google Cloud Platform (GCP)"*, *"Amazon Web Services (AWS)"*.
- **The Top-Third Test**: A recruiter's initial screen takes 6 to 7 seconds.
The top third of page 1 (headline, summary, skills, and current role's first bullets) must independently sell the candidacy.

### 9. What Never Belongs
Omit photos, date of birth, age, marital status, full street addresses, salary history/expectations, generic hobbies, and "References available on request".

### 10. Optional Cover Letter
If requested: Keep under 1 page, reader benefit first, address a named human, develop one specific story, and close with a date-owned next step.

---

## Data Schemas

### `resume_content.json` (Input to `pipeline.py run`)

```jsonc
{
  "contact": {
    "name": "Jayadithya R",
    "phone": "+91 ...",
    "location": "Chennai, India",
    "email": "name@example.com",
    "linkedin": "linkedin.com/in/...",
    "github": "github.com/..."
  },
  "headline": "Backend Engineer, 4 years scaling Go & distributed pipelines",
  "summary": "Specialized in event-driven microservices and database query optimization. Architected Kafka pipelines cutting P99 latency by 40% at 80k QPS.",
  "skills": [
    {"category": "Languages", "items": ["Go", "Python", "SQL"]},
    {"category": "Infrastructure", "items": ["AWS", "Docker", "PostgreSQL", "Kafka"]}
  ],
  "experience": [
    {
      "company": "Acme Cloud",
      "location": "Bengaluru, India",
      "title": "Software Engineer",
      "start": "03/2023",
      "end": "Present",
      "bullets": [
        "Architected Kafka event streams to decouple checkout from inventory, achieving zero message loss during peak sales at 80k QPS.",
        "Profiled relational queries and re-indexed PostgreSQL partitions, reducing RDS CPU utilization by 35%."
      ]
    }
  ],
  "education": [
    {
      "degree": "B.Tech in Computer Science",
      "school": "University Name",
      "location": "City, India",
      "grad_year": "2024",
      "achievements": []
    }
  ],
  "projects": [
    {
      "name": "CacheEngine",
      "tech": ["Go", "Raft"],
      "url": "github.com/user/cache-engine",
      "bullets": [
        "Engineered an in-memory key-value cache with consistent hashing and leader election, sustaining 65k read QPS."
      ]
    }
  ],
  "awards": [],
  "section_order": [
    "contact", "headline_summary", "skills", "experience", "education", "projects", "awards"
  ]
}
```

### `profile.json` (Locked Master Record under `resume_data/profile.json`)
The candidate's cumulative work history.
Read strictly from this single locked location (or `~/resume_data/profile.json`).
Structure matches `resume_content.json`, but contains **all** past accomplishments, `excluded_skills: [...]`, and optional binding `agent_notes: "..."` per job/project.
Update incrementally with:
`python3 scripts/resume_store.py profile update --json new_info.json`.

---

## Utility Scripts Reference

- `scripts/pipeline.py` - Unified CLI: pre-draft duplicate checks, automated build, deterministic page-budget check, audit, recording, and desktop archive.
- `scripts/build_resume_docx.py` - ATS docx/PDF builder.
- `scripts/keyword_audit.py` - Deterministic keyword coverage auditor.
- `scripts/resume_store.py` - Low-level profile and application tracker store (`profile show`, `app list`, `app view`).
- `scripts/tracker_push.py` - Syncs applications to the Grey Matter web tracker (`/tracker/`).
- `scripts/archive_resume.py` - Archives finished resume PDF directly to `~/Desktop/resume-applications/` and mirrors to `temp/<DD>-<mmm>/`.
