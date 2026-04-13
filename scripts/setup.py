"""
Setup Wizard — First-time configuration
Creates profile.json, resume.json, searches.yaml, and .env
"""

import json
import os
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

ASSETS_DIR = Path(__file__).parent.parent / "assets"
ROOT_DIR = Path(__file__).parent.parent


def setup():
    """Interactive setup wizard."""
    print("\n" + "=" * 60)
    print("  Job Apply Agent — First-Time Setup")
    print("=" * 60 + "\n")

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    # --- Profile ---
    profile_path = ASSETS_DIR / "profile.json"
    if profile_path.exists():
        overwrite = input("profile.json already exists. Overwrite? (y/N): ").strip().lower()
        if overwrite != "y":
            print("Keeping existing profile.json")
        else:
            create_profile(profile_path)
    else:
        create_profile(profile_path)

    # --- Resume ---
    resume_path = ASSETS_DIR / "resume.json"
    if resume_path.exists():
        overwrite = input("resume.json already exists. Overwrite? (y/N): ").strip().lower()
        if overwrite != "y":
            print("Keeping existing resume.json")
        else:
            create_resume(resume_path)
    else:
        create_resume(resume_path)

    # --- Searches ---
    searches_path = ASSETS_DIR / "searches.yaml"
    if not searches_path.exists():
        create_searches(searches_path)

    # --- .env ---
    env_path = ROOT_DIR / ".env"
    if env_path.exists():
        overwrite = input(".env already exists. Overwrite? (y/N): ").strip().lower()
        if overwrite != "y":
            print("Keeping existing .env")
        else:
            create_env(env_path)
    else:
        create_env(env_path)

    print("\n" + "=" * 60)
    print("  Setup Complete!")
    print("=" * 60)
    print("\nNext steps:")
    print("  1. Edit assets/profile.json with your full details")
    print("  2. Edit assets/resume.json with your experience")
    print("  3. Edit assets/searches.yaml with your job search queries")
    print("  4. Add your API key to .env")
    print("  5. Run: python scripts/pipeline.py")
    print()


def create_profile(path: Path):
    """Create profile.json with prompts."""
    print("\n--- Profile Setup ---")
    name = input("Full name: ").strip() or "John Doe"
    parts = name.split(maxsplit=1)
    first_name = parts[0]
    last_name = parts[1] if len(parts) > 1 else ""

    email = input("Email: ").strip() or "john@example.com"
    phone = input("Phone: ").strip() or ""
    location = input("Location (city, state): ").strip() or "Remote"
    current_title = input("Current job title: ").strip() or "Software Engineer"
    years = input("Years of experience: ").strip() or "5"
    skills_raw = input("Key skills (comma-separated): ").strip() or "Python, JavaScript"
    skills = [s.strip() for s in skills_raw.split(",") if s.strip()]

    preferred_roles = input("Preferred job titles (comma-separated): ").strip() or current_title
    preferred_roles = [r.strip() for r in preferred_roles.split(",") if r.strip()]

    preferred_locations = input("Preferred locations (comma-separated, or 'Remote'): ").strip() or "Remote"
    preferred_locations = [l.strip() for l in preferred_locations.split(",") if l.strip()]

    linkedin = input("LinkedIn URL (optional): ").strip() or ""
    github = input("GitHub URL (optional): ").strip() or ""

    profile = {
        "name": name,
        "first_name": first_name,
        "last_name": last_name,
        "email": email,
        "phone": phone,
        "location": location,
        "current_title": current_title,
        "current_company": "",
        "years_experience": int(years) if years.isdigit() else 5,
        "skills": skills,
        "preferred_roles": preferred_roles,
        "preferred_locations": preferred_locations,
        "linkedin": linkedin,
        "github": github,
        "portfolio": "",
        "work_authorization": "Authorized to work",
        "willing_to_relocate": "Yes",
        "achievements": [],
        "eeo_defaults": {
            "gender": "",
            "ethnicity": "",
            "veteran_status": "I am not a veteran",
            "disability_status": "I do not have a disability",
        },
    }

    with open(path, "w", encoding="utf-8") as f:
        json.dump(profile, f, indent=2)
    print(f"Created {path}")


