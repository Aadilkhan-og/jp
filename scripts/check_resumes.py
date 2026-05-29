"""Quick check of tailored resume quality."""
import json
from pathlib import Path

d = Path(__file__).parent.parent / "data" / "tailored_resumes"
jsons = sorted(d.glob("resume_*.json"))

for j in jsons[:6]:
    data = json.loads(j.read_text())
    skills = data.get("skills", {})
    if isinstance(skills, dict):
        all_skills = []
        for v in skills.values():
            if isinstance(v, list):
                all_skills.extend(v)
        skill_str = ", ".join(all_skills[:10])
    else:
        skill_str = str(skills)[:80]
        all_skills = []
    exp_count = len(data.get("experience", []))
    exp_titles = [e.get("title", "?") for e in data.get("experience", [])]
    summary = str(data.get("summary", ""))[:100]
    notes = str(data.get("tailoring_notes", ""))[:150]
    contact = data.get("contact", {})
    
    print(f"=== {j.name} ===")
    print(f"  Contact: name={contact.get('name')}, email={contact.get('email','EMPTY')}, phone={contact.get('phone','EMPTY')}")
    print(f"  Summary: {summary}")
    print(f"  Skills({len(all_skills)}): {skill_str}")
    print(f"  Experience({exp_count}): {exp_titles}")
    print(f"  Notes: {notes}")
    print()

print(f"Total: {len(jsons)} JSONs, {len(list(d.glob('resume_*.pdf')))} PDFs")
