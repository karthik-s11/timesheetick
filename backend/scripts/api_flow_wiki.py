import csv
import io
import json
import os
import sys
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib import error, parse, request


ROOT_DIR = Path(__file__).resolve().parents[2]
OUTPUT_FILE = ROOT_DIR / "API_wiki.md"

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000/api").rstrip("/")
ADMIN_IDENTIFIER = os.getenv("ADMIN_IDENTIFIER", "")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
CRON_SECRET = os.getenv("CRON_SECRET", "")
ALLOW_ADMIN_PASSWORD_CHANGE_TEST = os.getenv("ALLOW_ADMIN_PASSWORD_CHANGE_TEST", "false").lower() == "true"


@dataclass
class CallResult:
    method: str
    path: str
    purpose: str
    request_body: Any
    http_status: Optional[int]
    response_body: Any
    ok: bool
    notes: str = ""


@dataclass
class RunContext:
    started_at: str = field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    credentials: List[Dict[str, str]] = field(default_factory=list)
    calls: List[CallResult] = field(default_factory=list)
    manual_steps: List[str] = field(default_factory=list)
    skipped: List[str] = field(default_factory=list)
    observations: List[str] = field(default_factory=list)


class ApiClient:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url

    def request(
        self,
        method: str,
        path: str,
        *,
        query: Optional[Dict[str, Any]] = None,
        json_body: Optional[Any] = None,
        token: Optional[str] = None,
        headers: Optional[Dict[str, str]] = None,
        files: Optional[List[Tuple[str, str, bytes, str]]] = None,
    ) -> Tuple[int, Any]:
        url = f"{self.base_url}{path}"
        if query:
            url += "?" + parse.urlencode({k: v for k, v in query.items() if v is not None}, doseq=True)

        req_headers = {"Accept": "application/json"}
        if token:
            req_headers["Authorization"] = f"Bearer {token}"
        if headers:
            req_headers.update(headers)

        data = None
        if files:
            data, content_type = encode_multipart({}, files)
            req_headers["Content-Type"] = content_type
        elif json_body is not None:
            data = json.dumps(json_body).encode("utf-8")
            req_headers["Content-Type"] = "application/json"

        req = request.Request(url, data=data, headers=req_headers, method=method)
        try:
            with request.urlopen(req, timeout=60) as resp:
                raw = resp.read().decode("utf-8")
                return resp.status, decode_json(raw)
        except error.HTTPError as exc:
            raw = exc.read().decode("utf-8")
            return exc.code, decode_json(raw)


def decode_json(raw: str) -> Any:
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def encode_multipart(
    fields: Dict[str, str],
    files: List[Tuple[str, str, bytes, str]],
) -> Tuple[bytes, str]:
    boundary = f"----TimeTracker{uuid.uuid4().hex}"
    parts: List[bytes] = []

    for key, value in fields.items():
        parts.extend(
            [
                f"--{boundary}\r\n".encode(),
                f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode(),
                str(value).encode(),
                b"\r\n",
            ]
        )

    for field_name, filename, content, content_type in files:
        parts.extend(
            [
                f"--{boundary}\r\n".encode(),
                f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'.encode(),
                f"Content-Type: {content_type}\r\n\r\n".encode(),
                content,
                b"\r\n",
            ]
        )

    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def record(
    context: RunContext,
    method: str,
    path: str,
    purpose: str,
    request_body: Any,
    http_status: Optional[int],
    response_body: Any,
    ok: bool,
    notes: str = "",
) -> None:
    context.calls.append(
        CallResult(method, path, purpose, request_body, http_status, response_body, ok, notes)
    )


def require_env() -> None:
    missing = [name for name, value in [("ADMIN_IDENTIFIER", ADMIN_IDENTIFIER), ("ADMIN_PASSWORD", ADMIN_PASSWORD)] if not value]
    if missing:
        print(f"Missing required env vars: {', '.join(missing)}", file=sys.stderr)
        sys.exit(1)


