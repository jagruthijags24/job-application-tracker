"""Rule-based + optional OpenAI parsing for job application emails."""
import re
import os

SKIP_PATTERNS = [
    r"verify your (candidate|account|email)",
    r"confirm your email",
    r"30\+?\s*new jobs",
    r"new jobs? (for you|this week)",
    r"(connection|invitation) (request|invite)",
    r"invited you to connect",
    r"someone (viewed|looked at) your profile",
    r"recommended jobs",
    r"jobs you might (like|be interested)",
    r"unsubscribe",
    r"privacy policy|manage preferences",
]

APPLICATION_PATTERNS = [
    r"application (received|submitted|confirmed)",
    r"we (have )?received your application",
    r"thank you for (applying|your interest)",
    r"your application (has been|was) (received|submitted)",
    r"application (status|update)",
    r"reject",
    r"move (forward|ahead)",
    r"next steps",
    r"interview (schedule|invitation)",
]

ATS_DOMAINS = [
    "workday.com", "greenhouse.io", "smartrecruiters.com", "lever.co", "icims.com",
    "taleo.net", "myworkdayjobs.com", "jobvite.com", "ultipro.com", "successfactors.com",
]
ATS_NAMES_NEVER_SHOW = [
    "workday", "greenhouse", "smart recruiters", "lever", "icims", "taleo",
    "jobvite", "ultipro", "successfactors", "brassring",
]


def _matches(text, patterns):
    if not text:
        return False
    lower = text.lower()
    return any(re.search(p, lower, re.I) for p in patterns)


def is_job_notification_or_alert(subject, body):
    if _matches(subject + " " + body, SKIP_PATTERNS):
        return True
    if re.search(r"\d+\+?\s*new jobs?", subject + " " + body, re.I):
        return True
    return False


def is_verification_or_setup_email(subject, body):
    return bool(re.search(r"verify (your )?(candidate|account|email)", subject + " " + body, re.I))


def is_html_garbage_email(subject, body):
    snippet = (subject + " " + (body or ""))[:2000]
    if re.search(r"<html|<!DOCTYPE|</div>|</span>", snippet, re.I) and len(snippet.strip()) < 500:
        return True
    if body and re.match(r"^\s*hello\s+\[?name\]?\s*$", body.strip(), re.I):
        return True
    return False


def extract_client_company_from_content(subject, body, from_addr):
    text = (subject + " " + (body or ""))[:4000]
    from_str = from_addr or ""
    from_lower = from_str.lower()
    from_is_ats = any(ats in from_lower for ats in ATS_DOMAINS)

    # When sender is ATS, the display name is often the company: "Visa <notification@smartrecruiters.com>"
    if from_is_ats and " <" in from_str:
        display_name = from_str.split(" <")[0].strip().strip('"')
        name_clean = re.sub(r"\s+", " ", display_name).strip()
        if len(name_clean) >= 2 and not any(ats in name_clean.lower() for ats in ATS_NAMES_NEVER_SHOW):
            return name_clean

    patterns = [
        r"(?:career|opportunity|position|role)\s+(?:at|with)\s+([A-Z][A-Za-z0-9\s&.,\-]+?)(?:\s*[!.]|\s+has|\s+we|$)",
        r"(?:at|@|–|-)\s*([A-Z][A-Za-z0-9\s&.,\-]+?)(?:\s*[!.]|\s*has|\s*we|\s*your|\s*application|$|\s*\-)",
        r"(?:opportunity|position|role)\s+(?:at|with)\s+([A-Z][A-Za-z0-9\s&.,\-]+?)(?:\s+has|\s+we|$)",
        r"(?:application|rejection)\s+(?:from|at)\s+([A-Z][A-Za-z0-9\s&.,\-]+?)(?:\s+has|\s+we|$)",
        r"([A-Z][A-Za-z0-9\s&.,\-]{2,40}?)\s+(?:has received|received your|reviewing your|'s Early Careers| is committed)",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.I)
        if m:
            name = m.group(1).strip()
            name_clean = re.sub(r"\s+", " ", name).strip()
            if len(name_clean) >= 2 and not any(ats in name_clean.lower() for ats in ATS_NAMES_NEVER_SHOW):
                return name_clean
    if not from_is_ats:
        m = re.match(r"^([^<]+)@", from_str)
        if m:
            return m.group(1).strip() or "Unknown"
    return "Unknown"


def extract_job_url(body):
    if not body:
        return ""
    urls = re.findall(r"https?://[^\s<>\"']+", body)
    for u in urls:
        if any(x in u.lower() for x in ["/job", "/jobs", "/apply", "careers", "workday", "greenhouse", "lever"]):
            return u
    return urls[0] if urls else ""


def is_application_email(subject, body):
    if is_verification_or_setup_email(subject, body):
        return False
    if is_job_notification_or_alert(subject, body):
        return False
    if is_html_garbage_email(subject, body):
        return False
    return _matches(subject + " " + (body or ""), APPLICATION_PATTERNS)


# Subject lines that are generic confirmations - don't store as job title
GENERIC_SUBJECT_PATTERNS = [
    r"we (have )?received your application",
    r"thank you (so much )?for applying",
    r"application (received|submitted|confirmed)",
    r"your application (has been )?(received|submitted)",
]


def parse_email(subject, from_addr, body, source_email_id):
    company = extract_client_company_from_content(subject, body, from_addr)
    job_url = extract_job_url(body)
    notes = (body or "")[:3000]
    subject_clean = (subject or "").strip()
    if _matches(subject_clean, GENERIC_SUBJECT_PATTERNS) or len(subject_clean) < 3:
        position = ""
    else:
        position = subject_clean[:200]
    status = "Applied"
    if re.search(r"reject|not (moving|advancing)|other candidates", (subject + " " + body).lower()):
        status = "Rejected"
    elif re.search(r"interview|next steps|move (forward|ahead)", (subject + " " + body).lower()):
        status = "In Progress"
    applied_date = None
    m = re.search(r"(\d{4}-\d{2}-\d{2})", body or "")
    if m:
        applied_date = m.group(1)
    return {
        "company": company,
        "position": position or "Job Application",
        "status": status,
        "notes": notes,
        "job_url": job_url or "",
        "source_email_id": source_email_id,
        "applied_date": applied_date,
    }


def classify_with_ai(subject, body):
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        import openai
        client = openai.OpenAI(api_key=api_key)
        prompt = (
            "Is this email a job application confirmation or rejection (not a job alert, not verify your account)? "
            "Reply with exactly: APPLICATION or REJECTION or SKIP. Email subject and snippet:\n"
            f"Subject: {subject}\nBody: {(body or '')[:1500]}"
        )
        r = client.chat.completions.create(model="gpt-3.5-turbo", messages=[{"role": "user", "content": prompt}], max_tokens=20)
        label = (r.choices[0].message.content or "").strip().upper()
        if "APPLICATION" in label or "REJECTION" in label:
            return "application"
        return "skip"
    except Exception:
        return None
