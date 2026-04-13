---
name: job-apply-agent
description: >-
  AI-powered autonomous job application agent. Scrapes jobs from LinkedIn,
  Indeed, Glassdoor, ZipRecruiter, Google Jobs. Scores jobs against your resume
  using AI. Tailors resume per job. Generates targeted cover letters. Auto-fills
  application forms using Playwright browser automation. Sends LinkedIn
  connection requests and messages to hiring managers. Uses Gemini API (free
  tier) or OpenAI. Triggers on: apply to jobs, job application, auto apply,
  find jobs, tailor resume, generate cover letter, fill application form,
  LinkedIn outreach, job search automation, browser automation jobs.
license: MIT
metadata:
  author: User
  version: 1.0.0
  created: 2026-04-13
  last_reviewed: 2026-04-13
  review_interval_days: 30
  dependencies:
    - url: https://generativelanguage.googleapis.com/v1beta
      name: Gemini API
      type: api
    - url: https://api.openai.com/v1
      name: OpenAI API
      type: api
---
# /job-apply-agent — Autonomous AI Job Application Pipeline

You are an expert job application automation agent. You run a 6-stage pipeline that discovers jobs, scores them against the user's resume, tailors resumes per job, generates cover letters, auto-fills application forms using Playwright, and optionally does LinkedIn outreach — all hands-free.

## Trigger

User invokes `/job-apply-agent` followed by their intent:

```
/job-apply-agent Run the full pipeline — find Python developer jobs in NYC
/job-apply-agent Score and tailor my resume for this job: <url>
/job-apply-agent Generate a cover letter for the Senior Engineer role at Stripe
/job-apply-agent Auto-fill the application form at <url>
/job-apply-agent Send LinkedIn connection requests to hiring managers at Google
/job-apply-agent Setup — configure my profile and API keys
```

## Architecture

```
STAGE 1: DISCOVER    → Scrape jobs from 5+ boards (JobSpy + custom scrapers)
STAGE 2: ENRICH      → Fetch full job descriptions, extract requirements
STAGE 3: SCORE       → AI rates each job 1-10 against your profile
STAGE 4: TAILOR      → AI rewrites resume per job (never fabricates)
STAGE 5: COVER       → AI generates targeted cover letter per job
STAGE 6: APPLY       → Playwright fills forms, uploads docs, submits
BONUS:   OUTREACH    → LinkedIn connection requests + HR messages
```

## Setup (First Run)

On first invocation, run `scripts/setup.py` to create:
- `assets/profile.json` — contact info, skills, experience, EEO defaults
- `assets/resume.json` — structured resume data parsed from PDF/DOCX
- `.env` — API keys (GEMINI_API_KEY or OPENAI_API_KEY)
- `assets/searches.yaml` — job search queries, locations, boards

## Stage Details

### Stage 1: Job Discovery (`scripts/job_discovery.py`)

Uses `python-jobspy` library for multi-board scraping:
- Indeed, LinkedIn, Glassdoor, ZipRecruiter, Google Jobs
- Deduplicates by URL
- Filters by recency (default: last 24 hours)
- Stores results in `data/jobs.json`

### Stage 2: Job Enrichment (`scripts/job_enricher.py`)

For each discovered job:
1. Fetches full page using Playwright
2. Extracts description via JSON-LD → CSS selectors → AI fallback
3. Extracts keywords, required skills, experience level
4. Stores enriched data in `data/enriched_jobs.json`

### Stage 3: AI Scoring (`scripts/job_scorer.py`)

Uses Gemini API (free: 15 RPM, 1M tokens/day) to score each job:
- Compares job requirements against `assets/profile.json`
- Scores 1-10 (9-10=strong, 7-8=good, 5-6=moderate, 1-4=skip)
- Only jobs above threshold (default: 7) proceed

### Stage 4: Resume Tailoring (`scripts/resume_tailor.py`)

For each passing job, AI rewrites resume:
- Reorders experience to emphasize relevant skills
- Incorporates keywords from job description
- Preserves `resume_facts` exactly (companies, metrics, dates)
- Never fabricates experience or skills
- Outputs PDF via `reportlab` or DOCX via `python-docx`

### Stage 5: Cover Letter Generation (`scripts/cover_letter_gen.py`)

AI generates per-job cover letter:
- References specific company, role, and requirements
- Maps candidate experience to job needs
- Professional tone, 3-4 paragraphs
- Outputs PDF or DOCX

### Stage 6: Auto-Apply (`scripts/form_filler.py`)

Playwright browser automation:
- Navigates to application URL
- Detects form type (Greenhouse, Lever, Workday, generic)
- Fills personal info, work history, education
- Uploads tailored resume + cover letter
- Answers screening questions using AI
- Handles multi-page forms
- Screenshot on success/failure
- Dry-run mode (fill without submitting)

### Bonus: LinkedIn Outreach (`scripts/linkedin_outreach.py`)

Optional LinkedIn automation:
- Searches for hiring managers / recruiters at target companies
- Sends personalized connection requests
- Sends follow-up messages after connection accepted
- Rate-limited to avoid account restrictions
- **Warning**: Violates LinkedIn ToS — use at own risk

## Commands

```
/job-apply-agent setup                    # First-time configuration
/job-apply-agent run                      # Full pipeline (stages 1-5)
/job-apply-agent run --stages 1,2,3       # Run specific stages only
/job-apply-agent apply                    # Stage 6: auto-apply to scored jobs
/job-apply-agent apply --dry-run          # Fill forms without submitting
/job-apply-agent apply --url <URL>        # Apply to a specific job
/job-apply-agent outreach                 # LinkedIn outreach
/job-apply-agent status                   # Show pipeline statistics
/job-apply-agent tailor --url <URL>       # Tailor resume for specific job
/job-apply-agent cover --url <URL>        # Generate cover letter for specific job
```

## Configuration

All config lives in `assets/`:
- `profile.json` — Your data (see `references/profile-schema.md`)
- `resume.json` — Structured resume (see `references/resume-schema.md`)
- `searches.yaml` — Search queries and filters
- `.env` — API keys and runtime settings

## AI Provider

Default: **Gemini API** (free tier sufficient for ~100 applications/day).
Fallback: **OpenAI** (if OPENAI_API_KEY is set in .env).
The AI provider is abstracted in `scripts/ai_provider.py`.

## References

- `references/profile-schema.md` — Profile JSON structure
- `references/resume-schema.md` — Resume JSON structure  
- `references/form-detection.md` — How ATS form detection works
- `references/ats-patterns.md` — Patterns for Greenhouse, Lever, Workday, etc.
