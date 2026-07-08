from fastapi import APIRouter, Depends, HTTPException, Query, Request, Form, BackgroundTasks
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from app.core.config import settings
from app.core.database import get_db
from app.models.models import TimeEntry, User, Project, ProjectManager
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
    .btn { display: block; background: #0d9488; color: white; padding: 0.75rem 1.5rem; border-radius: 0.5rem; text-decoration: none; font-weight: 600; transition: background 0.2s; border: none; cursor: pointer; width: 100%; margin-top: 1.5rem; box-sizing: border-box; }
    .btn:hover { background: #0f766e; }
    .form-group { text-align: left; margin-bottom: 1.5rem; }
    label { display: block; font-weight: 600; margin-bottom: 0.5rem; color: #475569; }
    textarea { width: 100%; padding: 0.75rem; border: 1px solid #e2e8f0; border-radius: 0.5rem; min-height: 100px; font-family: inherit; resize: vertical; box-sizing: border-box; }
    h1 { margin: 0 0 0.5rem; font-size: 1.5rem; }
    p { margin: 0 0 1.5rem; color: #64748b; }
</style>
"""

@router.get("/approve")
async def approve_time_entry(background_tasks: BackgroundTasks, token: str = Query(...), db: Session = Depends(get_db)):
    payload = decode_action_token(token)
    if not payload or payload.get("action") != "APPROVE_ENTRY":
        return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon error'>⚠️</div><h1>Invalid Link</h1><p>This link is expired or invalid. Please log in to the portal to manage entries.</p></div>", status_code=400)
    
    entry_id = payload.get("id")
    manager_id = payload.get("manager_id")
    
    entry = db.query(TimeEntry).filter(TimeEntry.id == entry_id).first()
    if not entry:
         return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon error'>❌</div><h1>Entry Not Found</h1><p>The time entry you are trying to approve no longer exists.</p></div>", status_code=404)
    
    if entry.status != "PENDING":
        return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon success'>✅</div><h1>Entry Already Processed</h1><p>The time entry for <b>{entry.work_date}</b> has already been <b>{entry.status}</b>. No further action is required.</p><a href='{settings.FRONTEND_URL}' class='btn'>Back to Portal</a></div>")

    # Perform approval
    entry.status = "APPROVED"
    entry.approved_by_id = manager_id
    entry.approval_date = datetime.utcnow()
    db.commit()
    
    # Send Notifications
    try:
        from app.services.email_service import email_service
        from app.api.time_entries import build_entry_response
        manager = db.query(User).get(manager_id)
        employee = db.query(User).get(entry.user_id)
        
        if manager and employee:
            project_name = build_entry_response(entry, db)["project_name"]
            entry_details = {"project_name": project_name, "work_date": str(entry.work_date), "hours": float(entry.hours)}
            
            # 1. Manager Confirmation
            background_tasks.add_task(
                email_service.send_manager_action_confirmation,
                manager_email=manager.email,
                manager_name=manager.name,
                employee_name=employee.name,
                status=entry.status,
                entry_details=entry_details
            )
            
            # 2. Employee Status Notification
            background_tasks.add_task(
                email_service.send_timesheet_status_notification,
                employee_email=employee.email,
                employee_name=employee.name,
                project_name=project_name,
                status=entry.status,
                manager_name=manager.name
            )
            
            notified_emails = {manager.email, employee.email}
            
            # 3. Boss FYI (if not the same person)
            if employee.parent_id and employee.parent_id != manager.id:
                reporting_manager = db.query(User).get(employee.parent_id)
                if reporting_manager:
                    background_tasks.add_task(
                        email_service.send_boss_approval_fyi,
                        boss_email=reporting_manager.email,
                        boss_name=reporting_manager.name,
                        employee_name=employee.name,
                        project_name=project_name,
                        manager_name=manager.name,
                        entry_details=entry_details
                    )
                    notified_emails.add(reporting_manager.email)
            
            # 4. Other Project Managers FYI
            if entry.project_id:
                project = db.query(Project).get(entry.project_id)
                if project:
                    for proj_mgr in project.managers:
                        if proj_mgr.email not in notified_emails:
                            background_tasks.add_task(
                                email_service.send_boss_approval_fyi,
                                boss_email=proj_mgr.email,
                                boss_name=proj_mgr.name,
                                employee_name=employee.name,
                                project_name=project_name,
                                manager_name=manager.name,
                                entry_details=entry_details
                            )
                            notified_emails.add(proj_mgr.email)
    except Exception as e:
        print(f"Failed to send approval notifications: {e}")
    
    return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon success'>✅</div><h1>Entry Approved</h1><p>The time entry for <b>{entry.work_date}</b> has been successfully approved.</p><a href='{settings.FRONTEND_URL}' class='btn'>Back to Portal</a></div>")

@router.get("/reject")
async def reject_form(token: str = Query(...), db: Session = Depends(get_db)):
    payload = decode_action_token(token)
    if not payload or payload.get("action") != "REJECT_ENTRY":
        return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon error'>⚠️</div><h1>Invalid Link</h1><p>This link is expired or invalid.</p></div>", status_code=400)
    
    entry_id = payload.get("id")
    entry = db.query(TimeEntry).filter(TimeEntry.id == entry_id).first()
    if not entry:
        return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon error'>❌</div><h1>Entry Not Found</h1><p>The time entry no longer exists.</p></div>", status_code=404)
    
    if entry.status != "PENDING":
        return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon success'>✅</div><h1>Entry Already Processed</h1><p>The time entry for <b>{entry.work_date}</b> has already been <b>{entry.status}</b>. Links for this entry are no longer active.</p><a href='{settings.FRONTEND_URL}' class='btn'>Back to Portal</a></div>")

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
async def process_rejection(background_tasks: BackgroundTasks, token: str = Query(...), reason: str = Form(...), db: Session = Depends(get_db)):
    payload = decode_action_token(token)
    if not payload or payload.get("action") != "REJECT_ENTRY":
         return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon error'>⚠️</div><h1>Invalid Link</h1><p>Invalid or expired session.</p></div>", status_code=400)
    
    entry_id = payload.get("id")
    manager_id = payload.get("manager_id")
    
    entry = db.query(TimeEntry).filter(TimeEntry.id == entry_id).first()
    if not entry:
        return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon error'>❌</div><h1>Entry Not Found</h1></div>", status_code=404)

    if entry.status != "PENDING":
        return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon success'>✅</div><h1>Action Revoked</h1><p>This entry was already {entry.status} by another action.</p></div>")

    # Perform rejection
    entry.status = "REJECTED"
    entry.rejection_reason = reason
    entry.approved_by_id = manager_id
    entry.approval_date = datetime.utcnow()
    db.commit()
    
    # Send Notifications
    try:
        from app.services.email_service import email_service
        from app.api.time_entries import build_entry_response
        manager = db.query(User).get(manager_id)
        employee = db.query(User).get(entry.user_id)
        
        if manager and employee:
            project_name = build_entry_response(entry, db)["project_name"]
            
            # 1. Manager Confirmation
            background_tasks.add_task(
                email_service.send_manager_action_confirmation,
                manager_email=manager.email,
                manager_name=manager.name,
                employee_name=employee.name,
                status=entry.status,
                entry_details={"project_name": project_name, "work_date": str(entry.work_date), "hours": float(entry.hours)}
            )
            
            # 2. Employee Status Notification
            background_tasks.add_task(
                email_service.send_timesheet_status_notification,
                employee_email=employee.email,
                employee_name=employee.name,
                project_name=project_name,
                status=entry.status,
                manager_name=manager.name,
                rejection_reason=entry.rejection_reason
            )
            
            notified_emails = {manager.email, employee.email}
            
            # 3. Boss FYI (if not the same person)
            if employee.parent_id and employee.parent_id != manager.id:
                reporting_manager = db.query(User).get(employee.parent_id)
                if reporting_manager:
                    background_tasks.add_task(
                        email_service.send_boss_rejection_fyi,
                        boss_email=reporting_manager.email,
                        boss_name=reporting_manager.name,
                        employee_name=employee.name,
                        project_name=project_name,
                        rejection_reason=entry.rejection_reason,
                        manager_name=manager.name
                    )
                    notified_emails.add(reporting_manager.email)
            
            # 4. Other Project Managers FYI
            if entry.project_id:
                project = db.query(Project).get(entry.project_id)
                if project:
                    for proj_mgr in project.managers:
                        if proj_mgr.email not in notified_emails:
                            background_tasks.add_task(
                                email_service.send_boss_rejection_fyi,
                                boss_email=proj_mgr.email,
                                boss_name=proj_mgr.name,
                                employee_name=employee.name,
                                project_name=project_name,
                                rejection_reason=entry.rejection_reason,
                                manager_name=manager.name
                            )
                            notified_emails.add(proj_mgr.email)
    except Exception as e:
        print(f"Failed to send rejection notifications: {e}")
    
    return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon success'>🚫</div><h1>Entry Rejected</h1><p>The employee has been notified of the rejection and your reason.</p><a href='{settings.FRONTEND_URL}' class='btn'>Back to Portal</a></div>")

@router.get("/submit")
async def magic_login_submit(token: str = Query(...), db: Session = Depends(get_db)):
    payload = decode_action_token(token)
    if not payload or payload.get("action") != "MAGIC_SUBMIT":
        return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon error'>⚠️</div><h1>Expired Link</h1><p>Your magic link has expired for security. Please use the notification bell in the portal or request a new daily reminder.</p></div>", status_code=400)
    
    user_id = payload.get("id")
    return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon success'>🚀</div><h1>Magic Link Verified</h1><p>Redirecting you to your timesheet...</p><script>setTimeout(() => {{ window.location.href = '{settings.FRONTEND_URL}/timesheets?magic_token={token}'; }}, 1500);</script></div>")


@router.get("/bulk-approve")
async def bulk_approve(background_tasks: BackgroundTasks, token: str = Query(...), db: Session = Depends(get_db)):
    payload = decode_action_token(token)
    if not payload or payload.get("action") != "BULK_APPROVE":
        return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon error'>⚠️</div><h1>Invalid Link</h1><p>This link is expired or invalid.</p></div>", status_code=400)
    
    manager_id = payload.get("manager_id")
    
    pending_entries = db.query(TimeEntry).join(ProjectManager, ProjectManager.project_id == TimeEntry.project_id).filter(
        ProjectManager.user_id == manager_id,
        TimeEntry.status == "PENDING"
    ).all()
    
    if not pending_entries:
        return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon success'>✅</div><h1>No Pending Entries</h1><p>All items have already been processed.</p></div>")

    count = 0
    now = datetime.utcnow()
    from app.services.email_service import email_service
    from app.api.time_entries import build_entry_response
    manager = db.query(User).get(manager_id)
    
    for entry in pending_entries:
        entry.status = "APPROVED"
        entry.approved_by_id = manager_id
        entry.approval_date = now
        count += 1
        
        # Notifications for each entry
        try:
            employee = db.query(User).get(entry.user_id)
            if employee:
                project_name = build_entry_response(entry, db)["project_name"]
                
                # 1. Employee Status Notification
                background_tasks.add_task(
                    email_service.send_timesheet_status_notification,
                    employee_email=employee.email,
                    employee_name=employee.name,
                    project_name=project_name,
                    status="APPROVED",
                    manager_name=manager.name if manager else "Project Manager"
                )
                
                # 2. Boss FYI
                if employee.parent_id and employee.parent_id != manager_id:
                    reporting_manager = db.query(User).get(employee.parent_id)
                    if reporting_manager:
                        background_tasks.add_task(
                            email_service.send_boss_approval_fyi,
                            boss_email=reporting_manager.email,
                            boss_name=reporting_manager.name,
                            employee_name=employee.name,
                            project_name=project_name,
                            manager_name=manager.name if manager else "Project Manager",
                            entry_details={"work_date": str(entry.work_date), "hours": float(entry.hours)}
                        )
        except Exception as e:
            print(f"Failed to send bulk approval notification for entry {entry.id}: {e}")
    
    db.commit()
    
    # Optional: Send a summary confirmation to the manager
    if manager and count > 0:
        try:
            background_tasks.add_task(
                email_service.send_general_notification_email,
                email=manager.email,
                name=manager.name,
                title="Bulk Approval Confirmation",
                message=f"You have successfully approved {count} pending time entries via the magic link bulk action."
            )
        except: pass

    return HTMLResponse(content=f"{BASE_STYLE}<div class='card'><div class='icon success'>✨</div><h1>Bulk Approval Successful</h1><p>Successfully approved <b>{count}</b> time entries for your projects.</p><a href='{settings.FRONTEND_URL}' class='btn'>Back to Portal</a></div>")


@router.post("/email-log")
async def email_log_entry(request: Request, db: Session = Depends(get_db)):
    auth_header = request.headers.get("Authorization")
    if auth_header != f"Bearer {settings.SERVICE_SECRET}":
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        data = await request.json()
        email = data.get("email")
        project_name = data.get("project")
        hours = float(data.get("hours", 0))
        notes = data.get("notes", "Submitted via Email")
        
        user = db.query(User).filter(User.email.ilike(email)).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        project = db.query(Project).filter(Project.name.ilike(f"%{project_name}%")).filter(Project.deleted_at == None).first()
        
        date_str = data.get("date")
        work_date = datetime.utcnow().date()
        
        if date_str:
            try:
                work_date = datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD")
        
        # Enforce date window
        today = datetime.utcnow().date()
        diff = (today - work_date).days
        if diff < 0:
            raise HTTPException(status_code=400, detail="Cannot log time for future dates.")
        if diff > 7:
            raise HTTPException(status_code=400, detail="Cannot log time older than 7 days via email.")

        entry = TimeEntry(
            user_id=user.id,
            project_id=project.id if project else None,
            activity_type=None if project else "IDLE_TIME",
            work_date=work_date,
            hours=hours,
            notes=notes,
            status="PENDING"
        )
        db.add(entry)
        db.commit()
        db.refresh(entry)
        
        from app.services.email_service import email_service
        await email_service.send_email_log_confirmation(
            email=user.email,
            name=user.name,
            entry_details={
                "project": project.name if project else "General Activity", 
                "hours": hours, 
                "notes": notes
            }
        )
        
        return {"status": "success", "entry_id": entry.id}
    except Exception as e:
        print(f"Error in email-log: {e}")
        raise HTTPException(status_code=500, detail=str(e))
