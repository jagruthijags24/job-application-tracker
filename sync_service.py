"""Sync job applications from Gmail."""
from email.utils import parsedate_to_datetime

from ai_parser import (
    is_application_email,
    is_verification_or_setup_email,
    is_html_garbage_email,
    parse_email,
    classify_with_ai,
    extract_client_company_from_content,
)
from database import (
    add_application,
    get_application_by_source_email_id,
    get_most_recent_application_by_company,
    get_all_notes_for_fix,
    update_application,
    delete_applications_by_source_ids,
)
from email_fetcher import fetch_emails


def _parse_date(date_str):
    if not date_str:
        return None
    try:
        dt = parsedate_to_datetime(date_str)
        return dt.strftime("%Y-%m-%d")
    except Exception:
        return None


def fix_previous_ats_companies():
    """Replace ATS company names with client names using notes."""
    fixed = 0
    for row in get_all_notes_for_fix():
        client = extract_client_company_from_content("", row.get("notes") or "", "")
        if client and client != "Unknown" and client != row.get("company"):
            update_application(row["id"], company=client)
            fixed += 1
    return fixed


def run_sync(max_results=100):
    synced = 0
    cleaned = 0
    fixed = 0
    updated = 0

    # Cleanup: remove verification/setup and HTML garbage entries
    emails = fetch_emails(max_results=max_results)
    to_remove_ids = []
    for em in emails:
        subj = em.get("subject", "")
        body = em.get("body", "")
        if is_verification_or_setup_email(subj, body) or is_html_garbage_email(subj, body):
            existing = get_application_by_source_email_id(em["id"])
            if existing:
                to_remove_ids.append(em["id"])
    if to_remove_ids:
        delete_applications_by_source_ids(to_remove_ids)
        cleaned = len(to_remove_ids)

    fixed = fix_previous_ats_companies()

    # Status-update statuses: when we get these, update existing application for that company
    STATUS_UPDATE_VALUES = ("Rejected", "In Progress", "Interview", "Offer")

    for em in emails:
        mid = em["id"]
        subject = em.get("subject", "")
        from_addr = em.get("from", "")
        body = em.get("body", "")

        if is_verification_or_setup_email(subject, body) or is_html_garbage_email(subject, body):
            continue
        if not is_application_email(subject, body):
            ai = classify_with_ai(subject, body)
            if ai != "application":
                continue

        existing_by_email = get_application_by_source_email_id(mid)
        if existing_by_email:
            continue

        parsed = parse_email(subject, from_addr, body, mid)
        company = parsed.get("company") or ""
        status = parsed.get("status") or "Applied"

        # If this email is a status update (rejection, interview, etc.), update existing row for this company
        if status in STATUS_UPDATE_VALUES and company:
            existing_by_company = get_most_recent_application_by_company(company)
            if existing_by_company:
                update_application(
                    existing_by_company["id"],
                    status=status,
                    source_email_id=mid,
                )
                updated += 1
                continue

        applied_date = _parse_date(em.get("date")) or parsed.get("applied_date")
        add_application(
            company=parsed["company"],
            position=parsed["position"],
            status=parsed["status"],
            notes=parsed["notes"],
            job_url=parsed["job_url"],
            source_email_id=mid,
            applied_date=applied_date,
        )
        synced += 1

    return {"synced": synced, "cleaned": cleaned, "fixed": fixed, "updated": updated}
