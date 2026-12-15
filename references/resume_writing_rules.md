# Resume Writing Rules

Read this before drafting any resume content. These rules exist because most
resumes are read by an Applicant Tracking System (ATS) before any human sees
them - the ATS parses your document into fields and often auto-rejects or
badly mis-ranks anything it can't parse cleanly. Everything here optimizes
for "survives the ATS parse" first, "wins the 30-second human skim" second.

## 1. Formatting rules (handled by the docx script, but know why)

- **Author in Word/Google Docs, submit PDF.** ATS parsers are tuned on
  Word/Docs output - Photoshop, design tools, and online builders produce
  layouts that parse badly or not at all. Always confirm the PDF's text is
  highlightable/selectable; if it isn't, the ATS can't read it either.
- **Page budget: 1 page for <8 years, 2 pages permitted for 8+ years/Staff+.**
  For students, early career, and mid-level candidates (<8 years), a strict
  single page remains mandatory. For Staff+, Principal, Architects, or
  candidates with 8+ years of deep experience, 2 pages is accepted and
  often expected to demonstrate architectural scope and leadership. However,
  if a second page is used, it must fill at least 60% of the page-never let an
  awkward 2-3 line spillover happen. If tailored content overflows by just a few
  lines, cut the weakest bullet rather than spilling over.
- **Standard fonts only**: Arial, Calibri, or Garamond. Anything else risks
  the ATS mangling characters during parsing.
- **10pt minimum** body text. Smaller is a common way candidates try to
  cram in more content - resist it.
