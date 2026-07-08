from fastapi import APIRouter, Depends, HTTPException, status, Header
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.core.database import get_db
from app.models.models import User, Project, TimeEntry, Role, UserRole, Notification, TokenBlacklist, ProjectManager
from app.services.email_service import email_service
from datetime import datetime, timedelta
import os

router = APIRouter()

# Simple secret to prevent unauthorized execution from the public internet
CRON_SECRET = os.getenv("CRON_SECRET", "super-secret-cron-key-12345")

async def verify_cron_auth(authorization: str):
    if authorization != f"Bearer {CRON_SECRET}":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid cron secret")

@router.post("/weekly-reminders")
async def send_weekly_reminders(
    authorization: str = Header(None),
    db: Session = Depends(get_db)
):
    await verify_cron_auth(authorization)
    
    # Query all users who manage projects that contain pending timesheets
    managers = db.query(User).join(UserRole).join(Role).filter(
        Role.name.in_(["Admin", "Manager"]),
        User.status == True
    ).distinct().all()
    
    results = []
    today = datetime.now()
    week_start = (today - timedelta(days=7)).strftime('%Y-%m-%d')
    week_end = today.strftime('%Y-%m-%d')

    for manager in managers:
        # Get pending entries for projects this manager manages
        pending = db.query(TimeEntry).join(ProjectManager, ProjectManager.project_id == TimeEntry.project_id).filter(
            ProjectManager.user_id == manager.id,
            TimeEntry.status == 'PENDING'
        ).all()
        
        if pending:
            try:
                # Build a list of entry dicts for the email template
                entry_list = []
                for e in pending:
                    user = db.query(User).filter(User.id == e.user_id).first()
                    entry_list.append({
                        "id": e.id,
                        "user_name": user.name if user else "Unknown",
                        "project_name": e.project.name,
                        "work_date": str(e.work_date),
                        "hours": float(e.hours)
                    })

                await email_service.send_weekly_report(
                    manager_email=manager.email,
                    manager_name=manager.name,
                    manager_id=manager.id,
                    pending_entries=entry_list,
                    week_start=week_start,
                    week_end=week_end
                )
                results.append({"manager": manager.email, "count": len(pending), "status": "sent"})
            except Exception as e:
                results.append({"manager": manager.email, "count": len(pending), "status": "failed", "error": str(e)})
                
    return {"status": "success", "processed": len(results), "details": results}

@router.post("/daily-submission-reminders")
async def send_daily_reminders(
    authorization: str = Header(None),
    db: Session = Depends(get_db)
):
    """Notify employees who haven't logged time for today."""
    await verify_cron_auth(authorization)
    
    today_date = datetime.now().date()
    # Find all users who are active and haven't entered time today
    # Note: excluding Admins from daily reminders as they might not have assigned projects
    subquery = db.query(TimeEntry.user_id).filter(TimeEntry.work_date == today_date).subquery()
    users_to_remind = db.query(User).filter(
        User.status == True,
        ~User.id.in_(subquery)
    ).all()
    
    results = []
    for user in users_to_remind:
        try:
            await email_service.send_daily_submission_reminder(
                email=user.email,
                name=user.name,
                user_id=user.id
            )
            results.append({"user": user.email, "status": "sent"})
        except Exception as e:
            results.append({"user": user.email, "status": "failed", "error": str(e)})
            
    return {"status": "success", "reminders_sent": len(results), "details": results}

@router.post("/cleanup")
async def run_data_cleanup(
    authorization: str = Header(None),
    db: Session = Depends(get_db)
):
    """Execute retention policy cleanup (30 days for users/projects, 6 months for time entries)."""
    await verify_cron_auth(authorization)
    
    now = datetime.utcnow()
    retention_date = now - timedelta(days=30)
    entries_purge_date = now.date() - timedelta(days=180) # ~6 months
    
    # 1. Permanent Delete: Users marked as deleted > 30 days ago
    deleted_users = db.query(User).filter(User.deleted_at < retention_date).all()
    user_count = 0
    for user in deleted_users:
        # Cascade manual cleanup for referential integrity
        db.query(UserRole).filter(UserRole.user_id == user.id).delete()
        db.query(TimeEntry).filter(TimeEntry.user_id == user.id).delete()
        # Handle subordinates
        db.query(User).filter(User.parent_id == user.id).update({"parent_id": None})
        db.delete(user)
        user_count += 1
    
    # 2. Permanent Delete: Projects marked as deleted > 30 days ago
    deleted_projects = db.query(Project).filter(Project.deleted_at < retention_date).all()
    project_count = 0
    for proj in deleted_projects:
        db.query(TimeEntry).filter(TimeEntry.project_id == proj.id).delete()
        db.delete(proj)
        project_count += 1
        
    # 3. Purge old time entries (6-month rule)
    purged_entries = db.query(TimeEntry).filter(TimeEntry.work_date < entries_purge_date).delete()

    # 4. Purge old notifications (7-day rule)
    notification_purge_date = now - timedelta(days=7)
    purged_notifications = db.query(Notification).filter(Notification.created_at < notification_purge_date).delete()

    # 5. Purge expired token blacklist rows ? tokens past their expiry can't be used anyway
    purged_tokens = db.query(TokenBlacklist).filter(TokenBlacklist.expires_at < now).delete()
    
    db.commit()
    
    return {
        "status": "success",
        "deleted_users": user_count,
        "deleted_projects": project_count,
        "purged_time_entries": purged_entries,
        "purged_notifications": purged_notifications,
        "purged_blacklisted_tokens": purged_tokens
    }

@router.post("/finalize-week")
async def finalize_previous_week(
    authorization: str = Header(None),
    db: Session = Depends(get_db)
):
    """Scan for missed entries in the previous week and auto-fill as Idle Time."""
    await verify_cron_auth(authorization)
    
    today = datetime.now().date()
    # Last Monday
    last_monday = today - timedelta(days=today.weekday() + 7)
    # Last Friday
    last_friday = last_monday + timedelta(days=4)
    
    active_users = db.query(User).filter(User.status == True).all()
    created_count = 0
    
    for user in active_users:
        current_day = last_monday
        while current_day <= last_friday:
            # Check if user has ANY entry for this day
            exists = db.query(TimeEntry).filter(
                TimeEntry.user_id == user.id,
                TimeEntry.work_date == current_day
            ).first()
            
            if not exists:
                # Create a 0h Idle Time entry
                idle_entry = TimeEntry(
                    user_id=user.id,
                    project_id=None,
                    activity_type="IDLE_TIME",
                    work_date=current_day,
                    hours=0,
                    notes="Auto-generated due to missed submission",
                    status="APPROVED" # Auto-approved as it's idle time
                )
                db.add(idle_entry)
                created_count += 1
            
            current_day += timedelta(days=1)
            
    db.commit()
    
    return {
        "status": "success",
        "start_date": str(last_monday),
        "end_date": str(last_friday),
        "auto_entries_created": created_count
    }
