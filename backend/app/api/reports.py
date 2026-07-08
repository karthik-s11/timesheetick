from datetime import date, datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.core.database import get_db
from app.api.auth import get_current_user
from app.models.models import User, Project, ProjectMember, TimeEntry, ProjectManager
from decimal import Decimal
from app.core.time_entry_activities import SPECIAL_ACTIVITY_LABELS

router = APIRouter()
def check_admin(user: User) -> bool:
    return any(role.name == "Admin" for role in user.roles)


def check_manager(user: User) -> bool:
    return any(role.name == "Manager" for role in user.roles)


def get_entry_report_identity(entry: TimeEntry, db: Session, projects_cache: dict = None) -> dict:
    """Resolve report identity. projects_cache is {id: project_obj}."""
    if entry.activity_type:
        activity_type = entry.activity_type.strip().upper()
        return {
            "project_id": None,
            "project_name": SPECIAL_ACTIVITY_LABELS.get(activity_type, activity_type.replace("_", " ").title()),
            "client": "Internal",
            "reporting_area": "Non Project",
            "group_key": f"activity:{activity_type}",
            "activity_type": activity_type,
        }

    project = None
    if projects_cache is not None:
        project = projects_cache.get(entry.project_id)
    else:
        project = db.query(Project).filter(Project.id == entry.project_id).first()

    return {
        "project_id": entry.project_id,
        "project_name": project.name if project else "Unknown",
        "client": project.client if project else "Unknown",
        "reporting_area": project.reporting_area if project else None,
        "group_key": f"project:{entry.project_id}",
        "activity_type": None,
    }

def get_reports_cache(entries: list, db: Session) -> tuple[dict, dict]:
    """Fetch all projects and users involved in entries to avoid N+1."""
    if not entries:
        return {}, {}
        
    project_ids = {e.project_id for e in entries if e.project_id}
    user_ids = {e.user_id for e in entries}
    # Also collect approved_by_ids
    user_ids.update({e.approved_by_id for e in entries if e.approved_by_id})
    
    projects_cache = {}
    if project_ids:
        projs = db.query(Project).filter(Project.id.in_(project_ids)).all()
        projects_cache = {p.id: p for p in projs}
        
    users_cache = {}
    if user_ids:
        users = db.query(User).filter(User.id.in_(user_ids)).all()
        users_cache = {u.id: u for u in users}
        
    return projects_cache, users_cache


