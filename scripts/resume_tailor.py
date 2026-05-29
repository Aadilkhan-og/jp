"""
Resume Tailor — Stage 4
AI rewrites resume per job: reorders experience, emphasizes relevant skills,
incorporates keywords. NEVER fabricates experience or skills.
"""

import json
import asyncio
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent.parent / "data"
ASSETS_DIR = Path(__file__).parent.parent / "assets"
OUTPUT_DIR = DATA_DIR / "tailored_resumes"


def load_resume() -> dict:
    """Load structured resume from assets/resume.json."""
    resume_path = ASSETS_DIR / "resume.json"
    if not resume_path.exists():
        raise FileNotFoundError(
            "assets/resume.json not found. Run 'python scripts/setup.py' first."
        )
    return json.loads(resume_path.read_text(encoding="utf-8"))


async def tailor_resume(ai_provider, job: dict, resume: dict) -> dict:
    """Tailor resume for a specific job. Returns modified resume dict."""
    description = job.get("full_description", job.get("description_snippet", ""))

    prompt = f"""You are an expert resume writer. Tailor this resume for the specific job below.

RULES:
1. NEVER fabricate experience, skills, projects, or metrics
2. NEVER add companies, roles, or achievements that don't exist in the original resume
3. ALWAYS preserve the "contact" section EXACTLY as-is (name, email, phone, location, linkedin, github) — DO NOT change or remove any contact field
4. You MAY reorder sections to emphasize relevant experience first
5. You MAY rephrase bullet points to use keywords from the job description
6. You MAY expand on existing experience that's relevant to the job
7. Preserve all dates, company names, and degree names exactly
8. Preserve the "projects" section — you may rephrase descriptions to match job keywords
9. Preserve ALL experience entries (all 3 companies) — do not remove any
10. Rewrite the summary to specifically target this role — make it unique to this job posting
11. The resume should be 1-2 pages when rendered

JOB:
- Title: {job.get('title', 'N/A')}
- Company: {job.get('company', 'N/A')}
- Description: {description[:3000]}
- Matching skills: {', '.join(job.get('matching_skills', []))}
- Missing skills: {', '.join(job.get('missing_skills', []))}

ORIGINAL RESUME:
{json.dumps(resume, indent=2)}

Return the tailored resume as JSON with the SAME structure as the original (including contact, summary, skills, experience, projects, education, certifications sections).
Add a field "tailoring_notes" explaining what you changed and why."""

    try:
        tailored = await ai_provider.generate_json(prompt)
        # Enforce contact info is never lost by AI
        original_contact = resume.get("contact", {})
        tailored_contact = tailored.get("contact", {})
        for key in ("name", "email", "phone", "location", "linkedin", "github"):
            if original_contact.get(key) and not tailored_contact.get(key):
                tailored_contact[key] = original_contact[key]
        tailored["contact"] = tailored_contact
        # Enforce projects section is preserved
        if resume.get("projects") and not tailored.get("projects"):
            tailored["projects"] = resume["projects"]
        tailored["_tailored_for"] = {
            "job_id": job.get("id", ""),
            "title": job.get("title", ""),
            "company": job.get("company", ""),
        }
        return tailored
    except Exception as e:
        logger.error(f"Resume tailoring failed for {job.get('title', 'Unknown')}: {e}")
        resume["tailoring_notes"] = f"Tailoring failed: {e}. Using original resume."
        resume["_tailored_for"] = {
            "job_id": job.get("id", ""),
            "title": job.get("title", ""),
            "company": job.get("company", ""),
        }
        return resume


