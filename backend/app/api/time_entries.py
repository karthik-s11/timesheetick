from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status, Query, BackgroundTasks, File, UploadFile
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_, or_
from app.core.database import get_db
from app.api.auth import get_current_user
from app.models.models import User, Project, ProjectMember, TimeEntry, Notification
from app.schemas.schemas import (
    TimeEntryCreate,
    TimeEntryUpdate,
    TimeEntryApproval,
    TimeEntryRejection,
    TimeEntryResubmit,
    TimeEntryBulkApproval,
    TimeEntryBulkRejection,
    TimeEntryCommentCreate,
)
import math
from app.services.email_service import email_service
from app.services.notification_service import create_notification
from app.models.models import ProjectManager, TimeEntryComment
from app.core.time_entry_activities import (
    SPECIAL_ACTIVITY_LABELS,
    normalize_activity_type,
    format_activity_label,
)

router = APIRouter()

from app.api.auth import check_admin, check_manager, check_admin_or_manager


def is_entry_locked(work_date: date, current_user: User) -> bool:
    """Check if a date is locked (Only current week is open for non-admins). Version: Timezone Aware."""
    if check_admin(current_user):
        return False
        
    # Get user's timezone or default to Kolkata
    tz_name = getattr(current_user, "timezone", "Asia/Kolkata") or "Asia/Kolkata"
    try:
        user_tz = ZoneInfo(tz_name)
    except Exception:
        user_tz = ZoneInfo("Asia/Kolkata")

    # Get "today" in the user's timezone
    now_in_tz = datetime.now(user_tz)
    today_in_tz = now_in_tz.date()
    
    # Get Monday of the current calendar week in user's timezone
    monday_in_tz = today_in_tz - timedelta(days=today_in_tz.weekday())
    
    # Policy: 
    # 1. Past weeks are locked for non-admins.
    if work_date < monday_in_tz:
        return True
        
    # 2. Future dates are locked for non-admins.
    if work_date > today_in_tz:
        return True
        
    return False


def can_user_approve_entry(entry: TimeEntry, user: User, db: Session) -> bool:
    """Determine if a user can approve a specific entry based on roles and timing."""
    if check_admin(user):
        return True
    
    # Project Managers can approve time logged to their projects
    is_pm = False
    if entry.project_id:
        # Check junction table
        is_pm_junction = db.query(ProjectManager).filter(
            ProjectManager.project_id == entry.project_id,
            ProjectManager.user_id == user.id
        ).first() is not None
        
        # Check primary manager
        project = db.query(Project).get(entry.project_id)
        is_primary_mgr = project and project.manager_id == user.id
        
        is_pm = is_pm_junction or is_primary_mgr
    
    # Reporting Managers can approve their team's entries
    employee = db.query(User).filter(User.id == entry.user_id).first()
    is_report_manager = employee and employee.parent_id == user.id
    
    if not (is_pm or is_report_manager):
        return False
        
    # Deadlines for Managers (Monday EOD after work week)
    # MUST be based on Employee's timezone
    emp_tz_name = employee.timezone if employee else "Asia/Kolkata"
    try:
        emp_tz = ZoneInfo(emp_tz_name)
    except:
        emp_tz = ZoneInfo("Asia/Kolkata")
        
    # Sunday is the 6th day (Monday=0)
    sunday = entry.work_date + timedelta(days=(6 - entry.work_date.weekday()))
    monday_deadline_date = sunday + timedelta(days=1)
    
    from datetime import timezone
    expiry_dt_local = datetime.combine(monday_deadline_date, datetime.max.time())
    expiry_dt_aware = expiry_dt_local.replace(tzinfo=emp_tz)
    
    if datetime.now(timezone.utc) > expiry_dt_aware:
        return False
        
    return True


def get_entry_label(entry: TimeEntry, db: Session) -> tuple[Optional[int], str, Optional[str]]:
    activity_type = entry.activity_type.strip().upper().replace(" ", "_") if entry.activity_type else None
    if activity_type:
        return None, format_activity_label(activity_type), activity_type

    project = db.query(Project).filter(Project.id == entry.project_id).first()
    return entry.project_id, project.name if project else "Unknown", None


def get_activity_approvers(entry: TimeEntry, db: Session) -> List[User]:
    """
    Finds ONLY the managers authorized to Approve/Reject this entry.
    - Project Entry: All Project Managers.
    - Activity Entry: Only the Reporting Manager (Employee's Boss).
    """
    approvers_ids = set()

    if entry.project_id:
        # 1. Project Entry -> Only Project Managers can approve
        pm_junctions = db.query(ProjectManager).filter(ProjectManager.project_id == entry.project_id).all()
        for pm in pm_junctions:
            approvers_ids.add(pm.user_id)

        project = db.query(Project).get(entry.project_id)
        if project and project.manager_id:
            approvers_ids.add(project.manager_id)
    else:
        # 2. Activity Entry (Idle, Training, etc.) -> Only Reporting Manager can approve
        owner = db.query(User).get(entry.user_id)
        if owner and owner.parent_id:
            approvers_ids.add(owner.parent_id)

    if not approvers_ids:
        return []

    return db.query(User).filter(User.id.in_(list(approvers_ids))).all()


def build_entry_response(entry: TimeEntry, db: Session,
                         users_cache: dict = None,
                         projects_cache: dict = None,
                         current_user: User = None) -> dict:
    """Build a single entry response. Pass caches for bulk use to avoid N+1."""
    
    def get_user(uid):
        if uid is None:
            return None
        if users_cache is not None:
            return users_cache.get(uid)
        return db.query(User).filter(User.id == uid).first()

    def get_project(pid):
        if pid is None:
            return None
        if projects_cache is not None:
            return projects_cache.get(pid)
        return db.query(Project).filter(Project.id == pid).first()

    user = entry.user if getattr(entry, 'user', None) is not None else get_user(entry.user_id)
    approver = entry.approved_by if getattr(entry, 'approved_by', None) is not None else (get_user(entry.approved_by_id) if entry.approved_by_id else None)

    # Resolve project/activity label
    activity_type = entry.activity_type.strip().upper().replace(" ", "_") if entry.activity_type else None
    if activity_type:
        project_id_out, project_name_out = None, format_activity_label(activity_type)
    else:
        proj = entry.project if getattr(entry, 'project', None) is not None else get_project(entry.project_id)
        project_id_out = entry.project_id
        project_name_out = proj.name if proj else "Unknown"

    comments_list = []
    if hasattr(entry, 'comments') and entry.comments:
        for c in sorted(entry.comments, key=lambda x: x.created_at):
            c_user = get_user(c.user_id)
            comments_list.append({
                "id": c.id,
                "time_entry_id": c.time_entry_id,
                "user_id": c.user_id,
                "user_name": c_user.name if c_user else "Unknown",
                "comment": c.comment,
                "created_at": c.created_at.isoformat()
            })
    
    # Permission flag for UI
    can_approve = False
    if current_user and entry.status == "PENDING":
        can_approve = can_user_approve_entry(entry, current_user, db)

    return {
        "id": entry.id,
        "user_id": entry.user_id,
        "user_name": user.name if user else "Unknown",
        "project_id": project_id_out,
        "project_name": project_name_out,
        "activity_type": activity_type,
        "work_date": entry.work_date.isoformat(),
        "hours": float(entry.hours),
        "notes": entry.notes,
        "status": entry.status,
        "approved_by_id": entry.approved_by_id,
        "approved_by_name": approver.name if approver else None,
        "approval_date": entry.approval_date.isoformat() if entry.approval_date else None,
        "rejection_reason": entry.rejection_reason,
        "resubmission_notes": entry.resubmission_notes,
        "late_entry_reason": entry.late_entry_reason,
        "created_at": entry.created_at.isoformat(),
        "comments": comments_list,
        "can_approve": can_approve
    }