@router.get("/summary")
async def get_report_summary(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    project_id: Optional[int] = None,
    user_id: Optional[int] = None,
    reporting_area: Optional[str] = None,
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Generate time entry summary report."""
    
    # Default to current month if no dates provided
    if not start_date:
        start_date = date.today().replace(day=1)
    if not end_date:
        end_date = date.today()
    
    query = db.query(TimeEntry).filter(
        TimeEntry.work_date >= start_date,
        TimeEntry.work_date <= end_date,
        TimeEntry.status == "APPROVED"
    )
    
    # Handle access control
    is_admin = check_admin(current_user)
    is_manager = check_manager(current_user)
    
    if is_admin:
        # Admin can see all entries
        pass
    elif is_manager:
        # Manager can see:
        # 1. Entries of their team members (direct reports)
        # 2. Entries on projects they manage (Primary or Assistant)
        
        # Team member IDs
        team_member_ids = db.query(User.id).filter(User.parent_id == current_user.id).all()
        team_member_ids = [m[0] for m in team_member_ids]
        
        # Managed project IDs (Primary + Assistant)
        primary_managed = db.query(Project.id).filter(Project.manager_id == current_user.id).all()
        primary_ids = [p[0] for p in primary_managed]
        assistant_managed = db.query(ProjectManager.project_id).filter(ProjectManager.user_id == current_user.id).all()
        assistant_ids = [p[0] for p in assistant_managed]
        all_managed_project_ids = list(set(primary_ids + assistant_ids))
        
        from sqlalchemy import or_, and_
        query = query.filter(
            or_(
                TimeEntry.user_id.in_(team_member_ids if team_member_ids else [-1]),
                TimeEntry.project_id.in_(all_managed_project_ids if all_managed_project_ids else [-1])
            )
        )
    else:
        # Regular users see only their own entries
        query = query.filter(TimeEntry.user_id == current_user.id)
    
    if project_id:
        query = query.filter(TimeEntry.project_id == project_id)
    if user_id and is_admin:
        query = query.filter(TimeEntry.user_id == user_id)
    
    entries = query.all()
    projects_cache, users_cache = get_reports_cache(entries, db)
    
    # Group by project
    project_summary = {}
    for entry in entries:
        identity = get_entry_report_identity(entry, db, projects_cache)
        group_key = identity["group_key"]
        if group_key not in project_summary:
            project_summary[group_key] = {
                "project_id": identity["project_id"],
                "project_name": identity["project_name"],
                "client": identity["client"],
                "reporting_area": identity["reporting_area"],
                "activity_type": identity["activity_type"],
                "total_hours": Decimal(0),
                "user_hours": {}
            }
        
        project_summary[group_key]["total_hours"] += entry.hours
        
        if entry.user_id not in project_summary[group_key]["user_hours"]:
            user = users_cache.get(entry.user_id)
            project_summary[group_key]["user_hours"][entry.user_id] = {
                "user_id": entry.user_id,
                "user_name": user.name if user else "Unknown",
                "hours": Decimal(0)
            }
        
        project_summary[group_key]["user_hours"][entry.user_id]["hours"] += entry.hours
    
    # Convert user_hours to list
    result = []
    for pid, pdata in project_summary.items():
        if reporting_area and pdata["reporting_area"] != reporting_area:
            continue
        result.append({
            **pdata,
            "user_hours": list(pdata["user_hours"].values())
        })
    
    # Calculate totals
    total_hours = sum(float(p["total_hours"]) for p in result)
    total_records = len(result)

    import math
    start_idx = (page - 1) * size
    paginated_result = result[start_idx: start_idx + size]

    return {
        "status": "success",
        "statusCode": 200,
        "message": "Report generated successfully",
        "data": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "total_hours": total_hours,
            "total_projects": total_records,
            "project_summary": paginated_result
        },
        "pagination": {
            "page": page,
            "size": size,
            "total_records": total_records,
            "total_pages": math.ceil(total_records / size) if size > 0 else 1
        },
        "errors": []
    }


@router.get("/daily")
async def get_daily_report(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    user_id: Optional[int] = None,
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get daily time entry breakdown."""
    
    if not start_date:
        start_date = date.today().replace(day=1)
    if not end_date:
        end_date = date.today()
    
    query = db.query(TimeEntry).filter(
        TimeEntry.work_date >= start_date,
        TimeEntry.work_date <= end_date
    )
    
    # Hide drafts from non-owners (managers/admins should only see submitted entries)
    from sqlalchemy import or_
    query = query.filter(
        or_(
            TimeEntry.status != "DRAFT",
            TimeEntry.user_id == current_user.id
        )
    )
    
    # Handle access control
    is_admin = check_admin(current_user)
    is_manager = check_manager(current_user)
    
    if user_id is not None:
        if is_admin:
            query = query.filter(TimeEntry.user_id == user_id)
        elif is_manager:
            if user_id == current_user.id:
                query = query.filter(TimeEntry.user_id == user_id)
            else:
                team_member_ids = db.query(User.id).filter(User.parent_id == current_user.id).all()
                team_member_ids = [m[0] for m in team_member_ids]
                
                primary_managed = db.query(Project.id).filter(Project.manager_id == current_user.id).all()
                primary_ids = [p[0] for p in primary_managed]
                assistant_managed = db.query(ProjectManager.project_id).filter(ProjectManager.user_id == current_user.id).all()
                assistant_ids = [p[0] for p in assistant_managed]
                all_managed_project_ids = list(set(primary_ids + assistant_ids))
                
                project_member_ids = []
                if all_managed_project_ids:
                    pm_rows = db.query(ProjectMember.user_id).filter(ProjectMember.project_id.in_(all_managed_project_ids)).all()
                    project_member_ids = [r[0] for r in pm_rows]
                
                all_visible = set(team_member_ids + project_member_ids)
                if user_id in all_visible:
                    query = query.filter(TimeEntry.user_id == user_id)
                else:
                    raise HTTPException(status_code=403, detail="Access denied")
        else:
            if user_id == current_user.id:
                query = query.filter(TimeEntry.user_id == user_id)
            else:
                raise HTTPException(status_code=403, detail="Access denied")
    else:
        if is_admin:
            # Admin can see all entries
            pass
        elif is_manager:
            # Manager can see:
            # 1. Entries of their team members (direct reports)
            # 2. Entries on projects they manage (Primary or Assistant)
            
            # Team member IDs
            team_member_ids = db.query(User.id).filter(User.parent_id == current_user.id).all()
            team_member_ids = [m[0] for m in team_member_ids]
            
            # Managed project IDs (Primary + Assistant)
            primary_managed = db.query(Project.id).filter(Project.manager_id == current_user.id).all()
            primary_ids = [p[0] for p in primary_managed]
            assistant_managed = db.query(ProjectManager.project_id).filter(ProjectManager.user_id == current_user.id).all()
            assistant_ids = [p[0] for p in assistant_managed]
            all_managed_project_ids = list(set(primary_ids + assistant_ids))
            
            from sqlalchemy import or_, and_
            query = query.filter(
                or_(
                    TimeEntry.user_id.in_(team_member_ids if team_member_ids else [-1]),
                    TimeEntry.project_id.in_(all_managed_project_ids if all_managed_project_ids else [-1])
                )
            )
        else:
            # Regular users see only their own entries
            query = query.filter(TimeEntry.user_id == current_user.id)
    
    entries = query.order_by(TimeEntry.work_date).all()
    projects_cache, users_cache = get_reports_cache(entries, db)
    
    # Group by date
    daily_summary = {}
    for entry in entries:
        date_str = entry.work_date.isoformat()
        if date_str not in daily_summary:
            daily_summary[date_str] = {
                "date": date_str,
                "total_hours": Decimal(0),
                "entries": []
            }
        
        daily_summary[date_str]["total_hours"] += entry.hours
        
        user = users_cache.get(entry.user_id)
        identity = get_entry_report_identity(entry, db, projects_cache)
        approver = users_cache.get(entry.approved_by_id) if entry.approved_by_id else None
        
        daily_summary[date_str]["entries"].append({
            "id": entry.id,
            "user_name": user.name if user else "Unknown",
            "project_name": identity["project_name"],
            "activity_type": identity["activity_type"],
            "hours": float(entry.hours),
            "status": entry.status,
            "notes": entry.notes,
            "rejection_reason": entry.rejection_reason,
            "approved_by_name": approver.name if approver else None
        })
    
    daily_list = list(daily_summary.values())
    total_records = len(daily_list)

    import math
    start_idx = (page - 1) * size
    paginated_daily = daily_list[start_idx: start_idx + size]

    return {
        "status": "success",
        "statusCode": 200,
        "message": "Daily report generated successfully",
        "data": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "daily_summary": paginated_daily
        },
        "pagination": {
            "page": page,
            "size": size,
            "total_records": total_records,
            "total_pages": math.ceil(total_records / size) if size > 0 else 1
        },
        "errors": []
    }