def resume_to_text(resume: dict) -> str:
    """Convert structured resume to clean text format for PDF/DOCX generation."""
    lines = []

    contact = resume.get("contact", {})
    lines.append(contact.get("name", ""))
    parts = [contact.get("email", ""), contact.get("phone", ""), contact.get("location", "")]
    lines.append(" | ".join(p for p in parts if p))
    if contact.get("linkedin"):
        lines.append(contact["linkedin"])
    lines.append("")

    if resume.get("summary"):
        lines.append("PROFESSIONAL SUMMARY")
        lines.append(resume["summary"])
        lines.append("")

    if resume.get("skills"):
        lines.append("SKILLS")
        if isinstance(resume["skills"], list):
            lines.append(", ".join(resume["skills"]))
        elif isinstance(resume["skills"], dict):
            for category, skills in resume["skills"].items():
                if isinstance(skills, list):
                    lines.append(f"{category}: {', '.join(skills)}")
                else:
                    lines.append(f"{category}: {skills}")
        lines.append("")

    if resume.get("experience"):
        lines.append("EXPERIENCE")
        for exp in resume["experience"]:
            title_line = f"{exp.get('title', '')} — {exp.get('company', '')}"
            if exp.get("dates"):
                title_line += f" ({exp['dates']})"
            lines.append(title_line)
            for bullet in exp.get("bullets", []):
                lines.append(f"  • {bullet}")
            lines.append("")

    if resume.get("education"):
        lines.append("EDUCATION")
        for edu in resume["education"]:
            edu_line = f"{edu.get('degree', '')} — {edu.get('school', '')}"
            if edu.get("year"):
                edu_line += f" ({edu['year']})"
            lines.append(edu_line)
        lines.append("")

    if resume.get("projects"):
        lines.append("PROJECTS")
        for proj in resume["projects"]:
            pname = proj.get("name", "")
            techs = proj.get("technologies", [])
            desc = proj.get("description", "")
            lines.append(f"{pname}")
            if techs:
                lines.append(f"  Technologies: {', '.join(techs)}")
            if desc:
                lines.append(f"  • {desc}")
            lines.append("")

    if resume.get("certifications"):
        lines.append("CERTIFICATIONS")
        for cert in resume["certifications"]:
            lines.append(f"  • {cert}")

    return "\n".join(lines)