def build_entries_bulk(entries: list, db: Session, current_user: User = None) -> list:
    """Build responses for a list of entries with minimal DB queries."""
    if not entries:
        return []

    # Collect all IDs we need
    user_ids = set()
    project_ids = set()
    for e in entries:
        user_ids.add(e.user_id)
        if e.approved_by_id:
            user_ids.add(e.approved_by_id)
        if e.project_id:
            project_ids.add(e.project_id)
        if hasattr(e, 'comments') and e.comments:
            for c in e.comments:
                user_ids.add(c.user_id)

    # Batch fetch users and projects
    users_cache = {}
    if user_ids:
        users = db.query(User).filter(User.id.in_(user_ids)).all()
        users_cache = {u.id: u for u in users}

    projects_cache = {}
    if project_ids:
        projects = db.query(Project).filter(Project.id.in_(project_ids)).all()
        projects_cache = {p.id: p for p in projects}

    return [build_entry_response(e, db, users_cache, projects_cache, current_user) for e in entries]


@router.get("")
async def list_time_entries(
    page: int = Query(1, ge=1),
    size: int = Query(100, ge=1, le=100),
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    project_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(TimeEntry)
    
    # Non-admin users can see their own entries. Managers can ALSO see their team's entries.
    if not check_admin(current_user):
        allowed_user_ids = [current_user.id]
        if check_manager(current_user):
            team_member_ids = db.query(User.id).filter(User.parent_id == current_user.id).all()
            allowed_user_ids.extend([m[0] for m in team_member_ids])
        
        from sqlalchemy import or_
        query = query.filter(TimeEntry.user_id.in_(allowed_user_ids))
        
        # Security: Only see own drafts. Team members' drafts are hidden from managers.
        query = query.filter(
            or_(
                TimeEntry.user_id == current_user.id,
                TimeEntry.status != "DRAFT"
            )
        )
    
    if start_date:
        query = query.filter(TimeEntry.work_date >= start_date)
    if end_date:
        query = query.filter(TimeEntry.work_date <= end_date)
    if project_id:
        query = query.filter(TimeEntry.project_id == project_id)
    if status_filter:
        query = query.filter(TimeEntry.status == status_filter)
    
    if search:
        search_f = f"%{search}%"
        # We join User and Project for searching
        query = query.join(User, TimeEntry.user_id == User.id).outerjoin(Project, TimeEntry.project_id == Project.id)
        query = query.filter(or_(
            User.name.ilike(search_f),
            Project.name.ilike(search_f),
            TimeEntry.notes.ilike(search_f)
        ))
    
    total = query.count()
    entries = (
        query.options(
            joinedload(TimeEntry.user),
            joinedload(TimeEntry.project),
            joinedload(TimeEntry.approved_by),
            joinedload(TimeEntry.comments).joinedload(TimeEntryComment.user)
        )
        .order_by(TimeEntry.work_date.desc())
        .offset((page - 1) * size)
        .limit(size)
        .all()
    )
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "Time entries retrieved successfully",
        "data": {
            "entries": build_entries_bulk(entries, db),
            "total": total,
            "page": page,
            "size": size
        },
        "errors": []
    }


