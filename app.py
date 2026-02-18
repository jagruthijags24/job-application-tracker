"""Flask app for Job Application Tracker."""
import os
from flask import Flask, render_template, request, jsonify, redirect

# Load .env for OPENAI_API_KEY
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from config import EXCEL_EXPORT_PATH
from database import (
    init_db,
    get_all_applications,
    add_application,
    update_application,
    delete_application,
    get_application_by_id,
)
from sync_service import run_sync
from email_fetcher import get_gmail_flow, save_token_from_flow

app = Flask(__name__)
STATUSES = ["Applied", "In Progress", "Interview", "Offer", "Rejected"]


@app.route("/")
def index():
    init_db()
    applications = get_all_applications()
    return render_template("index.html", applications=applications, statuses=STATUSES)


@app.route("/api/sync", methods=["POST"])
def api_sync():
    try:
        result = run_sync(max_results=100)
        return jsonify({"ok": True, **result})
    except FileNotFoundError as e:
        if str(e) == "GMAIL_NEED_AUTH":
            return jsonify({"ok": False, "error": "GMAIL_NEED_AUTH", "auth_url": "/auth/gmail"}), 401
        return jsonify({"ok": False, "error": str(e)}), 500
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/auth/gmail")
def auth_gmail():
    """Redirect to Google OAuth. Used when deployed (e.g. Render)."""
    redirect_uri = request.url_root.rstrip("/") + "/auth/gmail/callback"
    flow = get_gmail_flow(redirect_uri=redirect_uri)
    auth_url, _ = flow.authorization_url(access_type="offline", prompt="consent")
    return redirect(auth_url)


@app.route("/auth/gmail/callback")
def auth_gmail_callback():
    """Google redirects here with ?code=... Save token and send user to app."""
    code = request.args.get("code")
    if not code:
        return redirect("/?error=no_code")
    redirect_uri = request.url_root.rstrip("/") + "/auth/gmail/callback"
    flow = get_gmail_flow(redirect_uri=redirect_uri)
    try:
        save_token_from_flow(flow, code)
    except Exception:
        return redirect("/?error=token_failed")
    return redirect("/?gmail_linked=1")


@app.route("/api/applications", methods=["GET"])
def api_list():
    applications = get_all_applications()
    return jsonify(applications)


@app.route("/api/applications", methods=["POST"])
def api_add():
    data = request.get_json() or {}
    company = data.get("company", "").strip()
    if not company:
        return jsonify({"ok": False, "error": "Company is required"}), 400
    app_id = add_application(
        company=company,
        position=data.get("position", ""),
        status=data.get("status", "Applied"),
        notes=data.get("notes", ""),
        job_url=data.get("job_url", ""),
        applied_date=data.get("applied_date"),
    )
    return jsonify({"ok": True, "id": app_id})


@app.route("/api/applications/<int:app_id>", methods=["PUT"])
def api_update(app_id):
    app_row = get_application_by_id(app_id)
    if not app_row:
        return jsonify({"ok": False, "error": "Not found"}), 404
    data = request.get_json() or {}
    update_application(app_id, **{k: v for k, v in data.items() if k in ("company", "position", "status", "notes", "job_url", "applied_date")})
    return jsonify({"ok": True})


@app.route("/api/applications/<int:app_id>", methods=["DELETE"])
def api_delete(app_id):
    app_row = get_application_by_id(app_id)
    if not app_row:
        return jsonify({"ok": False, "error": "Not found"}), 404
    delete_application(app_id)
    return jsonify({"ok": True})


@app.route("/api/export/excel")
def export_excel():
    try:
        import openpyxl
        from openpyxl.utils import get_column_letter
        applications = get_all_applications()
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Applications"
        headers = ["Company", "Position", "Status", "Date Applied", "Job URL", "Notes"]
        for col, h in enumerate(headers, 1):
            ws.cell(row=1, column=col, value=h)
        for row, app in enumerate(applications, 2):
            ws.cell(row=row, column=1, value=app.get("company"))
            ws.cell(row=row, column=2, value=app.get("position"))
            ws.cell(row=row, column=3, value=app.get("status"))
            ws.cell(row=row, column=4, value=app.get("applied_date"))
            ws.cell(row=row, column=5, value=app.get("job_url"))
            ws.cell(row=row, column=6, value=(app.get("notes") or "")[:32000])
        EXCEL_EXPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        wb.save(EXCEL_EXPORT_PATH)
        return jsonify({"ok": True, "path": str(EXCEL_EXPORT_PATH)})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


def _scheduled_sync():
    """Run Gmail sync (used by scheduler). Catches errors so the scheduler keeps running."""
    try:
        run_sync(max_results=150)
    except Exception:
        pass


if __name__ == "__main__":
    _debug = True
    # Run Gmail sync every 2 hours to pick up status-update emails (rejected, interview, etc.)
    if os.environ.get("WERKZEUG_RUN_MAIN") == "true" or not _debug:
        from apscheduler.schedulers.background import BackgroundScheduler
        _sched = BackgroundScheduler()
        _sched.add_job(_scheduled_sync, "interval", hours=2, id="gmail_sync", max_instances=1)
        _sched.start()
    app.run(debug=_debug, port=5000)