def resume_to_latex(resume: dict) -> str:
    """Convert structured resume to LaTeX source for professional PDF output."""
    contact = resume.get("contact", {})
    name = contact.get("name", "Candidate")
    email = contact.get("email", "")
    phone = contact.get("phone", "")
    location = contact.get("location", "")
    linkedin = contact.get("linkedin", "")
    github = contact.get("github", "")

    def _esc(text: str) -> str:
        """Escape LaTeX special characters."""
        replacements = [
            ("\\", "\\textbackslash{}"),
            ("&", "\\&"), ("%", "\\%"), ("$", "\\$"),
            ("#", "\\#"), ("_", "\\_"), ("{", "\\{"), ("}", "\\}"),
            ("~", "\\textasciitilde{}"), ("^", "\\textasciicircum{}"),
        ]
        for old, new in replacements:
            text = text.replace(old, new)
        return text

    lines = [
        r"\documentclass[11pt,a4paper]{article}",
        r"\usepackage[margin=0.7in]{geometry}",
        r"\usepackage{enumitem,titlesec,hyperref,xcolor}",
        r"\usepackage[T1]{fontenc}",
        r"\usepackage{lmodern}",
        r"\pagestyle{empty}",
        r"\titleformat{\section}{\large\bfseries\color{black}}{}{0em}{}[\titlerule]",
        r"\titlespacing*{\section}{0pt}{8pt}{4pt}",
        r"\setlist[itemize]{nosep,left=0pt,labelsep=5pt}",
        r"\hypersetup{colorlinks=true,linkcolor=blue,urlcolor=blue}",
        r"\begin{document}",
        "",
        r"\begin{center}",
        rf"\textbf{{\LARGE {_esc(name)}}}\\[4pt]",
    ]

    contact_parts = []
    if email:
        contact_parts.append(rf"\href{{mailto:{email}}}{{{_esc(email)}}}")
    if phone:
        contact_parts.append(_esc(phone))
    if location:
        contact_parts.append(_esc(location))
    if contact_parts:
        lines.append(" $\\cdot$ ".join(contact_parts) + r"\\[2pt]")

    link_parts = []
    if linkedin:
        link_parts.append(rf"\href{{{linkedin}}}{{LinkedIn}}")
    if github:
        link_parts.append(rf"\href{{{github}}}{{GitHub}}")
    if link_parts:
        lines.append(" $\\cdot$ ".join(link_parts))
    lines.append(r"\end{center}")
    lines.append(r"\vspace{-8pt}")

    # Summary
    if resume.get("summary"):
        lines.append(r"\section*{Professional Summary}")
        lines.append(_esc(resume["summary"]))

    # Skills
    if resume.get("skills"):
        lines.append(r"\section*{Skills}")
        if isinstance(resume["skills"], dict):
            for category, skills in resume["skills"].items():
                if isinstance(skills, list):
                    lines.append(rf"\textbf{{{_esc(category.title())}}}: {_esc(', '.join(skills))}\\")
                else:
                    lines.append(rf"\textbf{{{_esc(category.title())}}}: {_esc(str(skills))}\\")
        elif isinstance(resume["skills"], list):
            lines.append(_esc(", ".join(resume["skills"])))

    # Experience
    if resume.get("experience"):
        lines.append(r"\section*{Experience}")
        for exp in resume["experience"]:
            title = _esc(exp.get("title", ""))
            company = _esc(exp.get("company", ""))
            dates = _esc(exp.get("dates", ""))
            lines.append(rf"\textbf{{{title}}} \hfill {dates}\\")
            lines.append(rf"\textit{{{company}}}\\[-4pt]")
            if exp.get("bullets"):
                lines.append(r"\begin{itemize}")
                for bullet in exp["bullets"]:
                    lines.append(rf"  \item {_esc(bullet)}")
                lines.append(r"\end{itemize}")
            lines.append(r"\vspace{2pt}")

    # Projects
    if resume.get("projects"):
        lines.append(r"\section*{Projects}")
        for proj in resume["projects"]:
            pname = _esc(proj.get("name", ""))
            techs = proj.get("technologies", [])
            desc = _esc(proj.get("description", ""))
            tech_str = _esc(", ".join(techs)) if techs else ""
            lines.append(rf"\textbf{{{pname}}}\\")
            if tech_str:
                lines.append(rf"\textit{{Technologies: {tech_str}}}\\[-4pt]")
            if desc:
                lines.append(r"\begin{itemize}")
                lines.append(rf"  \item {desc}")
                lines.append(r"\end{itemize}")
            lines.append(r"\vspace{2pt}")

    # Education
    if resume.get("education"):
        lines.append(r"\section*{Education}")
        for edu in resume["education"]:
            degree = _esc(edu.get("degree", ""))
            school = _esc(edu.get("school", ""))
            year = _esc(edu.get("year", ""))
            lines.append(rf"\textbf{{{degree}}} \hfill {year}\\")
            lines.append(rf"\textit{{{school}}}\\")
            lines.append(r"\vspace{2pt}")

    # Certifications
    if resume.get("certifications"):
        lines.append(r"\section*{Certifications}")
        lines.append(r"\begin{itemize}")
        for cert in resume["certifications"]:
            lines.append(rf"  \item {_esc(cert)}")
        lines.append(r"\end{itemize}")

    lines.append(r"\end{document}")
    return "\n".join(lines)