def create_resume(path: Path):
    """Create a resume.json template."""
    print("\n--- Resume Setup ---")
    print("Creating resume template. Edit the JSON file with your full details.")

    resume = {
        "contact": {
            "name": "John Doe",
            "email": "john@example.com",
            "phone": "",
            "location": "City, State",
            "linkedin": "",
            "github": "",
        },
        "summary": "Experienced software engineer with X years building scalable applications.",
        "skills": {
            "languages": ["Python", "JavaScript", "TypeScript"],
            "frameworks": ["FastAPI", "React", "Angular"],
            "tools": ["Git", "Docker", "AWS"],
            "databases": ["PostgreSQL", "MongoDB"],
        },
        "experience": [
            {
                "title": "Senior Software Engineer",
                "company": "Company Name",
                "dates": "2022 - Present",
                "bullets": [
                    "Led development of microservices architecture serving 1M+ users",
                    "Reduced API response time by 40% through query optimization",
                    "Mentored 3 junior developers in best practices",
                ],
            },
            {
                "title": "Software Engineer",
                "company": "Previous Company",
                "dates": "2019 - 2022",
                "bullets": [
                    "Built full-stack web applications using React and Python",
                    "Implemented CI/CD pipelines reducing deployment time by 60%",
                ],
            },
        ],
        "education": [
            {
                "degree": "B.S. Computer Science",
                "school": "University Name",
                "year": "2019",
            }
        ],
        "certifications": [],
        "resume_facts": {
            "_note": "These facts are PRESERVED exactly during AI tailoring — never modified",
            "companies": ["Company Name", "Previous Company"],
            "metrics": ["1M+ users", "40% reduction", "60% faster deployments"],
        },
    }

    with open(path, "w", encoding="utf-8") as f:
        json.dump(resume, f, indent=2)
    print(f"Created {path} — edit with your real experience")


def create_searches(path: Path):
    """Create searches.yaml template."""
    content = """# Job search configuration
# Add multiple searches — each runs independently

searches:
  - keyword: "Software Engineer"
    location: "Remote"
    results: 25

  - keyword: "Python Developer"
    location: "Remote"
    results: 25

# Uncomment and customize:
#  - keyword: "Full Stack Developer"
#    location: "New York, NY"
#    results: 20

# Global settings
settings:
  hours_old: 72          # Only jobs posted in last N hours
  min_score: 7           # Minimum AI score to proceed (1-10)
  max_applications: 50   # Max applications per pipeline run
  dry_run: false         # Set true to fill forms without submitting
  headless: true         # Set false to see the browser
"""
    path.write_text(content, encoding="utf-8")
    print(f"Created {path}")


def create_env(path: Path):
    """Create .env file."""
    print("\n--- API Key Setup ---")
    print("Gemini API is FREE (15 RPM, 1M tokens/day).")
    print("Get a key at: https://aistudio.google.com/apikey")
    print()

    gemini_key = input("Gemini API key (or press Enter to skip): ").strip()
    openai_key = ""
    if not gemini_key:
        openai_key = input("OpenAI API key (or press Enter to skip): ").strip()

    content = f"""# Job Apply Agent — Environment Configuration
# Get a FREE Gemini API key at: https://aistudio.google.com/apikey

GEMINI_API_KEY={gemini_key}
GEMINI_MODEL=gemini-2.0-flash

# Optional: OpenAI as fallback
OPENAI_API_KEY={openai_key}
OPENAI_MODEL=gpt-4o-mini

# LinkedIn credentials (for outreach — optional, use at own risk)
# LINKEDIN_EMAIL=
# LINKEDIN_PASSWORD=
"""
    path.write_text(content, encoding="utf-8")
    print(f"Created {path}")

    gitignore_path = ROOT_DIR / ".gitignore"
    gitignore_content = gitignore_path.read_text(encoding="utf-8") if gitignore_path.exists() else ""
    if ".env" not in gitignore_content:
        with open(gitignore_path, "a", encoding="utf-8") as f:
            f.write("\n.env\ndata/\n__pycache__/\n*.pyc\n")
        print("Updated .gitignore to exclude .env and data/")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    setup()