@router.post("")
async def create_time_entry(
    request: TimeEntryCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    target_user_id = current_user.id
    if request.user_id and request.user_id != current_user.id:
        if not check_admin(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only admins can create time entries for other users"
            )
        target_user_id = request.user_id

    normalized_activity_type = normalize_activity_type(request.activity_type)
    if not request.project_id and not normalized_activity_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either project_id or activity_type is required"
        )
    if request.project_id and normalized_activity_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide either project_id or activity_type, not both"
        )
    # Holiday/PTO must not include hours or notes
    if normalized_activity_type == 'HOLIDAY':
        if request.hours is not None and request.hours > 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Holiday / PTO entries must not include hours."
            )
        if request.notes and request.notes.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Holiday / PTO entries must not include activity notes."
            )
    # Hours required for everything else
    if normalized_activity_type != 'HOLIDAY' and request.hours is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Hours are required for non-Holiday entries"
        )

    if request.project_id:
        member = db.query(ProjectMember).filter(
            ProjectMember.project_id == request.project_id,
            ProjectMember.user_id == target_user_id
        ).first()

        is_manager = db.query(ProjectManager).filter(
            ProjectManager.project_id == request.project_id,
            ProjectManager.user_id == target_user_id
        ).first()
        
        if not member and not is_manager and not check_admin(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not assigned to this project (as a member or manager)"
            )
            
    # Check locking policy
    if is_entry_locked(request.work_date, current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This date is locked. Timesheets must be submitted within the current week."
        )
    
    # Policy allowed multiple entries for same project/date
    
    is_admin_creation = (target_user_id != current_user.id) and check_admin(current_user)
    
    # Use request status if provided (DRAFT), otherwise default to PENDING (or APPROVED for admins)
    status_val = request.status if (hasattr(request, 'status') and request.status) else ("APPROVED" if is_admin_creation else "PENDING")
    
    approved_by_id = current_user.id if is_admin_creation else None
    approval_date = datetime.utcnow() if is_admin_creation else None

    # For Holiday/PTO: hours default to 0, notes not required
    entry_hours = request.hours if request.hours is not None else (Decimal('0') if normalized_activity_type == 'HOLIDAY' else None)
    entry_notes = request.notes or ('Holiday / PTO' if normalized_activity_type == 'HOLIDAY' else None)

    entry = TimeEntry(
        user_id=target_user_id,
        project_id=request.project_id,
        activity_type=normalized_activity_type,
        work_date=request.work_date,
        hours=entry_hours,
        notes=entry_notes,
        late_entry_reason=request.late_entry_reason,
        status=status_val,
        approved_by_id=approved_by_id,
        approval_date=approval_date
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)

    # Submission Alert natively split between project manager and reporting manager
    # ONLY send notifications if NOT a draft
    if status_val == "PENDING":
        # 1. Determine Approvers (Those who get Approve/Reject buttons)
        approvers = get_activity_approvers(entry, db)
        
        # 2. Determine FYI Recipients (Those who just need to know)
        owner = db.query(User).get(target_user_id)
        reporting_manager = db.query(User).get(owner.parent_id) if owner and owner.parent_id else None
        
        # If it's a project entry and the reporting manager isn't an approver, they get an FYI
        send_fyi_to_boss = (entry.project_id is not None) and (reporting_manager is not None) and (reporting_manager.id not in [a.id for a in approvers])
        
        emp_name = owner.name if owner else current_user.name
        emp_email = owner.email if owner else current_user.email
        proj_name_label = build_entry_response(entry, db)["project_name"]
        
        import asyncio

        # A. Send receipt to employee
        try:
            background_tasks.add_task(
                email_service.send_timesheet_submission_receipt,
                employee_email=emp_email,
                employee_name=emp_name,
                project_name=proj_name_label,
                total_hours=float(entry.hours),
                notes=entry.notes,
                work_date=entry.work_date
            )
        except Exception as e:
            print(f"Failed to send employee receipt email: {e}")

        # B. Send Action Requests (with Approve/Reject links) to Approvers
        for approver in approvers:
            try:
                background_tasks.add_task(
                    email_service.send_timesheet_submission_notification,
                    manager_email=approver.email,
                    manager_name=approver.name,
                    employee_name=emp_name,
                    project_name=proj_name_label,
                    total_hours=float(entry.hours),
                    entry_id=entry.id,
                    notes=entry.notes,
                    manager_id=approver.id,
                    work_date=entry.work_date,
                    emp_timezone=owner.timezone if owner else current_user.timezone,
                    is_activity=(entry.project_id is None)
                )
            except Exception as e:
                print(f"Failed to send submission email: {e}")
                
        # C. Send FYI Receipt (No buttons) to Reporting Manager if applicable
        if send_fyi_to_boss:
            try:
                background_tasks.add_task(
                    email_service.send_boss_fyi_receipt,
                    boss_email=reporting_manager.email,
                    boss_name=reporting_manager.name,
                    employee_name=emp_name,
                    project_name=proj_name_label,
                    total_hours=float(entry.hours),
                    notes=entry.notes,
                    work_date=entry.work_date
                )
                background_tasks.add_task(
                    email_service.send_timesheet_submission_receipt,
                    employee_email=reporting_manager.email,
                    employee_name=reporting_manager.name,
                    project_name=proj_name_label,
                    total_hours=float(entry.hours),
                    notes=f"(FYI: Submitted by {emp_name}) " + (entry.notes or ""),
                    work_date=entry.work_date
                )
            except Exception as e:
                print(f"Failed to send FYI email to reporting manager: {e}")

    
    return {
        "status": "success",
        "statusCode": 201,
        "message": "Time entry created successfully",
        "data": build_entry_response(entry, db),
        "errors": []
    }


@router.get("/{entry_id}")
async def get_time_entry(
    entry_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    entry = db.query(TimeEntry).filter(TimeEntry.id == entry_id).first()
    if not entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Time entry not found"
        )
    
    # Check access
    if entry.user_id != current_user.id and not check_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "Time entry retrieved successfully",
        "data": build_entry_response(entry, db),
        "errors": []
    }


@router.put("/{entry_id}")
async def update_time_entry(
    entry_id: int,
    request: TimeEntryUpdate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        entry = db.query(TimeEntry).filter(TimeEntry.id == entry_id).first()
        if entry:
            previous_status = entry.status
        if not entry:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Time entry not found"
            )
        
        # Owners can update their own entries; admins can update any entry.
        if entry.user_id != current_user.id and not check_admin(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied"
            )
        
        # Allow updating DRAFT, PENDING and REJECTED entries
        if entry.status not in ["DRAFT", "PENDING", "REJECTED"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot modify approved entries. Only draft, pending or rejected entries can be edited."
            )
            
        # Check locking policy
        if is_entry_locked(entry.work_date, current_user):
             raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot edit locked historical entries."
            )
        
        # If updating a rejected entry, prepare for resubmission
        is_resubmitting = entry.status == "REJECTED"
        
        # Validate hours if provided
        if request.hours is not None:
            try:
                hours_decimal = request.hours if isinstance(request.hours, type(1.0)) or hasattr(request.hours, '__float__') else float(request.hours)
                if hours_decimal < 0 or hours_decimal > 24:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Hours must be between 0 and 24"
                    )
            except (ValueError, TypeError) as e:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid hours value: {str(e)}"
                )
        
        if request.project_id is not None or request.activity_type is not None:
            normalized_activity_type = normalize_activity_type(request.activity_type)
            if request.project_id and normalized_activity_type:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Provide either project_id or activity_type, not both"
                )

            if request.project_id is None and normalized_activity_type is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Either project_id or activity_type is required"
                )

        if request.project_id is not None:
            # Verify project exists
            project = db.query(Project).filter(Project.id == request.project_id).first()
            if not project:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid project ID"
                )

            if not check_admin(current_user):
                member = db.query(ProjectMember).filter(
                    ProjectMember.project_id == request.project_id,
                    ProjectMember.user_id == entry.user_id
                ).first()
                
                is_manager = db.query(ProjectManager).filter(
                    ProjectManager.project_id == request.project_id,
                    ProjectManager.user_id == entry.user_id
                ).first()

                if not member and not is_manager:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="You are not assigned to this project (as a member or manager)"
                    )
            entry.project_id = request.project_id
            entry.activity_type = None
        elif request.activity_type is not None:
            entry.project_id = None
            entry.activity_type = normalize_activity_type(request.activity_type)
        
        if request.work_date is not None:
            entry.work_date = request.work_date
        if request.hours is not None:
            entry.hours = request.hours
        if request.notes is not None:
            entry.notes = request.notes
        if hasattr(request, 'status') and request.status is not None:
            entry.status = request.status
        if request.late_entry_reason is not None:
            entry.late_entry_reason = request.late_entry_reason
        
        # If this is a resubmission, reset status to PENDING
        if is_resubmitting and entry.status != "DRAFT":
            entry.status = "PENDING"
            entry.rejection_reason = None
            entry.approved_by_id = None
            entry.approval_date = None
        
        # Track if we need to send notifications (Promotion from DRAFT to PENDING)
        should_notify = (previous_status == "DRAFT" and entry.status == "PENDING")
        
        db.add(entry)
        db.commit()
        db.refresh(entry)

        if should_notify:
            # Re-use logic from create_time_entry to send notifications
            status_val = entry.status
            target_user_id = entry.user_id
            
            # 1. Determine Approvers
            approvers = get_activity_approvers(entry, db)
            
            # 2. Determine FYI Recipients
            owner = db.query(User).get(target_user_id)
            reporting_manager = db.query(User).get(owner.parent_id) if owner and owner.parent_id else None
            
            send_fyi_to_boss = (
                entry.project_id is not None
                and reporting_manager is not None
                and reporting_manager.id not in [a.id for a in approvers]
            )
            
            emp_name = owner.name if owner else current_user.name
            emp_email = owner.email if owner else current_user.email
            proj_name_label = build_entry_response(entry, db)["project_name"]
            
            # A. Send receipt to employee
            background_tasks.add_task(
                email_service.send_timesheet_submission_receipt,
                employee_email=emp_email,
                employee_name=emp_name,
                project_name=proj_name_label,
                total_hours=float(entry.hours),
                notes=entry.notes,
                work_date=entry.work_date
            )

            # B. Send Action Requests to Approvers
            for approver in approvers:
                background_tasks.add_task(
                    email_service.send_timesheet_submission_notification,
                    manager_email=approver.email,
                    manager_name=approver.name,
                    employee_name=emp_name,
                    project_name=proj_name_label,
                    total_hours=float(entry.hours),
                    entry_id=entry.id,
                    notes=entry.notes,
                    manager_id=approver.id,
                    work_date=entry.work_date,
                    emp_timezone=owner.timezone if owner else current_user.timezone,
                    is_activity=(entry.project_id is None)
                )
                
            # C. Send FYI Receipt to Reporting Manager
            if send_fyi_to_boss:
                background_tasks.add_task(
                    email_service.send_boss_fyi_receipt,
                    boss_email=reporting_manager.email,
                    boss_name=reporting_manager.name,
                    employee_name=emp_name,
                    project_name=proj_name_label,
                    total_hours=float(entry.hours),
                    notes=entry.notes,
                    work_date=entry.work_date
                )
        
        return {
            "status": "success",
            "statusCode": 200,
            "message": "Time entry updated successfully",
            "data": build_entry_response(entry, db),
            "errors": []
        }
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        print(f"Error updating time entry: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error updating time entry: {str(e)}"
        )


