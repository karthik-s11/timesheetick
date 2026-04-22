from fastapi import APIRouter, Depends, HTTPException, Query, Request, Form
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from app.core.config import settings
from app.core.database import get_db
from app.models.models import TimeEntry, User
from datetime import datetime
import logging

router = APIRouter()

# Utility to decode action token
def decode_action_token(token: str):
    try:
        payload = jwt.decode(token, settings.ACTION_SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload
    except JWTError:
        return None

# Simple CSS for the HTML responses
BASE_STYLE = """
<style>
    body { font-family: 'Inter', system-ui, -apple-system, sans-serif; line-height: 1.6; color: #1e293b; background: #f8fafc; display: flex; align-items: center; justify-content: center; min-height: 100vh; margin: 0; }
    .card { background: white; padding: 2.5rem; border-radius: 1.25rem; box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.1); max-width: 450px; width: 90%; text-align: center; }
    .icon { font-size: 3.5rem; margin-bottom: 1.5rem; }
    .success { color: #10b981; }
    .error { color: #ef4444; }
    .btn { display: inline-block; background: #0d9488; color: white; padding: 0.75rem 1.5rem; border-radius: 0.5rem; text-decoration: none; font-weight: 600; transition: background 0.2s; border: none; cursor: pointer; width: 100%; margin-top: 1rem; }
    .btn:hover { background: #0f766e; }
    .form-group { text-align: left; margin-bottom: 1.5rem; }
    label { display: block; font-weight: 600; margin-bottom: 0.5rem; color: #475569; }
    textarea { width: 100%; padding: 0.75rem; border: 1px solid #e2e8f0; border-radius: 0.5rem; min-height: 100px; font-family: inherit; resize: vertical; box-sizing: border-box; }
    h1 { margin: 0 0 0.5rem; font-size: 1.5rem; }
    p { margin: 0 0 1.5rem; color: #64748b; }
</style>
"""

@router.get("/approve")
async def approve_time_entry(token: str = Query(...), db: Session = Depends(get_db)):
    payload = decode_action_token(token)
    if not payload or payload.get("action") != "APPROVE_ENTRY":
        return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon error'>⚠️</div><h1>Invalid Link</h1><p>This link is expired or invalid. Please log in to the portal to manage entries.</p></div>", status_code=400)
    
    entry_id = payload.get("id")
    manager_id = payload.get("manager_id")
    
    entry = db.query(TimeEntry).filter(TimeEntry.id == entry_id).first()
    if not entry:
         return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon error'>❌</div><h1>Entry Not Found</h1><p>The time entry you are trying to approve no longer exists.</p></div>", status_code=404)
    
    if entry.status != "PENDING":
        return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon success'>✅</div><h1>Already Processed</h1><p>This entry has already been {entry.status.lower()}. No further action needed.</p></div>")

    # Perform approval
    entry.status = "APPROVED"
    entry.approved_by_id = manager_id
    entry.approval_date = datetime.utcnow()
    db.commit()
    
    return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon success'>✅</div><h1>Entry Approved</h1><p>The time entry for <b>{entry.work_date}</b> has been successfully approved.</p><a href='{settings.FRONTEND_URL}' class='btn'>Back, to Portal</a></div>")

@router.get("/reject")
async def reject_form(token: str = Query(...), db: Session = Depends(get_db)):
    payload = decode_action_token(token)
    if not payload or payload.get("action") != "REJECT_ENTRY":
        return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon error'>⚠️</div><h1>Invalid Link</h1><p>This link is expired or invalid.</p></div>", status_code=400)
    
    entry_id = payload.get("id")
    entry = db.query(TimeEntry).filter(TimeEntry.id == entry_id).first()
    if not entry:
        return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon error'>❌</div><h1>Entry Not Found</h1><p>The time entry no longer exists.</p></div>", status_code=404)

    return HTMLResponse(content=f"""
    {BASE_STYLE}
    <div class='card'>
        <div class='icon error'>🚫</div>
        <h1>Reject Time Entry</h1>
        <p>Please provide a reason for rejecting the entry for <b>{entry.work_date}</b> ({entry.hours}h).</p>
        <form method='POST' action='reject?token={token}'>
            <div class='form-group'>
                <label>Rejection Reason</label>
                <textarea name='reason' placeholder='e.g., Please clarify the specific tasks performed...' required></textarea>
            </div>
            <button type='submit' class='btn' style='background: #ef4444;'>Confirm Rejection</button>
        </form>
    </div>
    """)

@router.post("/reject")
async def process_rejection(token: str = Query(...), reason: str = Form(...), db: Session = Depends(get_db)):
    payload = decode_action_token(token)
    if not payload or payload.get("action") != "REJECT_ENTRY":
         return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon error'>⚠️</div><h1>Invalid Link</h1><p>Invalid or expired session.</p></div>", status_code=400)
    
    entry_id = payload.get("id")
    manager_id = payload.get("manager_id")
    
    entry = db.query(TimeEntry).filter(TimeEntry.id == entry_id).first()
    if not entry:
        return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon error'>❌</div><h1>Entry Not Found</h1></div>", status_code=404)

    # Perform rejection
    entry.status = "REJECTED"
    entry.rejection_reason = reason
    entry.approved_by_id = manager_id
    entry.approval_date = datetime.utcnow()
    db.commit()
    
    return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon success'>🚫</div><h1>Entry Rejected</h1><p>The employee has been notified of the rejection and your reason.</p><a href='{settings.FRONTEND_URL}' class='btn'>Back to Portal</a></div>")

@router.get("/submit")
async def magic_login_submit(token: str = Query(...), db: Session = Depends(get_db)):
    payload = decode_action_token(token)
    if not payload or payload.get("action") != "MAGIC_SUBMIT":
        return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon error'>⚠️</div><h1>Expired Link</h1><p>Your magic link has expired for security. Please use the notification bell in the portal or request a new daily reminder.</p></div>", status_code=400)
    
    user_id = payload.get("id")
    # In a real app, you would issue a temporary cookie or redirect with a login token.
    # For now, we'll redirect to the frontend with a simple query param that the frontend can use to auto-fill or log in
    # However, for pure security, it's better to redirect to a special 'magic-login' route on frontend.
    return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon success'>🚀</div><h1>Magic Link Verified</h1><p>Redirecting you to your timesheet...</p><script>setTimeout(() => {{ window.location.href = '{settings.FRONTEND_URL}/timesheets?magic_token={token}'; }}, 1500);</script></div>")
