# ATS Form Detection Patterns

The form filler detects Application Tracking Systems (ATS) by URL patterns, page content, and DOM structure. Each ATS has specific selectors and form flows.

## Supported ATS Types

### Greenhouse
- **URL pattern**: `boards.greenhouse.io`, `*.greenhouse.io`
- **Form selectors**:
  - `#first_name`, `#last_name`, `#email`, `#phone`
  - Resume: `input[type="file"][name*="resume"]`
  - Cover letter: `input[type="file"][name*="cover"]`
- **Multi-page**: Usually single page
- **Custom questions**: `div.field` elements after standard fields

### Lever
- **URL pattern**: `jobs.lever.co`
- **Form selectors**:
  - `input[name="name"]` (full name, not split)
  - `input[name="email"]`, `input[name="phone"]`
  - `input[name="org"]` (current company)
  - `input[name="urls[LinkedIn]"]`, `input[name="urls[GitHub]"]`
- **Resume**: `input[type="file"][name="resume"]`
- **Custom questions**: `div.application-question` elements

### Workday
- **URL pattern**: `*.myworkdayjobs.com`
- **Complexity**: Multi-page, requires account creation sometimes
- **Form selectors**: Dynamic, data-automation-id attributes
- **Strategy**: Fill page by page, detect "Next" buttons

### iCIMS
- **URL pattern**: `*.icims.com`
- **Form selectors**: `iframe` based, requires frame switching
- **Strategy**: Switch to iframe, then use standard selectors

### Ashby
- **URL pattern**: `jobs.ashbyhq.com`
- **Form selectors**: React-based, `data-testid` attributes
- **Strategy**: Similar to Greenhouse

### SmartRecruiters
- **URL pattern**: `*.smartrecruiters.com`
- **Form selectors**: Standard HTML form elements
- **Strategy**: Similar to generic

### Generic (Fallback)
When ATS type is unknown, uses universal patterns:
- Name fields: `input[name*="name"]`, `input[placeholder*="name"]`
- Email: `input[type="email"]`, `input[name*="email"]`
- Phone: `input[type="tel"]`, `input[name*="phone"]`
- File upload: `input[type="file"]` (first = resume)

## Adding New ATS Support

1. Add URL detection to `detect_ats()` in `form_filler.py`
2. Create a `fill_<ats_name>()` async function
3. Map specific CSS selectors for that ATS
4. Add to the routing logic in `apply_to_job()`