def compile_latex_to_pdf(tex_path: str, output_dir: str | None = None) -> str | None:
    """
    Compile a .tex file to PDF using pdflatex.
    Returns the PDF path on success, None on failure.
    """
    import subprocess

    tex_path = Path(tex_path)
    if output_dir is None:
        output_dir = str(tex_path.parent)

    try:
        # Run pdflatex twice (for references/layout)
        for _ in range(2):
            proc = subprocess.run(
                [
                    "pdflatex",
                    "-interaction=nonstopmode",
                    "-output-directory", output_dir,
                    str(tex_path),
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )

        pdf_path = Path(output_dir) / tex_path.with_suffix(".pdf").name

        if pdf_path.exists() and pdf_path.stat().st_size > 0:
            logger.info(f"PDF compiled: {pdf_path} ({pdf_path.stat().st_size} bytes)")
            # Clean up aux files
            for ext in (".aux", ".log", ".out"):
                aux = Path(output_dir) / tex_path.with_suffix(ext).name
                if aux.exists():
                    aux.unlink()
            return str(pdf_path)
        else:
            logger.error(f"PDF compilation failed. pdflatex stderr: {proc.stderr[:500]}")
            return None

    except FileNotFoundError:
        logger.error("pdflatex not found. Install MiKTeX or TeX Live.")
        return None
    except subprocess.TimeoutExpired:
        logger.error("pdflatex timed out after 30s")
        return None
    except Exception as e:
        logger.error(f"LaTeX compilation error: {e}")
        return None


def validate_pdf(pdf_path: str) -> bool:
    """Validate that a PDF file is well-formed and not empty."""
    p = Path(pdf_path)
    if not p.exists():
        logger.error(f"PDF not found: {pdf_path}")
        return False
    size = p.stat().st_size
    if size < 500:
        logger.error(f"PDF too small ({size} bytes), likely broken: {pdf_path}")
        return False
    with open(p, "rb") as f:
        header = f.read(5)
    if header != b"%PDF-":
        logger.error(f"Invalid PDF header: {pdf_path}")
        return False
    logger.info(f"PDF validated: {pdf_path} ({size} bytes)")
    return True


async def tailor_all(
    jobs: list[dict] | None = None,
    output_format: str = "json",
) -> list[dict]:
    """
    Tailor resumes for all qualified jobs.

    Args:
        jobs: List of qualified job dicts. If None, loads from data/qualified_jobs.json.
        output_format: "json", "txt", or "both".
    """
    from ai_provider import get_provider

    if jobs is None:
        jobs_path = DATA_DIR / "qualified_jobs.json"
        if not jobs_path.exists():
            logger.error("No qualified_jobs.json found. Run job_scorer.py first.")
            return []
        jobs = json.loads(jobs_path.read_text(encoding="utf-8"))

    resume = load_resume()
    ai = get_provider()
    tailored_resumes = []

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for i, job in enumerate(jobs):
        logger.info(
            f"Tailoring [{i+1}/{len(jobs)}]: {job.get('title', 'Unknown')} at {job.get('company', 'Unknown')}"
        )

        tailored = await tailor_resume(ai, job, resume)
        tailored_resumes.append(tailored)

        job_id = job.get("id", f"job_{i+1:04d}")
        company = job.get("company", "unknown").replace(" ", "_").replace("/", "_")[:30]

        if output_format in ("json", "both"):
            json_path = OUTPUT_DIR / f"resume_{job_id}_{company}.json"
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(tailored, f, indent=2)

        if output_format in ("txt", "both"):
            txt_path = OUTPUT_DIR / f"resume_{job_id}_{company}.txt"
            txt_path.write_text(resume_to_text(tailored), encoding="utf-8")

        # Generate LaTeX + PDF
        tex_path = OUTPUT_DIR / f"resume_{job_id}_{company}.tex"
        tex_path.write_text(resume_to_latex(tailored), encoding="utf-8")
        pdf_path = compile_latex_to_pdf(str(tex_path))
        if pdf_path and validate_pdf(pdf_path):
            logger.info(f"PDF ready: {pdf_path}")
        else:
            # Fallback: copy base resume PDF if available
            base_pdf = ASSETS_DIR / "resume.pdf"
            fallback_pdf = OUTPUT_DIR / f"resume_{job_id}_{company}.pdf"
            if base_pdf.exists():
                import shutil
                shutil.copy2(base_pdf, fallback_pdf)
                logger.warning(f"LaTeX failed, using base resume PDF for {job_id}")
            else:
                logger.warning(f"No PDF for {job_id}, agent will use TXT")

    logger.info(f"Tailored {len(tailored_resumes)} resumes. Saved to {OUTPUT_DIR}")
    return tailored_resumes


def run():
    """CLI entry point."""
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    parser = argparse.ArgumentParser(description="Resume Tailor — Stage 4")
    parser.add_argument("--format", choices=["json", "txt", "both"], default="both", help="Output format")
    args = parser.parse_args()

    asyncio.run(tailor_all(output_format=args.format))


if __name__ == "__main__":
    run()