@router.delete("/{entry_id}")
async def delete_time_entry(
    entry_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    entry = db.query(TimeEntry).filter(TimeEntry.id == entry_id).first()
    if not entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Time entry not found"
        )
    
    if entry.user_id != current_user.id and not check_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    if entry.status == "APPROVED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete approved entries"
        )
        
    if is_entry_locked(entry.work_date, current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot delete locked historical entries."
        )
    
    db.delete(entry)
    db.commit()
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "Time entry deleted successfully",
        "data": None,
        "errors": []
    }


@router.post("/{entry_id}/approve")
async def approve_time_entry(
    entry_id: int,
    request: TimeEntryApproval,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    entry = db.query(TimeEntry).filter(TimeEntry.id == entry_id).first()
    if not entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Time entry not found"
        )
    
    if not can_user_approve_entry(entry, current_user, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to approve this entry or the window has expired."
        )
    
    if entry.status != "PENDING":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Entry is not pending approval"
        )
    
    if request.status == "APPROVED":
        entry.status = "APPROVED"
        entry.approved_by_id = current_user.id
        entry.approval_date = datetime.utcnow()
    elif request.status == "REJECTED":
        entry.status = "REJECTED"
        entry.rejection_reason = request.rejection_reason
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid status"
        )
    
    db.commit()
    db.refresh(entry)

    # Manager Confirmation Email
    if current_user:
        try:
            employee_name = db.query(User).get(entry.user_id).name
            background_tasks.add_task(
                email_service.send_manager_action_confirmation,
                manager_email=current_user.email,
                manager_name=current_user.name,
                employee_name=employee_name,
                entry_details={"project_name": build_entry_response(entry, db)["project_name"], "work_date": str(entry.work_date), "hours": float(entry.hours)},
                status=entry.status
            )
        except Exception as e:
            print(f"Failed to send manager confirmation email: {e}")

    # Employee Status Notification
    employee = db.query(User).get(entry.user_id)
    if employee:
        try:
            background_tasks.add_task(
                email_service.send_timesheet_status_notification,
                employee_email=employee.email,
                employee_name=employee.name,
                project_name=build_entry_response(entry, db)["project_name"],
                status=entry.status,
                manager_name=current_user.name,
                rejection_reason=entry.rejection_reason
            )
        except Exception as e:
            print(f"Failed to send status notification email: {e}")
            
    # Boss FYI (Reporting Manager)
    if employee:
        try:
            notified_emails = {current_user.email, employee.email}
            if employee.parent_id:
                reporting_manager = db.query(User).get(employee.parent_id)
                # Only send FYI if the reporting manager is NOT the one who just approved/rejected
                if reporting_manager and reporting_manager.id != current_user.id:
                    if entry.status == "APPROVED":
                        background_tasks.add_task(
                            email_service.send_boss_approval_fyi,
                            boss_email=reporting_manager.email,
                            boss_name=reporting_manager.name,
                            employee_name=employee.name,
                            project_name=build_entry_response(entry, db)["project_name"],
                            manager_name=current_user.name,
                            entry_details={"work_date": str(entry.work_date), "hours": float(entry.hours)}
                        )
                    elif entry.status == "REJECTED":
                        background_tasks.add_task(
                            email_service.send_boss_rejection_fyi,
                            boss_email=reporting_manager.email,
                            boss_name=reporting_manager.name,
                            employee_name=employee.name,
                            project_name=build_entry_response(entry, db)["project_name"],
                            rejection_reason=entry.rejection_reason,
                            manager_name=current_user.name
                        )
                    notified_emails.add(reporting_manager.email)
            
            # Other Project Managers FYI
            if entry.project_id:
                project = db.query(Project).get(entry.project_id)
                if project:
                    for proj_mgr in project.managers:
                        if proj_mgr.email not in notified_emails:
                            if entry.status == "APPROVED":
                                background_tasks.add_task(
                                    email_service.send_boss_approval_fyi,
                                    boss_email=proj_mgr.email,
                                    boss_name=proj_mgr.name,
                                    employee_name=employee.name,
                                    project_name=build_entry_response(entry, db)["project_name"],
                                    manager_name=current_user.name,
                                    entry_details={"work_date": str(entry.work_date), "hours": float(entry.hours)}
                                )
                            elif entry.status == "REJECTED":
                                background_tasks.add_task(
                                    email_service.send_boss_rejection_fyi,
                                    boss_email=proj_mgr.email,
                                    boss_name=proj_mgr.name,
                                    employee_name=employee.name,
                                    project_name=build_entry_response(entry, db)["project_name"],
                                    rejection_reason=entry.rejection_reason,
                                    manager_name=current_user.name
                                )
                            notified_emails.add(proj_mgr.email)
        except Exception as e:
            print(f"Failed to send boss/manager FYI email: {e}")
    
    # Centralized Notification with Email
    user = db.query(User).filter(User.id == entry.user_id).first()
    if user:
        ctitle = "Time Entry Approved" if entry.status == "APPROVED" else "Time Entry Rejected"
        cmsg = f"Your time entry for {entry.work_date} has been {entry.status.lower()} by {current_user.name}."
        if entry.rejection_reason:
            cmsg += f" Reason: {entry.rejection_reason}"
            
        await create_notification(
            db=db,
            user_id=user.id,
            title=ctitle,
            message=cmsg,
            type=entry.status,
            link=f"/timesheets?entry_id={entry.id}"
        )

    return {
        "status": "success",
        "statusCode": 200,
        "message": f"Time entry {entry.status.lower()}",
        "data": build_entry_response(entry, db),
        "errors": []
    }


