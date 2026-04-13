# Job Apply Agent

AI-powered autonomous job application pipeline. Discovers jobs, scores them against your resume, tailors resumes per job, generates cover letters, and auto-fills application forms — all hands-free.

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt
pip install --no-deps python-jobspy && pip install pydantic tls-client requests markdownify regex

# 2. Install Playwright browsers
python -m playwright install chromium

# 3. Run setup wizard
python scripts/setup.py

# 4. Add your Gemini API key (FREE) to .env
# Get one at: https://aistudio.google.com/apikey

# 5. Run the pipeline
python scripts/pipeline.py run

# 6. Auto-apply (dry run first!)
python scripts/pipeline.py apply --dry-run

# 7. Apply for real
python scripts/pipeline.py apply
```

## Commands

```bash
python scripts/pipeline.py setup                    # First-time configuration
python scripts/pipeline.py run                       # Full pipeline (stages 1-5)
python scripts/pipeline.py run --stages 1,2,3        # Specific stages only
python scripts/pipeline.py run --keyword "Python"    # Override search
python scripts/pipeline.py apply                     # Auto-apply to qualified jobs
python scripts/pipeline.py apply --dry-run           # Fill forms WITHOUT submitting
python scripts/pipeline.py apply --url <URL>         # Apply to specific job
python scripts/pipeline.py outreach                  # LinkedIn outreach (use with caution)
python scripts/pipeline.py status                    # Show statistics
```

## Pipeline Stages

| Stage | Script | Description |
|-------|--------|-------------|
| 1 | `job_discovery.py` | Scrape jobs from Indeed, LinkedIn, Glassdoor, ZipRecruiter, Google Jobs |
| 2 | `job_enricher.py` | Fetch full descriptions via Playwright |
| 3 | `job_scorer.py` | AI scores each job 1-10 against your profile |
| 4 | `resume_tailor.py` | AI rewrites resume per job (never fabricates) |
| 5 | `cover_letter_gen.py` | AI generates targeted cover letter per job |
| 6 | `form_filler.py` | Playwright fills and submits application forms |
| Bonus | `linkedin_outreach.py` | Connect with recruiters on LinkedIn |

## AI Provider

**Gemini API (recommended)**: FREE tier — 15 requests/min, 1M tokens/day. Sufficient for ~100 applications/day.

**OpenAI (fallback)**: Set `OPENAI_API_KEY` in `.env` if Gemini is unavailable.

## Configuration

| File | Purpose |
|------|---------|
| `assets/profile.json` | Your personal data (name, skills, experience) |
| `assets/resume.json` | Structured resume data |
| `assets/searches.yaml` | Job search queries and filters |
| `.env` | API keys |

## Install as Agent Skill

```bash
# Claude Code / VS Code Copilot (global)
git clone <repo-url> ~/.claude/skills/job-apply-agent

# Cursor (per-project)
git clone <repo-url> .cursor/rules/job-apply-agent

# Universal path (Codex CLI, Gemini CLI, Kiro, etc.)
git clone <repo-url> ~/.agents/skills/job-apply-agent
```

Then invoke with `/job-apply-agent` in your AI coding tool.

## License

MIT
