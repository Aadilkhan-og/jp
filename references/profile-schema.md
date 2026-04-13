# Profile Schema Reference

The `assets/profile.json` file contains all your personal data used for:
- Form auto-filling (name, email, phone, address)
- AI scoring (skills, experience match)
- Cover letter generation (achievements, experience)
- LinkedIn outreach (personalized messages)

## Required Fields

```json
{
  "name": "Full Name",
  "first_name": "First",
  "last_name": "Last",
  "email": "your@email.com",
  "phone": "+1-555-0123",
  "location": "City, State",
  "current_title": "Software Engineer",
  "years_experience": 5,
  "skills": ["Python", "JavaScript", "AWS"],
  "preferred_roles": ["Software Engineer", "Backend Developer"],
  "preferred_locations": ["Remote", "New York, NY"]
}
```

## Optional Fields

```json
{
  "current_company": "Acme Corp",
  "linkedin": "https://linkedin.com/in/yourname",
  "github": "https://github.com/yourname",
  "portfolio": "https://yoursite.com",
  "work_authorization": "US Citizen",
  "willing_to_relocate": "Yes",
  "salary_min": 120000,
  "salary_max": 180000,
  "achievements": [
    "Led team of 5 engineers to deliver product 2 months early",
    "Reduced infrastructure costs by 40%"
  ],
  "eeo_defaults": {
    "gender": "",
    "ethnicity": "",
    "veteran_status": "I am not a veteran",
    "disability_status": "I do not have a disability"
  }
}
```

## EEO Defaults

Many US job applications require Equal Employment Opportunity responses. These are optional and self-identified. Set them once in your profile and they'll auto-fill on forms.

## LinkedIn Credentials (Optional)

For LinkedIn outreach only. Stored locally, never transmitted except to LinkedIn login:

```json
{
  "linkedin_email": "your@email.com",
  "linkedin_password": "your_password"
}
```

**Warning**: Store credentials in profile.json which should be in .gitignore. Never commit credentials to version control.