def shorten(value: Any, limit: int = 1200) -> str:
    rendered = json.dumps(value, indent=2, default=str)
    return rendered if len(rendered) <= limit else rendered[: limit - 18] + "\n... truncated ..."


def add_credential(context: RunContext, label: str, name: str, email: str, username: str, password: str) -> None:
    context.credentials.append(
        {
            "label": label,
            "name": name,
            "email": email,
            "username": username,
            "correct_password": password,
            "incorrect_password": f"{password}Wrong1!",
        }
    )


def profile_id(login_response: Any) -> Optional[int]:
    try:
        return login_response["data"]["profile"]["id"]
    except Exception:
        return None


def csv_bytes(rows: List[Dict[str, str]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


def write_wiki(context: RunContext) -> None:
    lines: List[str] = [
        "# API Wiki",
        "",
        f"Generated by `backend/scripts/api_flow_wiki.py` on `{context.started_at}`.",
        "",
        "## Scope",
        "",
        f"- API base URL: `{API_BASE_URL}`",
        "- This file is generated from a logical smoke flow against mounted backend routes.",
        "- `support.py` and `cron.py` exist in the codebase but are not mounted in `main.py`, so they are documented as unreachable until routed.",
        "",
        "## Test Credentials",
        "",
    ]

    if context.credentials:
        lines.extend(
            [
                "| Label | Name | Email | Username | Correct Password | Incorrect Password | Expected First Login Result |",
                "| --- | --- | --- | --- | --- | --- | --- |",
            ]
        )
        for cred in context.credentials:
            lines.append(
                f"| {cred['label']} | {cred['name']} | `{cred['email']}` | `{cred['username']}` | "
                f"`{cred['correct_password']}` | `{cred['incorrect_password']}` | `otp_required` |"
            )
    else:
        lines.append("No disposable test users were created.")

    lines.extend(
        [
            "",
            "## OTP Security",
            "",
            "- The current backend does not expose the valid OTP through a public API response. That is the correct and safer design.",
            "- A valid OTP can only be obtained from the email delivery channel, mailbox access, or direct database access by an operator.",
            "- This script therefore tests only `otp_required` and invalid OTP behavior through public APIs.",
            "",
        ]
    )

    if context.observations:
        lines.extend(["## Observations", ""])
        lines.extend([f"- {item}" for item in context.observations])
        lines.append("")

    if context.manual_steps:
        lines.extend(["## Manual Steps", ""])
        lines.extend([f"- {item}" for item in context.manual_steps])
        lines.append("")

    if context.skipped:
        lines.extend(["## Skipped Or Optional", ""])
        lines.extend([f"- {item}" for item in context.skipped])
        lines.append("")

    lines.extend(["## Request/Response Flow", ""])
    for index, call in enumerate(context.calls, 1):
        lines.extend(
            [
                f"### {index}. `{call.method} {call.path}`",
                "",
                f"- Purpose: {call.purpose}",
                f"- HTTP status: `{call.http_status}`",
                f"- Result: `{'PASS' if call.ok else 'CHECK'}`",
            ]
        )
        if call.notes:
            lines.append(f"- Notes: {call.notes}")
        lines.extend(
            [
                "- Request:",
                "```json",
                shorten(call.request_body),
                "```",
                "- Response:",
                "```json",
                shorten(call.response_body),
                "```",
                "",
            ]
        )

    OUTPUT_FILE.write_text("\n".join(lines), encoding="utf-8")


def create_user(
    client: ApiClient,
    context: RunContext,
    token: str,
    payload: Dict[str, Any],
    label: str,
    default_password: str,
) -> Dict[str, Any]:
    status, body = client.request("POST", "/users", token=token, json_body=payload)
    record(context, "POST", "/users", f"Create {label.lower()}", payload, status, body, status == 201)
    data = (body or {}).get("data") or {}
    if data.get("id") and data.get("username"):
        add_credential(context, label, payload["name"], payload["email"], data["username"], default_password)
    return data


def main() -> None:
    require_env()
    client = ApiClient(API_BASE_URL)
    context = RunContext()
    stamp = int(time.time())
    default_password = "Tickmarks@123"

    admin_bad_req = {"identifier": ADMIN_IDENTIFIER, "password": f"{ADMIN_PASSWORD}wrong"}
    status, body = client.request("POST", "/auth/login", json_body=admin_bad_req)
    record(context, "POST", "/auth/login", "Admin login with incorrect credentials", admin_bad_req, status, body, (body or {}).get("statusCode") == 401, "The route may still return HTTP 200 with a body-level error code.")

    status, body = client.request("POST", "/auth/login", json_body={"identifier": ADMIN_IDENTIFIER, "password": ADMIN_PASSWORD})
    admin_token = ((body or {}).get("data") or {}).get("token")
    admin_id = profile_id(body)
    record(context, "POST", "/auth/login", "Admin login with correct credentials", {"identifier": ADMIN_IDENTIFIER, "password": "<redacted>"}, status, body, bool(admin_token))
    if not admin_token or not admin_id:
        context.observations.append("Admin login failed, so the script could not continue.")
        write_wiki(context)
        return

    status, body = client.request("GET", "/users/me", token=admin_token)
    record(context, "GET", "/users/me", "Fetch current admin profile", None, status, body, status == 200)

    status, body = client.request("GET", "/users", token=admin_token, query={"page": 1, "size": 20})
    record(context, "GET", "/users", "List users", {"page": 1, "size": 20}, status, body, status == 200)

    manager = create_user(
        client,
        context,
        admin_token,
        {"name": f"API Manager {stamp}", "email": f"apimanager{stamp}@putsbox.com", "parent_id": admin_id, "roles": ["Manager"]},
        "Manager Test User",
        default_password,
    )
    member = create_user(
        client,
        context,
        admin_token,
        {"name": f"API Member {stamp}", "email": f"apimember{stamp}@putsbox.com", "parent_id": manager.get("id") or admin_id, "roles": ["Member"]},
        "Member Test User",
        default_password,
    )
    reset_user = create_user(
        client,
        context,
        admin_token,
        {"name": f"API Reset {stamp}", "email": f"apireset{stamp}@putsbox.com", "parent_id": admin_id, "roles": ["Member"]},
        "Reset Test User",
        default_password,
    )

    if member.get("id"):
        status, body = client.request("GET", f"/users/{member['id']}", token=admin_token)
        record(context, "GET", f"/users/{member['id']}", "Fetch created member user", None, status, body, status == 200)
        update_payload = {"name": f"API Member {stamp} Updated", "parent_id": manager.get("id") or admin_id}
        status, body = client.request("PUT", f"/users/{member['id']}", token=admin_token, json_body=update_payload)
        record(context, "PUT", f"/users/{member['id']}", "Update created member user", update_payload, status, body, status == 200)
        status, body = client.request("PUT", f"/users/{member['id']}/roles", token=admin_token, json_body=["Member"])
        record(context, "PUT", f"/users/{member['id']}/roles", "Update member roles", ["Member"], status, body, status == 200)

    status, body = client.request("GET", "/users/managers/list", token=admin_token)
    record(context, "GET", "/users/managers/list", "List managers", None, status, body, status == 200)

    if reset_user.get("id"):
        status, body = client.request("POST", f"/users/{reset_user['id']}/reset-password", token=admin_token, json_body={"new_password": "ResetPass1!"})
        record(context, "POST", f"/users/{reset_user['id']}/reset-password", "Reset disposable user password", {"new_password": "ResetPass1!"}, status, body, status == 200)
        for cred in context.credentials:
            if cred["label"] == "Reset Test User":
                cred["correct_password"] = "ResetPass1!"
                cred["incorrect_password"] = "ResetPass1!Wrong1!"

    member_email = member.get("email", f"apimember{stamp}@putsbox.com")
    status, body = client.request("POST", "/auth/login", json_body={"identifier": member_email, "password": f"{default_password}Wrong1!"})
    record(context, "POST", "/auth/login", "Member login with incorrect credentials", {"identifier": member_email, "password": f"{default_password}Wrong1!"}, status, body, (body or {}).get("statusCode") == 401)
    status, body = client.request("POST", "/auth/login", json_body={"identifier": member_email, "password": default_password})
    record(context, "POST", "/auth/login", "Member login with correct first-time credentials", {"identifier": member_email, "password": "<redacted>"}, status, body, (body or {}).get("status") == "otp_required")
    status, body = client.request("POST", "/auth/verify-first-login", json_body={"email": member_email, "otp": "000000", "new_password": "MemberPass1!"})
    record(context, "POST", "/auth/verify-first-login", "Verify first login with invalid OTP", {"email": member_email, "otp": "000000", "new_password": "MemberPass1!"}, status, body, (body or {}).get("statusCode") == 400)

    register_email = f"apiregister{stamp}@putsbox.com"
    register_payload = {"name": f"API Register {stamp}", "email": register_email, "password": "Register1!", "roles": ["Member"]}
    status, body = client.request("POST", "/auth/register", json_body=register_payload)
    record(context, "POST", "/auth/register", "Self-service registration", register_payload, status, body, (body or {}).get("statusCode") == 201)
    status, body = client.request("POST", "/auth/login", json_body={"identifier": register_email, "password": "Register1!"})
    record(context, "POST", "/auth/login", "Registered but unverified user login attempt", {"identifier": register_email, "password": "<redacted>"}, status, body, (body or {}).get("statusCode") == 403)
    status, body = client.request("POST", "/auth/resend-verification", query={"email": register_email})
    record(context, "POST", "/auth/resend-verification", "Resend verification for existing registered user", {"email": register_email}, status, body, status == 200)
    status, body = client.request("POST", "/auth/resend-verification", query={"email": f"missing{stamp}@putsbox.com"})
    record(context, "POST", "/auth/resend-verification", "Resend verification for missing user", {"email": f"missing{stamp}@putsbox.com"}, status, body, status == 200)
    status, body = client.request("GET", "/auth/verify-email", query={"token": "invalid-token"})
    record(context, "GET", "/auth/verify-email", "Verify email with invalid token", {"token": "invalid-token"}, status, body, status == 400)
    status, body = client.request("POST", "/auth/request-password-reset", json_body={"email": register_email})
    record(context, "POST", "/auth/request-password-reset", "Password reset request for existing user", {"email": register_email}, status, body, status == 200)
    status, body = client.request("POST", "/auth/request-password-reset", json_body={"email": f"unknown{stamp}@putsbox.com"})
    record(context, "POST", "/auth/request-password-reset", "Password reset request for missing user", {"email": f"unknown{stamp}@putsbox.com"}, status, body, status == 200)
    status, body = client.request("POST", "/auth/reset-password", json_body={"token": "invalid-token", "new_password": "Changed1!"})
    record(context, "POST", "/auth/reset-password", "Reset password with invalid token", {"token": "invalid-token", "new_password": "Changed1!"}, status, body, status == 400)

    if ALLOW_ADMIN_PASSWORD_CHANGE_TEST:
        status, body = client.request("POST", "/users/me/password", token=admin_token, json_body={"old_password": ADMIN_PASSWORD, "new_password": "AdminTemp1!"})
        record(context, "POST", "/users/me/password", "Change admin password to temporary value", {"old_password": "<redacted>", "new_password": "AdminTemp1!"}, status, body, status == 200, "Optional destructive test.")
    else:
        context.skipped.append("`POST /api/users/me/password` is skipped by default because changing the admin password is destructive unless the script can safely revert it.")

    project_payload = {
        "name": f"API Project {stamp}",
        "client": "Putsbox QA",
        "manager_id": manager.get("id") or admin_id,
        "reporting_area": "QA",
    }
    status, body = client.request("POST", "/projects", token=admin_token, json_body=project_payload)
    record(context, "POST", "/projects", "Create disposable project", project_payload, status, body, status == 201)
    project = (body or {}).get("data") or {}
    project_id = project.get("id")

    status, body = client.request("GET", "/projects", token=admin_token)
    record(context, "GET", "/projects", "List projects", None, status, body, status == 200)

    if project_id:
        status, body = client.request("GET", f"/projects/{project_id}", token=admin_token)
        record(context, "GET", f"/projects/{project_id}", "Fetch created project", None, status, body, status == 200)
        update_project = {"client": "Putsbox QA Updated", "reporting_area": "Automation"}
        status, body = client.request("PUT", f"/projects/{project_id}", token=admin_token, json_body=update_project)
        record(context, "PUT", f"/projects/{project_id}", "Update project", update_project, status, body, status == 200)
        if member.get("id"):
            add_member = {"user_id": member["id"], "bill_rate": 50}
            status, body = client.request("POST", f"/projects/{project_id}/members", token=admin_token, json_body=add_member)
            record(context, "POST", f"/projects/{project_id}/members", "Add member to project", add_member, status, body, status == 201)
        status, body = client.request("GET", f"/projects/{project_id}/members", token=admin_token)
        record(context, "GET", f"/projects/{project_id}/members", "List project members", None, status, body, status == 200)
        import_rows = [{"name": f"Imported Project {stamp}", "client": "Putsbox Imports", "reporting_area": "Imports", "manager_email": manager.get("email") or member_email, "status": "true"}]
        status, body = client.request("POST", "/projects/import", token=admin_token, files=[("file", "projects.csv", csv_bytes(import_rows), "text/csv")])
        record(context, "POST", "/projects/import", "Import standard project CSV", import_rows, status, body, status == 200)

        today = datetime.utcnow().date().isoformat()
        project_entry = {"project_id": project_id, "work_date": today, "hours": 2, "notes": "Project work entry for smoke test"}
        status, body = client.request("POST", "/time-entries", token=admin_token, json_body=project_entry)
        record(context, "POST", "/time-entries", "Create admin-owned project time entry", project_entry, status, body, status == 201)
        project_entry_id = ((body or {}).get("data") or {}).get("id")

        activity_entry = {"activity_type": "TRAINING_TIME", "work_date": today, "hours": 1.5, "notes": "Training activity entry"}
        status, body = client.request("POST", "/time-entries", token=admin_token, json_body=activity_entry)
        record(context, "POST", "/time-entries", "Create admin-owned activity entry", activity_entry, status, body, status == 201)
        rejected_entry_id = ((body or {}).get("data") or {}).get("id")

        deletable_entry = {"activity_type": "IDLE_TIME", "work_date": today, "hours": 0.5, "notes": "Idle time delete flow"}
        status, body = client.request("POST", "/time-entries", token=admin_token, json_body=deletable_entry)
        record(context, "POST", "/time-entries", "Create pending activity entry for delete flow", deletable_entry, status, body, status == 201)
        deletable_entry_id = ((body or {}).get("data") or {}).get("id")

        status, body = client.request("GET", "/time-entries", token=admin_token)
        record(context, "GET", "/time-entries", "List time entries", None, status, body, status == 200)
        if project_entry_id:
            status, body = client.request("GET", f"/time-entries/{project_entry_id}", token=admin_token)
            record(context, "GET", f"/time-entries/{project_entry_id}", "Fetch project time entry", None, status, body, status == 200)
            update_entry = {"hours": 2.5, "notes": "Updated through smoke test"}
            status, body = client.request("PUT", f"/time-entries/{project_entry_id}", token=admin_token, json_body=update_entry)
            record(context, "PUT", f"/time-entries/{project_entry_id}", "Update project time entry", update_entry, status, body, status == 200)
            status, body = client.request("GET", "/time-entries/pending/approvals", token=admin_token, query={"status": "ALL"})
            record(context, "GET", "/time-entries/pending/approvals", "List pending approvals as admin", {"status": "ALL"}, status, body, status == 200)
            status, body = client.request("POST", f"/time-entries/{project_entry_id}/approve", token=admin_token, json_body={"status": "APPROVED"})
            record(context, "POST", f"/time-entries/{project_entry_id}/approve", "Approve project time entry", {"status": "APPROVED"}, status, body, status == 200)
        if rejected_entry_id:
            reject_body = {"status": "REJECTED", "rejection_reason": "Needs clearer detail"}
            status, body = client.request("POST", f"/time-entries/{rejected_entry_id}/approve", token=admin_token, json_body=reject_body)
            record(context, "POST", f"/time-entries/{rejected_entry_id}/approve", "Reject activity time entry", reject_body, status, body, status == 200)
            resubmit = {"hours": 1.75, "notes": "Updated after rejection", "resubmission_notes": "Expanded details"}
            status, body = client.request("POST", f"/time-entries/{rejected_entry_id}/resubmit", token=admin_token, json_body=resubmit)
            record(context, "POST", f"/time-entries/{rejected_entry_id}/resubmit", "Resubmit rejected time entry", resubmit, status, body, status == 200)
        if deletable_entry_id:
            status, body = client.request("DELETE", f"/time-entries/{deletable_entry_id}", token=admin_token)
            record(context, "DELETE", f"/time-entries/{deletable_entry_id}", "Delete pending time entry", None, status, body, status == 200)

        for path, purpose in [
            ("/reports/summary", "Summary report"),
            ("/reports/daily", "Daily report"),
            ("/reports/by-reporting-area", "Report by reporting area"),
            (f"/reports/user/{admin_id}", "Detailed user report"),
            ("/notifications", "List notifications"),
        ]:
            status, body = client.request("GET", path, token=admin_token)
            record(context, "GET", path, purpose, None, status, body, status == 200)

        notifications = (((context.calls[-1].response_body or {}).get("data")) or {}).get("notifications") or []
        if notifications:
            notification_id = notifications[0]["id"]
            status, body = client.request("PATCH", f"/notifications/{notification_id}/read", token=admin_token)
            record(context, "PATCH", f"/notifications/{notification_id}/read", "Mark first notification as read", None, status, body, status == 200)
        else:
            context.skipped.append("`PATCH /api/notifications/{id}/read` was skipped because no notification existed during the run.")
        status, body = client.request("POST", "/notifications/read-all", token=admin_token)
        record(context, "POST", "/notifications/read-all", "Mark all notifications as read", None, status, body, status == 200)

        if member.get("id"):
            status, body = client.request("DELETE", f"/projects/{project_id}/members/{member['id']}", token=admin_token)
            record(context, "DELETE", f"/projects/{project_id}/members/{member['id']}", "Remove member from project", None, status, body, status == 200)
        status, body = client.request("DELETE", f"/projects/{project_id}", token=admin_token)
        record(context, "DELETE", f"/projects/{project_id}", "Deactivate created project", None, status, body, status == 200)

    support_payload = {"name": "API Smoke Test", "email": f"supportflow{stamp}@putsbox.com", "category": "automation", "message": "Support route smoke test"}
    status, body = client.request("POST", "/support/feedback", json_body=support_payload)
    record(context, "POST", "/support/feedback", "Support route reachability check", support_payload, status, body, status == 200, "If this is 404, the route exists in code but is not mounted.")
    auth_header = {"Authorization": f"Bearer {CRON_SECRET or 'invalid-secret'}"}
    status, body = client.request("POST", "/cron/weekly-reminders", headers=auth_header)
    record(context, "POST", "/cron/weekly-reminders", "Cron route reachability check", {"authorization": auth_header["Authorization"]}, status, body, status == 200, "If this is 404, the route exists in code but is not mounted.")

    context.manual_steps.append(f"Use the OTP delivered to `{member_email}` to verify `POST /api/auth/verify-first-login` with a valid OTP and a strong new password.")
    context.manual_steps.append(f"Use the verification email sent to `{register_email}` to test `GET /api/auth/verify-email?token=...` with a valid token.")
    context.manual_steps.append(f"Use the password reset email sent to `{register_email}` to test `POST /api/auth/reset-password` with a valid token.")
    context.observations.append("The login route wraps some failures in a body-level `statusCode`, so API consumers should inspect both HTTP status and response body until the route is normalized.")
    context.observations.append("Admin-created users are ideal for smoke tests because they expose generated usernames and the first-login OTP flow without manual database setup.")

    write_wiki(context)
    print(f"API wiki written to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