@router.get("/by-reporting-area")
async def get_report_by_area(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get time entries grouped by reporting area."""
    
    if not start_date:
        start_date = date.today().replace(day=1)
    if not end_date:
        end_date = date.today()
    
    query = db.query(TimeEntry).filter(
        TimeEntry.work_date >= start_date,
        TimeEntry.work_date <= end_date,
        TimeEntry.status == "APPROVED"
    )
    
    # Handle access control
    is_admin = check_admin(current_user)
    is_manager = check_manager(current_user)
    
    if is_admin:
        # Admin can see all entries
        pass
    elif is_manager:
        # Manager can see:
        # 1. Entries of their team members (direct reports)
        # 2. Entries on projects they manage (Primary or Assistant)
        
        # Team member IDs
        team_member_ids = db.query(User.id).filter(User.parent_id == current_user.id).all()
        team_member_ids = [m[0] for m in team_member_ids]
        
        # Managed project IDs (Primary + Assistant)
        primary_managed = db.query(Project.id).filter(Project.manager_id == current_user.id).all()
        primary_ids = [p[0] for p in primary_managed]
        assistant_managed = db.query(ProjectManager.project_id).filter(ProjectManager.user_id == current_user.id).all()
        assistant_ids = [p[0] for p in assistant_managed]
        all_managed_project_ids = list(set(primary_ids + assistant_ids))
        
        from sqlalchemy import or_, and_
        query = query.filter(
            or_(
                TimeEntry.user_id.in_(team_member_ids if team_member_ids else [-1]),
                TimeEntry.project_id.in_(all_managed_project_ids if all_managed_project_ids else [-1])
            )
        )
    else:
        # Regular users see only their own entries
        query = query.filter(TimeEntry.user_id == current_user.id)
    
    entries = query.all()
    projects_cache, _ = get_reports_cache(entries, db)
    
    # Group by reporting area
    area_summary = {}
    for entry in entries:
        identity = get_entry_report_identity(entry, db, projects_cache)
        area = identity["reporting_area"]
        group_key = identity["group_key"]
        
        if area is None:
            area = "Other"
        
        if area not in area_summary:
            area_summary[area] = {
                "reporting_area": area,
                "total_hours": Decimal(0),
                "projects": {}
            }
        
        area_summary[area]["total_hours"] += entry.hours
        
        if group_key not in area_summary[area]["projects"]:
            area_summary[area]["projects"][group_key] = {
                "project_id": identity["project_id"],
                "project_name": identity["project_name"],
                "activity_type": identity["activity_type"],
                "hours": Decimal(0)
            }
        
        area_summary[area]["projects"][group_key]["hours"] += entry.hours
    
    # Convert projects to list
    result = []
    for area, data in area_summary.items():
        result.append({
            **data,
            "projects": list(data["projects"].values())
        })
    
    result_list = result
    total_records = len(result_list)

    import math
    start_idx = (page - 1) * size
    paginated_result = result_list[start_idx: start_idx + size]

    return {
        "status": "success",
        "statusCode": 200,
        "message": "Report by area generated successfully",
        "data": paginated_result,
        "pagination": {
            "page": page,
            "size": size,
            "total_records": total_records,
            "total_pages": math.ceil(total_records / size) if size > 0 else 1
        },
        "errors": []
    }


@router.get("/user/{user_id}")
async def get_user_report(
    user_id: int,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get detailed report for a specific user."""
    
    # Users can only see their own reports unless admin
    if user_id != current_user.id and not check_admin(current_user):
        raise HTTPException(
            status_code=403,
            detail="Access denied"
        )
    
    if not start_date:
        start_date = date.today().replace(day=1)
    if not end_date:
        end_date = date.today()
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )
    
    entries = db.query(TimeEntry).filter(
        TimeEntry.user_id == user_id,
        TimeEntry.work_date >= start_date,
        TimeEntry.work_date <= end_date
    ).all()
    
    projects_cache, _ = get_reports_cache(entries, db)
    
    total_hours = sum(float(e.hours) for e in entries)
    approved_hours = sum(float(e.hours) for e in entries if e.status == "APPROVED")
    pending_hours = sum(float(e.hours) for e in entries if e.status == "PENDING")
    rejected_hours = sum(float(e.hours) for e in entries if e.status == "REJECTED")
    
    # Group by project
    project_hours = {}
    for entry in entries:
        identity = get_entry_report_identity(entry, db, projects_cache)
        group_key = identity["group_key"]
        if group_key not in project_hours:
            project_hours[group_key] = {
                "project_id": identity["project_id"],
                "project_name": identity["project_name"],
                "activity_type": identity["activity_type"],
                "client": identity["client"],
                "hours": Decimal(0)
            }
        project_hours[group_key]["hours"] += entry.hours
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "User report generated successfully",
        "data": {
            "user": {
                "id": user.id,
                "name": user.name,
                "email": user.email
            },
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "total_hours": total_hours,
            "approved_hours": approved_hours,
            "pending_hours": pending_hours,
            "rejected_hours": rejected_hours,
            "project_breakdown": list(project_hours.values())
        },
        "errors": []
    }