@router.post("/{entry_id}/reject")
async def reject_time_entry(
    entry_id: int,
    request: TimeEntryRejection,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    entry = db.query(TimeEntry).filter(TimeEntry.id == entry_id).first()
    if not entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Time entry not found"
        )
    
    if not can_user_approve_entry(entry, current_user, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to reject this entry or the window has expired."
        )
    
    if entry.status != "PENDING":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Entry is not pending approval"
        )
    
    entry.status = "REJECTED"
    entry.rejection_reason = request.rejection_reason
    entry.approved_by_id = current_user.id
    entry.approval_date = datetime.utcnow()
    
    db.commit()
    db.refresh(entry)

    # Manager Confirmation Email
    try:
        employee_name = db.query(User).get(entry.user_id).name
        background_tasks.add_task(
            email_service.send_manager_action_confirmation,
            manager_email=current_user.email,
            manager_name=current_user.name,
            employee_name=employee_name,
            entry_details={"project_name": build_entry_response(entry, db)["project_name"], "work_date": str(entry.work_date), "hours": float(entry.hours)},
            status=entry.status
        )
        
        # Notify Reporting Manager and other Project Managers of Rejection (FYI)
        owner = db.query(User).get(entry.user_id)
        if owner:
            notified_emails = {current_user.email, owner.email}
            if owner.parent_id:
                reporting_manager = db.query(User).get(owner.parent_id)
                if reporting_manager and reporting_manager.id != current_user.id:
                    background_tasks.add_task(
                        email_service.send_boss_rejection_fyi,
                        boss_email=reporting_manager.email,
                        boss_name=reporting_manager.name,
                        employee_name=owner.name,
                        project_name=build_entry_response(entry, db)["project_name"],
                        rejection_reason=entry.rejection_reason,
                        manager_name=current_user.name
                    )
                    notified_emails.add(reporting_manager.email)
            
            if entry.project_id:
                project = db.query(Project).get(entry.project_id)
                if project:
                    for proj_mgr in project.managers:
                        if proj_mgr.email not in notified_emails:
                            background_tasks.add_task(
                                email_service.send_boss_rejection_fyi,
                                boss_email=proj_mgr.email,
                                boss_name=proj_mgr.name,
                                employee_name=owner.name,
                                project_name=build_entry_response(entry, db)["project_name"],
                                rejection_reason=entry.rejection_reason,
                                manager_name=current_user.name
                            )
                            notified_emails.add(proj_mgr.email)
    except Exception as e:
        print(f"Failed to send manager confirmation email: {e}")

    # Employee Status Notification
    employee = db.query(User).get(entry.user_id)
    if employee:
        try:
            background_tasks.add_task(
                email_service.send_timesheet_status_notification,
                employee_email=employee.email,
                employee_name=employee.name,
                project_name=build_entry_response(entry, db)["project_name"],
                status=entry.status,
                manager_name=current_user.name,
                rejection_reason=entry.rejection_reason
            )
        except Exception as e:
            print(f"Failed to send status notification email: {e}")
    
    # In-App Notification
    await create_notification(
        db=db,
        user_id=entry.user_id,
        title="Time Entry Rejected",
        message=f"Your time entry for {entry.work_date} has been rejected by {current_user.name}. Reason: {request.rejection_reason}",
        type="REJECTED",
        link=f"/timesheets?entry_id={entry.id}"
    )

    return {
        "status": "success",
        "statusCode": 200,
        "message": "Time entry rejected successfully",
        "data": build_entry_response(entry, db),
        "errors": []
    }


@router.post("/{entry_id}/resubmit")
async def resubmit_time_entry(
    entry_id: int,
    request: TimeEntryResubmit,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    entry = db.query(TimeEntry).filter(TimeEntry.id == entry_id).first()
    if not entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Time entry not found"
        )
    
    if entry.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    if entry.status != "REJECTED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only rejected entries can be resubmitted"
        )
    
    entry.status = "PENDING"
    entry.rejection_reason = None
    entry.approved_by_id = None
    entry.approval_date = None
    
    if request.hours is not None:
        entry.hours = request.hours
    if request.notes is not None:
        entry.notes = request.notes
    if request.resubmission_notes is not None:
        entry.resubmission_notes = request.resubmission_notes
    
    db.commit()
    db.refresh(entry)
    
    # Project Manager Resubmission Alert
    approver = get_activity_approvers(entry, db) # This returns a list
    emp_name = current_user.name
    proj_name_label = build_entry_response(entry, db)["project_name"]
    
    # 1. Send receipt to employee
    try:
        background_tasks.add_task(
            email_service.send_timesheet_submission_receipt,
            employee_email=current_user.email,
            employee_name=emp_name,
            project_name=proj_name_label,
            total_hours=float(entry.hours),
            notes=entry.resubmission_notes,
            work_date=entry.work_date
        )
    except Exception as e:
        print(f"Failed to send employee resubmit receipt email: {e}")

    # 2. Send action requests
    if approver:
        for apprv in approver:
            try:
                background_tasks.add_task(
                    email_service.send_timesheet_submission_notification,
                    manager_email=apprv.email,
                    manager_name=apprv.name,
                    employee_name=emp_name,
                    project_name=proj_name_label,
                    total_hours=float(entry.hours),
                    entry_id=entry.id,
                    notes="[RESUBMITTED] " + (entry.resubmission_notes or ""),
                    manager_id=apprv.id,
                    work_date=entry.work_date,
                    emp_timezone=current_user.timezone,
                    is_activity=(entry.project_id is None)
                )
            except Exception as e:
                print(f"Failed to send resubmission email: {e}")
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "Time entry resubmitted successfully",
        "data": build_entry_response(entry, db),
        "errors": []
    }


