"""Fetch emails from Gmail using OAuth2."""
import base64
import os
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from config import BASE_DIR, GMAIL_QUERY

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
CREDENTIALS_PATH = BASE_DIR / "credentials.json"
TOKEN_PATH = BASE_DIR / "token.json"


def _ensure_credentials_file():
    """On Render: create credentials.json from GMAIL_CREDENTIALS_JSON env if set."""
    if CREDENTIALS_PATH.exists():
        return
    json_str = os.environ.get("GMAIL_CREDENTIALS_JSON", "").strip()
    if json_str:
        CREDENTIALS_PATH.write_text(json_str, encoding="utf-8")


def get_gmail_flow(redirect_uri=None):
    """Build flow for OAuth. redirect_uri required for production (e.g. Render)."""
    _ensure_credentials_file()
    if not CREDENTIALS_PATH.exists():
        raise FileNotFoundError(
            "credentials.json not found. Set GMAIL_CREDENTIALS_JSON on Render or add credentials.json."
        )
    flow = InstalledAppFlow.from_client_secrets_file(
        str(CREDENTIALS_PATH), SCOPES, redirect_uri=redirect_uri
    )
    return flow


def save_token_from_flow(flow, code):
    """Exchange code for token and save to token.json."""
    flow.fetch_token(code=code)
    TOKEN_PATH.write_text(flow.credentials.to_json(), encoding="utf-8")


def get_gmail_service():
    _ensure_credentials_file()
    creds = None
    if TOKEN_PATH.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not CREDENTIALS_PATH.exists():
                raise FileNotFoundError(
                    "credentials.json not found. Download from Google Cloud Console "
                    "or set GMAIL_CREDENTIALS_JSON on Render."
                )
            # No token: need OAuth. Local server can use run_local_server; production uses /auth/gmail.
            import os
            if os.environ.get("RENDER"):
                raise FileNotFoundError("GMAIL_NEED_AUTH")
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_PATH), SCOPES)
            creds = flow.run_local_server(port=0)
            with open(TOKEN_PATH, "w") as f:
                f.write(creds.to_json())
            return build("gmail", "v1", credentials=creds)
    return build("gmail", "v1", credentials=creds)


def decode_body(payload):
    if "body" in payload and payload["body"].get("data"):
        return base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="replace")
    if "parts" in payload:
        for part in payload["parts"]:
            if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
                return base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", errors="replace")
    return ""


def fetch_emails(max_results=150):
    service = get_gmail_service()
    results = service.users().messages().list(userId="me", q=GMAIL_QUERY, maxResults=max_results).execute()
    messages = results.get("messages", [])
    out = []
    for msg_ref in messages:
        mid = msg_ref["id"]
        msg = service.users().messages().get(userId="me", id=mid, format="full").execute()
        payload = msg.get("payload", {})
        headers = {h["name"].lower(): h["value"] for h in payload.get("headers", [])}
        subject = headers.get("subject", "")
        from_addr = headers.get("from", "")
        body = decode_body(payload)
        date_str = headers.get("date", "")
        out.append({"id": mid, "subject": subject, "from": from_addr, "body": body, "date": date_str})
    return out