- **No header/footer regions.** Content that lives in a Word header or
  footer is invisible to a lot of ATS parsers. Keep everything in the
  document body and use narrow margins (0.5") to reclaim the space instead.
- **No tables, text boxes, columns, or graphics for structural layout.**
  These are the single biggest cause of an ATS silently dropping whole
  sections. `build_resume_docx.py` already avoids all of these - don't
  add them when customizing its output.
- **No symbols or special characters in section headings.**

## 2. Section order

Use this order and these exact heading names - ATS parsers are tuned to
recognize standard headings, and deviating (e.g. "My Journey" instead of
"Work Experience") can make a whole section fail to parse:

1. **Name + contact info** at the top.
2. **Headline used as the "summary" heading** - instead of a generic
   "Professional Summary" label, put the candidate's own headline there
   (see section 3) with the actual summary sentence(s) underneath.
3. **Skills**
4. **Work Experience**
5. **Education** - move this ABOVE Work Experience only when the
   candidate is a current student, a very recent graduate, or has under
   ~3 years of experience. Otherwise experience goes first.
6. **Projects**
7. **Awards, Accolades and Certifications** (optional - only include if
   there's something genuinely relevant to show)

Set `section_order` from the JD's seniority signal (don't draft content
before deciding this - see sequencing rule in SKILL.md):

| JD signal | Section order (after contact + headline/summary) |
|---|---|
| New Grad / Intern / <3 years | Skills, Education, Projects, Work Experience, Awards |
| Mid-level / default | Skills, Work Experience, Education, Projects, Awards |
| Senior / Staff / Principal / 8+ years | Skills, Work Experience, Projects (architecture-heavy first), Education, Awards |

### Bullet Calibration by Seniority

Calibrate bullet framing and impact scope to target seniority:

| Seniority Signal | Primary Focus | Key Outcome Type |
|---|---|---|
| New Grad / Intern / <3 years | Team relief & operational unblocking | Replaced manual tasks, helped on-call, tooling adopted |
| Mid-level (2-5 years) | Measurable project impact & origin | Quantified time/cost metrics, why work was prioritized |
| Senior / Staff / 8+ years | Influence on wider organization | Cross-team adoption, projects charted from scratch, mentorship |

When the company is unfamiliar, one optional line of domain-language
mapping (company KPIs → candidate vocabulary, e.g. ARR, ROAS) is enough -
never invent experience to match it.

## 3. Writing the headline + summary (The 6-Second Screen)

Recruiters spend an average of 6 to 7 seconds on an initial scan before deciding whether to keep reading.
The headline and summary must deliver immediate clarity through three components: **Title**, **Credibility**, and **Proof**.

The headline replaces the generic "Professional Summary" label with a compressed, role-first description under 10 words.
Good pattern: start with the targeted job-role noun, followed by a phrase signaling depth or specialty:
- "Senior Backend Engineer | Distributed Systems & High-Throughput Pipelines"
- "Lead Infrastructure Engineer | Kubernetes, Terraform & Cloud FinOps"

The summary underneath is a maximum of 40-50 words.
It must be written LAST, distilling accomplishments verified elsewhere on the page:
- **Title**: Clearly state the role and domain.
- **Credibility**: Anchor years of relevant experience, architectural scope, or team scale.
- **Proof**: State a verified, top-tier quantifiable outcome.
*Example: "Senior Backend Engineer with 6 years scaling payment platforms. Architected Kafka pipelines processing 80k QPS with zero data loss, cutting P99 latency by 40% and reducing AWS spend by $35k/year."*

## 4. Contact information

Must include: full name, personal (never work) phone number, city/state, personal (never work) email, LinkedIn URL.
Nice to include if relevant and strong: GitHub, personal site, competitive programming profile, Stack Overflow.
Only include profiles with substantive signal (e.g. active repos, live projects).
Do not pad the line with empty profiles.

Separate items with "|" on a single line.
Never use a company email or phone number here.

## 5. Skills section (Front-Loaded & Evidence-Backed)

Engineering managers spend roughly 40 seconds on resumes and increasingly distrust stacked skills sections.
Candidates frequently stack tools without possessing actual depth.
Treat this section as an index of proven capabilities rather than an unverified keyword dump.

- **Keep skills organized and front-loaded**: Group skills cleanly by category.
Position the exact technologies and languages required by the target job description at the very front of each category.
- **Evidence requirement**: Never list a primary skill that does not appear in Work Experience or Projects bullets.
If Go or Kafka is listed in Skills, the reader must see how and where you applied it below.
- **Formatting**: Separate categories with bold labels and pipe-separated lists:
```
Languages: Go | Python | Java | SQL
Cloud & Infrastructure: AWS | Docker | Kubernetes | PostgreSQL | Kafka | Redis
```
- **Respect `excluded_skills` from the profile**: Legacy tech (e.g. jQuery, SVN, PHP 5) must be suppressed during tailoring unless explicitly demanded by the job description.

## 6. Work experience: Problem-Consequence Framing & Google XYZ

Each job needs a header line with this information, in this order:
company, location, title, and dates (MM/YYYY format, "Present" if current).
The docx script renders this as `Company, Location | Title  |  MM/YYYY - MM/YYYY` with right-aligned dates.
The `|` before the dates acts as a parsing fallback so the title and date never merge into one token.

### Problem-Consequence Framing
Candidates who get callbacks write resumes like a list of problems they solved or made smaller.
Engineering managers look for a clear consequence attached to each accomplishment.
A consequence demonstrates that the candidate understands how technical decisions affect the broader business and user experience.

### The Two Bullet Sequences

- **Tool Placement Rule**: Position tools at the end of the bullet as supporting detail, never as opening headlines.
- **Project Origin Clause**: When noted in candidate profile notes, include why the work was prioritized without inventing backstory.

#### 1. Primary Sequence: Google XYZ with Business Logic (When Metric Exists)
Use Google's XYZ formula: *Accomplished [X], as measured by [Y], by doing [Z]*.
Structure: **[Active Technical Verb] -> [Task / Problem Solved] -> [Metric / Business Logic] -> [Outcome / Consequence]**.
- *Example*: "Architected asynchronous worker pools in Go to decouple order ingestion, reducing P99 latency from 1.8s to 240ms under 60k peak QPS and eliminating cart checkout timeouts."

#### 2. Fallback Sequence: Non-Metric Impact (When No Metric Exists)
Do not force or invent numbers when none exist.
Fabricating metrics destroys credibility.
Structure: **[Active Technical Verb] -> [Contribution / Architectural Action] -> [Impact / Business Consequence]**.
- *Example*: "Refactored legacy monolithic authentication service into isolated JWT middleware, eliminating cross-team deployment blockers and unblocking parallel feature releases across 4 product squads."

### Quantifying Time and Money Saved with Business Logic
Anchor numbers in grounded operational and financial units:
- **Money Saved**: Infrastructure costs cut (e.g. "reduced AWS EC2 spend by $4,200/month by migrating workloads to spot instances and rightsizing EBS volumes").
- **Time Saved**: Engineering and operational toil eliminated (e.g. "automated database migration verification, saving 12 developer hours per release cycle").
- **Throughput & Latency**: Real engineering units (QPS, concurrent connections, P95/P99 latency in ms).
- **Reliability & Scale**: Error rate drops, recovery time (MTTR), zero message loss during traffic spikes.

### Zero Fabrication Policy (Hard Constraint)
Never invent numbers, tools, scope, or ownership.
Every metric must trace to `profile.json` or explicit candidate confirmation.
If a bullet lacks a verified number, use the Fallback Sequence or flag it under Verification Notes.

When the candidate cannot recall exact numbers, ask with these safe templates:
- **Minimum bound:** "Processed 500+ records daily"
- **Range:** "Saved 10-20 hours weekly"
- **Share of activity:** "Managed ~40% of the team's active accounts"

Treat per-job/project `agent_notes` in the profile as binding scope limits.
Never expand ownership beyond what the notes allow.

### Anti-"AI Slop" Guidelines (2026 Standards)
Recruiters and hiring managers in 2026 reject generic AI-generated resumes with hollow metrics.
Maintain technical credibility:
- **Banned generic filler verbs**: Do NOT use *"Leveraged"*, *"Spearheaded"*, *"Orchestrated"*, *"Championed"*, *"Pioneered"*, or *"Utilized"*.
Avoid corporate buzzwords: *"delve"*, *"tapestry"*, *"multifaceted"*, *"game-changer"*, *"cutting-edge"*.
- **Required engineering action verbs**: Use precise technical verbs: *"Architected"*, *"Profiled"*, *"Refactored"*, *"Migrated"*, *"Benchmarked"*, *"Decomposed"*, *"Hardened"*, *"Provisioned"*, *"Automated"*.
- **Explain the Architectural "Why"**: Always state why a technical choice was made (e.g. "migrated to partitioned tables to prevent locking on 50M+ row datasets").

### Humanization checklist (Run after drafting, before rendering)
- [ ] No banned verbs or robotic phrases in any section.
- [ ] No two adjacent bullets open with the same verb or structure.
- [ ] Sentence lengths vary; no three bullets in a row with identical rhythm.
- [ ] Every bullet passes the "So what?" test (why did this matter to the business or user?).
- [ ] Every number is explainable by the candidate in 30 seconds.
- [ ] Third person and telegraphic: no "I", "my", or "we", and drop needless articles.
- [ ] Understated, never rounded up: 6.7 is "over 6.5", never "nearly 7".
- [ ] Cut filler phrases on sight: *utilize* -> *use*, *responsible for* -> *built/led*, *in order to* -> *to*.
- [ ] Zero typos. Proofread the rendered text once before finalizing.

List jobs in reverse chronological order (most recent first).

## 7. Education

Include: degree name, graduation year (or expected year), school name, location.
Include GPA on a 4.0 scale if above roughly 3.5/4.0, or CGPA on a 10.0 scale when at least 7.0/10.0 (or whenever a campus posting sets a 6.0+ / 60% floor).
Add real achievements: Dean's List, relevant leadership roles, honors societies.

Move this section above Work Experience for students, recent grads, or candidates with under ~3 years of experience.

## 8. Projects (Tech-Stack Filtered)

Filter and select projects that share the exact tech stack described or demanded by the target job.
When tailoring a resume, match the job description's primary tools (languages, frameworks, datastores) against candidate projects.
Do not select generic or mismatched projects when projects sharing the target tech stack exist in `profile.json`.

Include one or two projects with genuine substance, ideally linked to a public repo or live site.
State your specific contribution and a concrete measure of adoption or scale (stars, downloads, active users) rather than a passive description.

Give each project 2-4 achievement bullets following the problem-consequence sequences from Section 6.
One bullet covers what problem was solved and the tool choice; one bullet carries the quantified metric or business impact.
Always author explicit `bullets` in `resume_content.json`.

## 9. Awards, Accolades and Certifications (optional)

Only include entries that are relevant to the job and, ideally,
quantifiable:

```
[Year] | [What made it notable, quantified] | [Name of the award/competition]
```

Skip this section entirely rather than padding it with low-relevance
entries.

## 10. Keyword optimization & semantic intent (2026 AI screening)

Modern ATS platforms (Ashby AI, Eightfold, Greenhouse AI, Workday) now deploy
vector embeddings and LLM screening agents that assess *semantic context and
competency proximity*, rather than just counting string frequencies:

- **Contextual co-occurrence**: Do NOT merely list a cluster of 30 disconnected
  keywords. The AI screener gives the highest weight to terms that co-occur
  with concrete problem-solving in Work Experience bullets.
- **Extract core tech stack + concepts**: Read the target job description to
  identify both explicit tools (e.g. "PostgreSQL", "Kafka", "Go") and high-level
  system concepts (e.g. "distributed consensus", "zero-downtime migrations",
  "multi-tenant data isolation").
- **Surface modern 2026 competencies**: Where present in the candidate's master
  profile, actively highlight competencies prized in the 2026 market:
  - **Cloud Cost & FinOps**: Cloud infrastructure optimization, AWS/GCP spend
    reduction, container rightsizing.
  - **AI & Data Systems**: Vector search (e.g. pgvector, Pinecone), model
    inference latency optimization, agentic workflows, embeddings, data pipelines.
  - **Modern Reliability**: OpenTelemetry, SLO/SLA management, automated canary
    deployments.
- **Spell out abbreviations once**: Maintain ATS safety by spelling out key
  acronyms at least once (e.g. "Amazon Web Services (AWS)", "Google Cloud Platform (GCP)").
- **Never keyword-stuff**: If a human recruiter detects keyword stuffing during
  the 15-second skim, or if the LLM screener detects ungrounded buzzword lists,
  the resume is down-ranked.

## 11. Less is more & page budget control

Prioritizing a candidate's single strongest 2–4 accomplishments per job
over a long list of average ones produces a stronger resume every time:

- **Strict 1-page budget for <8 years of experience**: Early and mid-career
  resumes must fit on one page. Cut the weakest bullet before shrinking fonts.
- **2-page budget for 8+ years / Staff+ / Engineering Leadership**: For
  candidates with 8+ years of deep architecture or management history, a
  2-page resume is acceptable and often preferred to show scope. When targeting
  2 pages, page 2 must fill at least 60% of the page-never leave an awkward
  2-line overflow.
- When given a large master history from `profile.json`, the agent's job is
  curation: selecting the highest-impact 2–4 bullets per role tailored to
  this specific job description.

## 12. Cover letter (optional companion output)

If asked to also draft a cover letter, treat it as a complement to the
resume, not a restatement of it:

- **Opening**: get straight to why this candidate fits this specific role.
- **Middle**: pick one real, specific thread from their background and
  develop it briefly - a cover letter that could be sent to any company
  for any role is a wasted one. Research the company enough to make a
  genuine, specific connection to its mission or work, not a generic
  compliment.
- **Length**: under one page, always.
- Avoid restating bullets already on the resume nearly verbatim - use the
  cover letter to add context (motivation, a story, a connection) the
  resume format can't hold.
- **Address a named human, spelled correctly.** "Dear Hiring Manager" is a
  last resort. Find the actual recruiter or hiring manager - the posting, the
  company site, LinkedIn - and confirm both the name and its spelling ("Ann"
  vs "Anne"). A misspelled name is an instant reject.
- **Reader benefit first.** Open with why this candidate fits *this* role,
  not a paragraph of "I, I, I". The letter is about the employer's problem,
  not the candidate's history.
- **Close with a next step the candidate owns, by date.** "I'll call Wednesday
  morning" beats "I look forward to hearing from you." Never end on "Hoping
  to hear."
- **Send it to more than one person in the org.** The recruiter may not be the
  decision-maker - a short note to the hiring manager, or a referral, also
  helps. Re-send after a couple of weeks, and follow up with a specific
  thank-you, no gush.

## 13. A few things to flag to the candidate, not just do silently

- If the company has an online application form that separately collects
  work history, tell the candidate to fill it out completely and
  accurately - some recruiters review the form data directly and may
  never open the attached resume/PDF.
- If the candidate is applying to more than one role at the same company,
  mention it - applying broadly at one employer can read as unfocused.
   `resume_store.py app check-duplicate` can detect this automatically;
   use it before finalizing a new application (see the main SKILL.md).
- **Ask whether they know anyone at the company.** Most hires come through
  contacts, not cold applications. If the candidate knows someone - or knows
  someone who knows someone - an introducer forwarding the resume beats the
  same file dropped into a portal. Ask before finalizing: a referral changes
  where the resume goes and how it's framed.

## 14. Review tools (run before finalizing)

- **Keyword audit (deterministic, no fake scores).** Run the stdlib audit
  before rendering - it reports missing/underrepresented JD terms and
  stuffing risks, never a 0-100 "ATS score":
```bash
python3 scripts/keyword_audit.py --content resume_content.json --jd job_description.txt
```
  Fix genuine gaps by grounding terms in real experience (section 10);
  never paste keywords the candidate doesn't have.
- **Readability scan.** Paste the draft into an ATS scanner (e.g.
  Resume Worded, AI Resume Judge) and fix parse errors before sending.
  Tailor-check against the job description with a targeted-resume tool
  where available.
- **Plain-text test (ATS view).** Extract the final PDF's text - this is what the ATS parses, not the rendered layout:
```bash
pdftotext resume.pdf - | head -n 60
```
  If bullets go missing, characters show wrong, dates merge into titles, or sections scramble, fix the source - full procedure in `docx_creation.md` Step 3.
- **Keyword mirror check.** Confirm must-have job-description terms appear
  verbatim at least once (full form, not just the abbreviation) and weight
  frequency by their importance in the posting - without stuffing past
  natural reading.
- **Gap summary & verification notes.** Include a concise 2-4 bullet summary
  in the final response highlighting honest DEAL-BREAKER / SIGNIFICANT / MINOR gaps
  the resume cannot fix, and flag any numbers requiring candidate verification.
  Standalone files (gaps.txt, changelog.txt) are optional and should only be
  created if explicitly requested by the candidate.
- **Top-third test.** Cover everything below roughly the top third of page 1
  and read only what remains. That slice must already name the target role,
  show the JD's must-have skills, and carry at least one quantified win.
  Recruiters' first screen averages under ~8 seconds and sweeps the top of the
  page and the left edge (titles, employers, dates) before anything deeper is
  read. If the top third doesn't sell on its own, move the strongest material
  up rather than adding more below.

## 15. What never belongs on a resume

Reading time is scarce, and a single wrong element can sink a document. Omit
all of the following - most are also illegal or biasing for an employer to
consider, and several confuse ATS parsers:

- Photo, and any graphic or logo.
- Age or date of birth, gender, marital status, race, religion, nationality.
- Height, weight, or health and disability details.
- Home address beyond city/state - never a full street address.
- Salary history or salary expectations. Negotiate in conversation, not on
  the page; a JD that explicitly demands a number is the only exception.
- Hobbies, clubs, travel, and personal trivia - unless directly job-relevant.
- "References available on request" - a wasted line. The reference list is
  supplied on its own sheet when asked.
- Reasons for leaving, or criticism of a past employer.
- Self-assessed ratings ("Excellent communication skills") and puffery.
- Video links, QR codes, and decorative multi-column or sidebar layouts.
- Mystery acronyms for employers - write the full company name.

## 16. Employment gaps

Do not hide a gap by stretching dates or dropping a role. Background checks and
the interview will surface it, and a fudged timeline costs more trust than the
gap did.

- Keep the timeline reverse-chronologically continuous and honest about
  months/years.
- Fill the gap with what was actually happening - a career break, study,
  caregiving, or personal projects ("2025–2026 Personal Projects: <one line on
  what was built>"). Give it a label, not an unexplained hole.
- Anchor the label to something concrete - a course, a certification, an
  open-source contribution, a shipped side project - so it reads as a period
  of work rather than an absence.
- One line is enough if it comes up; the cover letter is a better place for
  narrative context than the resume itself.

## 17. Deliberately not adopted from general writing guidance

Two pieces of conventional writing advice conflict with this skill. They are
recorded here so they don't get re-litigated on a future edit:

- **"The resume can stay the same; tailor the letter instead."** This skill's
  premise is per-job-description tailoring of the resume itself. A generic
  resume that survives the ATS parse and then fails the keyword-mirror check
  (section 14) is exactly the failure mode sections 3–6, 10, and 11 exist to
  prevent.
- **"ATS needs plain text: no bold, no italics, no bullets."** That guidance
  predates modern parsers. Current practice and the eye-tracking data both
  favour simple layouts with bold job titles supported by bulleted
  accomplishments: the bold titles give the skim an anchor, and the bullets
  make the accomplishments scannable. `build_resume_docx.py` already draws the
  line correctly - bold titles, real bullets, and no tables, columns, or
  graphics.