@router.post("/bulk-reject")
async def bulk_reject_entries(
    request: TimeEntryBulkRejection,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not check_admin(current_user) and not check_manager(current_user):
        raise HTTPException(status_code=403, detail="Manager access required")
    
    entries = db.query(TimeEntry).filter(TimeEntry.id.in_(request.entry_ids)).all()
    
    count = 0
    now = datetime.utcnow()
    for entry in entries:
        if can_user_approve_entry(entry, current_user, db) and entry.status == "PENDING":
            entry.status = "REJECTED"
            entry.rejection_reason = request.rejection_reason
            entry.approved_by_id = current_user.id
            entry.approval_date = now
            count += 1
            
            await create_notification(
                db=db,
                user_id=entry.user_id,
                title="Time Entry Rejected",
                message=f"Your time entry for {entry.work_date} has been rejected by {current_user.name} (Bulk). Reason: {request.rejection_reason}",
                type="REJECTED",
                link=f"/timesheets?entry_id={entry.id}"
            )
            # Add Email Notification
            employee = db.query(User).get(entry.user_id)
            if employee:
                background_tasks.add_task(
                    email_service.send_timesheet_status_notification,
                    employee_email=employee.email,
                    employee_name=employee.name,
                    project_name=build_entry_response(entry, db)["project_name"],
                    status=entry.status,
                    manager_name=current_user.name,
                    rejection_reason=entry.rejection_reason
                )
                
                # Boss FYI
                if employee.parent_id and employee.parent_id != current_user.id:
                    reporting_manager = db.query(User).get(employee.parent_id)
                    if reporting_manager:
                        background_tasks.add_task(
                            email_service.send_boss_rejection_fyi,
                            boss_email=reporting_manager.email,
                            boss_name=reporting_manager.name,
                            employee_name=employee.name,
                            project_name=build_entry_response(entry, db)["project_name"],
                            rejection_reason=entry.rejection_reason,
                            manager_name=current_user.name
                        )

    db.commit()
    
    return {
        "status": "success",
        "message": f"Successfully rejected {count} entries",
        "count": count
    }


@router.post("/bulk-approve")
async def bulk_approve_entries(
    request: TimeEntryBulkApproval,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not check_admin(current_user) and not check_manager(current_user):
        raise HTTPException(status_code=403, detail="Manager access required")
    
    entries = db.query(TimeEntry).filter(TimeEntry.id.in_(request.entry_ids)).all()
    
    # Permissions check
    authorized_entries = []
    for e in entries:
        if can_user_approve_entry(e, current_user, db):
            authorized_entries.append(e)

    count = 0
    now = datetime.utcnow()
    for entry in authorized_entries:
        if entry.status == "PENDING":
            entry.status = "APPROVED"
            entry.approved_by_id = current_user.id
            entry.approval_date = now
            count += 1
            
            await create_notification(
                db=db,
                user_id=entry.user_id,
                title="Time Entry Approved",
                message=f"Your time entry for {entry.work_date} has been approved by {current_user.name} in bulk.",
                type="APPROVED",
                link=f"/timesheets?entry_id={entry.id}"
            )
            # Add Email Notification
            employee = db.query(User).get(entry.user_id)
            if employee:
                background_tasks.add_task(
                    email_service.send_timesheet_status_notification,
                    employee_email=employee.email,
                    employee_name=employee.name,
                    project_name=build_entry_response(entry, db)["project_name"],
                    status=entry.status,
                    manager_name=current_user.name
                )
                
                # Boss FYI
                if employee.parent_id and employee.parent_id != current_user.id:
                    reporting_manager = db.query(User).get(employee.parent_id)
                    if reporting_manager:
                        background_tasks.add_task(
                            email_service.send_boss_approval_fyi,
                            boss_email=reporting_manager.email,
                            boss_name=reporting_manager.name,
                            employee_name=employee.name,
                            project_name=build_entry_response(entry, db)["project_name"],
                            manager_name=current_user.name,
                            entry_details={"work_date": str(entry.work_date), "hours": float(entry.hours)}
                        )

    db.commit()
    
    return {
        "status": "success",
        "message": f"Successfully approved {count} entries",
        "count": count
    }


@router.post("/bulk-approve-filtered")
async def bulk_approve_filtered(
    background_tasks: BackgroundTasks,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    project_id: Optional[int] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # This uses the same logic as list_time_entries but only for PENDING
    query = db.query(TimeEntry).filter(TimeEntry.status == "PENDING")
    
    if not check_admin(current_user):
        if not check_manager(current_user):
            raise HTTPException(status_code=403, detail="Manager access required")
            
        managed_projects = db.query(Project).filter(Project.manager_id == current_user.id).all()
        project_ids = [p.id for p in managed_projects]
        
        team_member_ids = db.query(User.id).filter(User.parent_id == current_user.id).all()
        team_member_ids = [m[0] for m in team_member_ids]

        query = query.filter(
            or_(
                TimeEntry.project_id.in_(project_ids if project_ids else [-1]),
                and_(
                    TimeEntry.activity_type.isnot(None),
                    TimeEntry.user_id.in_(team_member_ids if team_member_ids else [-1])
                )
            )
        )

    if start_date: query = query.filter(TimeEntry.work_date >= start_date)
    if end_date: query = query.filter(TimeEntry.work_date <= end_date)
    if project_id: query = query.filter(TimeEntry.project_id == project_id)
    if search:
        search_f = f"%{search}%"
        query = query.join(User, TimeEntry.user_id == User.id).outerjoin(Project, TimeEntry.project_id == Project.id)
        query = query.filter(or_(
            User.name.ilike(search_f),
            Project.name.ilike(search_f),
            TimeEntry.notes.ilike(search_f)
        ))

    entries_to_approve = query.all()
    count = 0
    now = datetime.utcnow()
    for entry in entries_to_approve:
        if can_user_approve_entry(entry, current_user, db):
            entry.status = "APPROVED"
            entry.approved_by_id = current_user.id
            entry.approval_date = now
            count += 1
            
            # Email Notification
            employee = db.query(User).get(entry.user_id)
            if employee:
                background_tasks.add_task(
                    email_service.send_timesheet_status_notification,
                    employee_email=employee.email,
                    employee_name=employee.name,
                    project_name=build_entry_response(entry, db)["project_name"],
                    status=entry.status,
                    manager_name=current_user.name
                )
                
                # Boss FYI
                if employee.parent_id and employee.parent_id != current_user.id:
                    reporting_manager = db.query(User).get(employee.parent_id)
                    if reporting_manager:
                        background_tasks.add_task(
                            email_service.send_boss_approval_fyi,
                            boss_email=reporting_manager.email,
                            boss_name=reporting_manager.name,
                            employee_name=employee.name,
                            project_name=build_entry_response(entry, db)["project_name"],
                            manager_name=current_user.name,
                            entry_details={"work_date": str(entry.work_date), "hours": float(entry.hours)}
                        )
    db.commit()
    return {"status": "success", "message": f"Approved {count} entries matching filters", "count": count}


@router.get("/pending/approvals")
async def get_pending_approvals(
    entry_status: str = Query("PENDING", alias="status"),
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get entries based on status for projects managed by current user."""
    if not check_admin(current_user) and not check_manager(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Manager access required"
        )
    
    # Filter by status (unless 'ALL' is requested)
    status_filter = [entry_status] if entry_status != "ALL" else ["PENDING", "APPROVED", "REJECTED"]
    
    query = db.query(TimeEntry).filter(TimeEntry.status.in_(status_filter))
    
    # Pre-fetch managed project IDs and team IDs once (used for both filtering and can_approve)
    managed_project_ids = []
    team_member_ids = []
    if not check_admin(current_user):
        # 1. Projects where user is Primary Manager
        primary_managed = db.query(Project.id).filter(Project.manager_id == current_user.id).all()
        primary_ids = [p[0] for p in primary_managed]

        # 2. Projects where user is Assistant Manager (Junction Table)
        assistant_managed = db.query(ProjectManager.project_id).filter(ProjectManager.user_id == current_user.id).all()
        assistant_ids = [p[0] for p in assistant_managed]

        managed_project_ids = list(set(primary_ids + assistant_ids))

        # 3. Team members (Direct Reports)
        team_rows = db.query(User.id).filter(User.parent_id == current_user.id).all()
        team_member_ids = [r[0] for r in team_rows]

        query = query.filter(
            or_(
                TimeEntry.project_id.in_(managed_project_ids if managed_project_ids else [-1]),
                TimeEntry.user_id.in_(team_member_ids if team_member_ids else [-1])
            )
        )
    
    if search:
        search_f = f"%{search}%"
        query = query.join(User, TimeEntry.user_id == User.id).outerjoin(Project, TimeEntry.project_id == Project.id)
        query = query.filter(or_(
            User.name.ilike(search_f),
            Project.name.ilike(search_f),
            TimeEntry.notes.ilike(search_f)
        ))
    
    total_records = query.count()

    # Sort by date descending with proper offset pagination
    entries = (
        query
        .options(
            joinedload(TimeEntry.user),
            joinedload(TimeEntry.project),
            joinedload(TimeEntry.approved_by),
            joinedload(TimeEntry.comments).joinedload(TimeEntryComment.user)
        )
        .order_by(TimeEntry.work_date.desc(), TimeEntry.created_at.desc())
        .offset((page - 1) * size)
        .limit(size)
        .all()
    )

    # Build bulk response — pass pre-fetched sets so can_approve doesn't need extra DB calls
    managed_set = set(managed_project_ids)
    team_set = set(team_member_ids)

    result = build_entries_bulk(entries, db, current_user=current_user)

    # Override can_approve using pre-fetched data (avoids N+1 per entry)
    if entry_status == "PENDING":
        for item, entry in zip(result, entries):
            if entry.status != "PENDING":
                item["can_approve"] = False
                continue
            if check_admin(current_user):
                item["can_approve"] = True
            else:
                manages_project = entry.project_id is not None and entry.project_id in managed_set
                is_reporting_mgr = entry.user_id in team_set
                item["can_approve"] = manages_project or is_reporting_mgr

    return {
        "status": "success",
        "statusCode": 200,
        "message": "Pending approvals retrieved successfully",
        "data": result,
        "pagination": {
            "page": page,
            "size": size,
            "total_records": total_records,
            "total_pages": math.ceil(total_records / size) if size > 0 else 1
        },
        "errors": []
    }

@router.post("/{entry_id}/comments")
async def add_time_entry_comment(
    entry_id: int,
    request: TimeEntryCommentCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    entry = db.query(TimeEntry).filter(TimeEntry.id == entry_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Time entry not found")
        
    comment = TimeEntryComment(
        time_entry_id=entry_id,
        user_id=current_user.id,
        comment=request.comment
    )
    db.add(comment)
    db.commit()
    db.refresh(entry)
    
    # --- Email Notifications ---
    project_name = entry.project.name if entry.project else "General/Activity"
    
    # 1. Send receipt to commenter
    background_tasks.add_task(
        email_service.send_comment_receipt,
        email=current_user.email,
        name=current_user.name,
        project_name=project_name,
        comment_text=request.comment
    )
    
    # 2. Notify others in the project
    recipients = set()
    
    # Add project manager
    if entry.project and entry.project.manager_id:
        recipients.add(entry.project.manager_id)
        
    # Add entry owner
    recipients.add(entry.user_id)
    
    # Add other project members (if it's a project entry)
    if entry.project_id:
        members = db.query(ProjectMember).filter(ProjectMember.project_id == entry.project_id).all()
        for m in members:
            recipients.add(m.user_id)
            
    # Remove the commenter from recipients
    if current_user.id in recipients:
        recipients.remove(current_user.id)
        
    # Send alerts
    for rid in recipients:
        recipient = db.query(User).filter(User.id == rid).first()
        if recipient and recipient.email:
            background_tasks.add_task(
                email_service.send_comment_alert,
                email=recipient.email,
                recipient_name=recipient.name,
                commenter_name=current_user.name,
                project_name=project_name,
                comment_text=request.comment
            )
            
            # Also create in-app notification for the entry owner if they are a recipient
            if rid == entry.user_id:
                notification_title = f"New Comment on {entry.work_date}"
                notification_msg = f"{current_user.name} commented: \"{request.comment[:100]}...\""
                background_tasks.add_task(
                    create_notification,
                    db=db,
                    user_id=owner.id if 'owner' in locals() else recipient.id,
                    title=notification_title,
                    message=notification_msg,
                    type="COMMENT",
                    link=f"/timesheets?entry_id={entry.id}"
                )
    
    return {
        "status": "success",
        "statusCode": 201,
        "message": "Comment added successfully",
        "data": build_entry_response(entry, db),
        "errors": []
    }



@router.post("/import")
async def import_time_entries(
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Bulk import time entries from a CSV file.
    
    Required columns: date, hours
    Optional columns: project_name, activity_type, notes
    
    date format: YYYY-MM-DD
    activity_type values: ADMIN_WORK, BENCH, HOLIDAY, IDLE_TIME, MEETING_TIME, TRAINING_TIME
    """
    import csv
    import io

    is_admin = check_admin(current_user)
    today = date.today()
    window_start = today - timedelta(days=7)

    content = await file.read()
    try:
        decoded = content.decode("utf-8-sig")
    except Exception:
        raise HTTPException(status_code=400, detail="Could not decode file. Ensure it is a UTF-8 encoded CSV.")

    reader = csv.DictReader(io.StringIO(decoded))
    if not reader.fieldnames:
        raise HTTPException(status_code=400, detail="CSV file is empty or missing a header row.")

    normalized_headers = {h.strip().lower().replace(" ", "_") for h in reader.fieldnames if h}
    required = {"date", "hours"}
    missing = required - normalized_headers
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"CSV is missing required columns: {', '.join(sorted(missing))}. "
                   f"Required: date, hours. Optional: project_name, activity_type, notes."
        )

    success_count = 0
    failure_count = 0
    errors = []

    for row in reader:
        line = reader.line_num
        try:
            norm = {k.strip().lower().replace(" ", "_"): (v.strip() if isinstance(v, str) else v)
                    for k, v in row.items() if k}

            # --- Date ---
            raw_date = norm.get("date", "")
            if not raw_date:
                raise ValueError("'date' is required")
                
            entry_date = None
            date_formats = [
                "%Y-%m-%d", "%d-%m-%Y", "%m-%d-%Y", 
                "%Y/%m/%d", "%d/%m/%Y", "%m/%d/%Y", 
                "%d.%m.%Y", "%Y.%m.%d"
            ]
            
            for fmt in date_formats:
                try:
                    entry_date = datetime.strptime(raw_date, fmt).date()
                    break
                except ValueError:
                    continue
                    
            if not entry_date:
                raise ValueError(f"Invalid date '{raw_date}'. Recognised formats: YYYY-MM-DD, DD-MM-YYYY, etc.")

            if not is_admin and is_entry_locked(entry_date, current_user):
                raise ValueError(f"Date {entry_date} is locked for standard imports. Use the late entry portal if applicable.")

            # --- Hours ---
            raw_hours = norm.get("hours", "")
            if not raw_hours:
                raise ValueError("'hours' is required")
            try:
                hours = float(raw_hours)
            except ValueError:
                raise ValueError(f"Invalid hours value '{raw_hours}'.")
            if hours <= 0 or hours > 24:
                raise ValueError(f"Hours must be between 0.5 and 24, got {hours}.")
            if hours % 0.5 != 0:
                raise ValueError(f"Hours must be in 0.5 increments, got {hours}.")

            # --- Project / Activity ---
            project_id = None
            activity_type = None
            project_name_raw = norm.get("project_name", "") or norm.get("project", "")
            activity_raw = norm.get("activity_type", "") or norm.get("activity", "")

            if project_name_raw:
                project = db.query(Project).filter(
                    Project.name.ilike(project_name_raw)
                ).first()
                if not project:
                    raise ValueError(f"Project '{project_name_raw}' not found.")
                # Check membership (non-admins)
                if not is_admin:
                    is_member = db.query(ProjectMember).filter(
                        ProjectMember.project_id == project.id,
                        ProjectMember.user_id == current_user.id
                    ).first()
                    if not is_member:
                        raise ValueError(f"You are not a member of project '{project_name_raw}'.")
                project_id = project.id
            elif activity_raw:
                valid_activities = set(SPECIAL_ACTIVITY_LABELS.keys())
                activity_type = activity_raw.upper()
                if activity_type not in valid_activities:
                    raise ValueError(
                        f"Invalid activity_type '{activity_raw}'. "
                        f"Valid values: {', '.join(sorted(valid_activities))}."
                    )
            else:
                raise ValueError("Either 'project_name' or 'activity_type' is required.")

            notes = norm.get("notes", "") or None
            late_reason = norm.get("late_entry_reason", "") or None

            # --- Duplicate check ---
            existing = db.query(TimeEntry).filter(
                TimeEntry.user_id == current_user.id,
                TimeEntry.project_id == project_id,
                TimeEntry.work_date == entry_date,
            ).first()
            if existing:
                raise ValueError(
                    f"A time entry for project/activity on {entry_date} already exists (Entry #{existing.id})."
                )

            entry_status = "PENDING"
            if not is_admin and entry_date < window_start:
                entry_status = "PENDING"  # already blocked above for non-admins
            if is_admin and entry_date < window_start:
                entry_status = "APPROVED"

            entry = TimeEntry(
                user_id=current_user.id,
                project_id=project_id,
                activity_type=activity_type,
                work_date=entry_date,
                hours=hours,
                notes=notes,
                status=entry_status,
                late_entry_reason=late_reason,
            )
            db.add(entry)
            db.flush()  # get entry.id without full commit

            success_count += 1

        except ValueError as ve:
            failure_count += 1
            errors.append(f"Row {line}: {ve}")
        except Exception as ex:
            failure_count += 1
            errors.append(f"Row {line}: Unexpected error — {ex}")

    db.commit()

    # Notify managers for all successfully created pending entries
    if success_count > 0 and background_tasks:
        pending_entries = db.query(TimeEntry).filter(
            TimeEntry.user_id == current_user.id,
            TimeEntry.status == "PENDING",
            TimeEntry.work_date >= window_start
        ).all()
        for entry in pending_entries:
            approvers = get_activity_approvers(entry, db)
            proj_name = build_entry_response(entry, db)["project_name"]
            for approver in approvers:
                try:
                    background_tasks.add_task(
                        email_service.send_timesheet_submission_notification,
                        manager_email=approver.email,
                        manager_name=approver.name,
                        employee_name=current_user.name,
                        project_name=proj_name,
                        total_hours=float(entry.hours),
                        entry_id=entry.id,
                        notes=entry.notes,
                        manager_id=approver.id,
                        work_date=entry.work_date,
                        emp_timezone=current_user.timezone,
                        is_activity=(entry.project_id is None)
                    )
                except Exception as e:
                    print(f"Failed email to {approver.email}: {e}")

    return {
        "status": "success",
        "statusCode": 200,
        "message": f"Import complete. {success_count} created, {failure_count} failed.",
        "data": {
            "success_count": success_count,
            "failure_count": failure_count,
        },
        "errors": errors
    }
