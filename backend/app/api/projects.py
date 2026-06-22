from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, File, UploadFile, BackgroundTasks
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import text, or_, desc, asc
from app.core.database import get_db
from app.api.auth import get_current_user, check_admin, check_manager, check_admin_or_manager
from app.models.models import User, Role, Project, ProjectMember, ProjectManager, TimeEntry
from app.schemas.schemas import ProjectCreate, ProjectUpdate, ProjectMemberAdd
from app.services.email_service import email_service
from app.core.responses import api_response, success_response
from fastapi import APIRouter

router = APIRouter()


def build_project_response(project: Project, db: Session = None, members_map: dict = None) -> dict:
    """Build project response. members_map is {project_id: [member_dicts]} for bulk use."""
    manager_ids = []
    managers_res = []
    
    # Support both single manager (manager_id) and multiple managers (project_managers table)
    if project.managers:
        for m in project.managers:
            manager_ids.append(m.id)
            managers_res.append({
                "id": m.id,
                "name": m.name,
                "email": m.email,
                "username": m.username
            })
    # Fallback to single manager if no managers in junction table
    elif project.manager:
        manager_ids = [project.manager.id]
        managers_res = [{
            "id": project.manager.id,
            "name": project.manager.name,
            "email": project.manager.email,
            "username": project.manager.username
        }]
    
    # Use pre-fetched members if available, otherwise load lazily
    if members_map is not None:
        members = members_map.get(project.id, [])
    elif db is not None:
        rows = (
            db.query(ProjectMember, User)
            .join(User, User.id == ProjectMember.user_id)
            .filter(ProjectMember.project_id == project.id)
            .all()
        )
        members = [
            {
                "user_id": u.id,
                "user_name": u.name,
                "user_email": u.email,
                "user_username": u.username,
                "bill_rate": float(m.bill_rate) if m.bill_rate else None
            } for m, u in rows
        ]
    else:
        members = []

    return {
        "id": project.id,
        "name": project.name,
        "client": project.client,
        "status": project.status,
        "manager_id": project.manager_id,
        "manager_ids": manager_ids,
        "managers": managers_res,
        "manager_name": project.manager.name if project.manager else (managers_res[0]["name"] if managers_res else None),
        "members": members,
        "reporting_area": project.reporting_area,
        "description": project.description,
        "icon": project.icon,
        "created_at": project.created_at.isoformat()
    }


def normalize_csv_row(row: dict) -> dict:
    normalized = {}
    for key, value in row.items():
        if key is None:
            continue
        normalized_key = key.strip().lower().replace(" ", "_")
        normalized[normalized_key] = value.strip() if isinstance(value, str) else value
    return normalized


def resolve_project_manager_id(row: dict, current_user: User, db: Session) -> int:
    lookups = [
        ("id", row.get("manager_id")),
        ("email", row.get("manager_email")),
        ("username", row.get("manager_username")),
        ("name", row.get("manager_name"))
    ]
    
    for attr, val in lookups:
        if val:
            if attr == "id":
                try:
                    val = int(val)
                except ValueError as exc:
                    raise ValueError(f"Invalid manager_id '{val}'") from exc
            
            manager = db.query(User).filter(getattr(User, attr) == val).first()
            if not manager:
                raise ValueError(f"Manager not found for manager_{attr} '{val}'")
            return manager.id
            
    return current_user.id




@router.get("")
async def list_projects(
    page: int = Query(1, ge=1),
    size: int = Query(100, ge=1, le=100),
    status_filter: Optional[bool] = None,
    sort_by: Optional[str] = Query("name"),
    sort_dir: Optional[str] = Query("asc"),
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Eager-load manager, managers, and members in a single query to avoid N+1
    query = db.query(Project).options(
        joinedload(Project.manager),
        joinedload(Project.managers),
        joinedload(Project.members)
    )
    
    # Non-admin users can only see projects they're assigned to
    if not check_admin_or_manager(current_user):
        query = query.join(ProjectMember).filter(
            ProjectMember.user_id == current_user.id
        )
    
    if status_filter is not None:
        query = query.filter(Project.status == status_filter)
        
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            or_(
                Project.name.ilike(search_term),
                Project.client.ilike(search_term),
                Project.reporting_area.ilike(search_term)
            )
        )
        
    if sort_by == "created_at":
        order_col = Project.created_at
    elif sort_by == "active":
        # Using ID as proxy for newest/active for now
        order_col = Project.id
    else:
        order_col = Project.name
        
    if sort_dir == "desc":
        query = query.order_by(desc(order_col))
    else:
        query = query.order_by(asc(order_col))
    
    total = query.count()
    projects = query.offset((page - 1) * size).limit(size).all()

    # Build members map with an explicit JOIN to avoid lazy-load AttributeError
    project_ids = [p.id for p in projects]
    members_map = {pid: [] for pid in project_ids}
    if project_ids:
        member_rows = (
            db.query(ProjectMember, User)
            .join(User, User.id == ProjectMember.user_id)
            .filter(ProjectMember.project_id.in_(project_ids))
            .all()
        )
        for pm, u in member_rows:
            members_map[pm.project_id].append({
                "user_id": u.id,
                "user_name": u.name,
                "user_email": u.email,
                "user_username": u.username,
                "bill_rate": float(pm.bill_rate) if pm.bill_rate else None
            })
    
    import math
    return {
        "status": "success",
        "statusCode": 200,
        "message": "Projects retrieved successfully",
        "data": {
            "projects": [
                {
                    **build_project_response(p, db, members_map),
                    "is_managed_by_me": p.manager_id == current_user.id or any(m.id == current_user.id for m in p.managers)
                }
                for p in projects
            ],
            "total": total,
            "page": page,
            "size": size,
            "total_pages": math.ceil(total / size) if size > 0 else 1
        },
        "errors": []
    }


@router.post("", response_model=dict)
async def create_project(
    request: ProjectCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not check_admin_or_manager(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin or Manager access required"
        )
    
    manager_id = request.manager_ids[0] if getattr(request, 'manager_ids', None) else current_user.id
    project = Project(
        name=request.name,
        client=request.client,
        manager_id=manager_id,
        reporting_area=request.reporting_area
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    
    from app.models.models import ProjectManager
    for m_id in request.manager_ids:
        pm = ProjectManager(project_id=project.id, user_id=m_id)
        db.add(pm)
        # Add manager as project member
        member = ProjectMember(project_id=project.id, user_id=m_id)
        db.add(member)
        
        # Send notification email to manager
        manager = db.query(User).filter(User.id == m_id).first()
        if manager:
            background_tasks.add_task(
                email_service.send_project_assignment_notification,
                employee_email=manager.email,
                employee_name=manager.name,
                project_name=project.name
            )
    db.commit()
    
    return {
        "status": "success",
        "statusCode": 201,
        "message": "Project created successfully",
        "data": build_project_response(project, db),
        "errors": []
    }


@router.get("/{project_id}")
async def get_project(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    # Check access
    if not check_admin_or_manager(current_user):
        member = db.query(ProjectMember).filter(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == current_user.id
        ).first()
        if not member:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied"
            )
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "Project retrieved successfully",
        "data": build_project_response(project, db),
        "errors": []
    }


@router.put("/{project_id}")
async def update_project(
    project_id: int,
    request: ProjectUpdate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not check_admin_or_manager(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin or Manager access required"
        )
    
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    if request.name is not None:
        project.name = request.name
    if request.client is not None:
        project.client = request.client
    if request.status is not None:
        project.status = request.status
    if request.manager_ids is not None:
        from app.models.models import ProjectManager
        current_managers = db.query(ProjectManager).filter(ProjectManager.project_id == project_id).all()
        current_manager_ids = {cm.user_id for cm in current_managers}
        new_manager_ids = set(request.manager_ids)
        
        # Remove old managers
        managers_to_remove = current_manager_ids - new_manager_ids
        if managers_to_remove:
            db.query(ProjectManager).filter(
                ProjectManager.project_id == project_id,
                ProjectManager.user_id.in_(managers_to_remove)
            ).delete(synchronize_session=False)

        # Add new managers
        managers_to_add = new_manager_ids - current_manager_ids
        for m_id in managers_to_add:
            pm = ProjectManager(project_id=project_id, user_id=m_id)
            db.add(pm)
            manager = db.query(User).filter(User.id == m_id).first()
            if manager:
                background_tasks.add_task(
                    email_service.send_project_assignment_notification,
                    employee_email=manager.email,
                    employee_name=manager.name,
                    project_name=project.name
                )
    if request.reporting_area is not None:
        project.reporting_area = request.reporting_area
    if request.description is not None:
        project.description = request.description
    
    # Allow setting icon to None/null explicitly
    fields_set = getattr(request, "model_fields_set", getattr(request, "__fields_set__", None))
    if fields_set is not None and "icon" in fields_set:
        project.icon = request.icon
    elif request.icon is not None:
        project.icon = request.icon
    
    db.commit()
    db.refresh(project)
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "Project updated successfully",
        "data": build_project_response(project, db),
        "errors": []
    }


@router.delete("/{project_id}")
async def delete_project(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not check_admin_or_manager(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    # Hard delete to satisfy user request "not able to delete"
    # Note: Cascades are handled by SQLAlchemy relationship or DB constraints
    db.delete(project)
    db.commit()
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "Project deleted successfully",
        "data": None,
        "errors": []
    }


@router.get("/{project_id}/members")
async def list_project_members(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    # Check access
    if not check_admin_or_manager(current_user):
        member = db.query(ProjectMember).filter(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == current_user.id
        ).first()
        if not member:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied"
            )
    
    # Single efficient join query instead of N+1 per-member lookups
    rows = (
        db.query(ProjectMember, User)
        .join(User, User.id == ProjectMember.user_id)
        .filter(ProjectMember.project_id == project_id)
        .all()
    )
    
    result = [
        {
            "project_id": project.id,
            "project_name": project.name,
            "user_id": user.id,
            "user_name": user.name,
            "user_email": user.email,
            "user_username": user.username,
            "bill_rate": float(pm.bill_rate) if pm.bill_rate else None
        }
        for pm, user in rows
    ]

    return success_response("Project members retrieved successfully", result)


@router.post("/{project_id}/members")
async def add_project_member(
    project_id: int,
    request: ProjectMemberAdd,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    # Admin or one of the project managers can add members
    is_manager = any(m.id == current_user.id for m in project.managers) or project.manager_id == current_user.id
    if not check_admin(current_user) and not is_manager:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin or project manager can add members"
        )
    
    # Check if already a member
    existing = db.query(ProjectMember).filter(
        ProjectMember.project_id == project_id,
        ProjectMember.user_id == request.user_id
    ).first()
    
    if existing:
        return {
            "status": "error",
            "statusCode": 400,
            "message": "User is already a member of this project",
            "data": None,
            "errors": ["User is already a member"]
        }
    
    member = ProjectMember(
        project_id=project_id,
        user_id=request.user_id,
        bill_rate=request.bill_rate
    )
    db.add(member)
    db.commit()
    
    # Send notification email
    user = db.query(User).filter(User.id == request.user_id).first()
    if user:
        await email_service.send_project_assignment_notification(
            employee_email=user.email,
            employee_name=user.name,
            project_name=project.name
        )
    
    return {
        "status": "success",
        "statusCode": 201,
        "message": "Member added successfully",
        "data": {"user_id": request.user_id, "project_id": project_id},
        "errors": []
    }


@router.delete("/{project_id}/members/{user_id}")
async def remove_project_member(
    project_id: int,
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    # Admin or one of the project managers can remove members
    is_manager = any(m.id == current_user.id for m in project.managers) or project.manager_id == current_user.id
    if not check_admin(current_user) and not is_manager:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin or project manager can remove members"
        )
    
    member = db.query(ProjectMember).filter(
        ProjectMember.project_id == project_id,
        ProjectMember.user_id == user_id
    ).first()
    
    if not member:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Member not found"
        )
        
    user = db.query(User).filter(User.id == user_id).first()
    
    db.delete(member)
    db.commit()
    
    # Send notification email
    if user:
        await email_service.send_project_removal_notification(
            employee_email=user.email,
            employee_name=user.name,
            project_name=project.name
        )
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "Member removed successfully",
        "data": None,
        "errors": []
    }


@router.post("/import")
async def import_projects(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not check_admin_or_manager(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin or Manager access required"
        )
    
    import csv
    import io
    
    try:
        content = await file.read()
        decoded = content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(decoded))

        if not reader.fieldnames:
            raise HTTPException(
                status_code=400,
                detail="CSV file is empty or missing a header row",
            )

        normalized_headers = {
            header.strip().lower().replace(" ", "_")
            for header in reader.fieldnames
            if header
        }
        if "name" not in normalized_headers:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Invalid CSV format. Required header: name. "
                    "Supported optional headers: client, reporting_area, "
                    "manager_id, manager_email, manager_username, manager_name, status"
                ),
            )
        
        success_count = 0
        failure_count = 0
        errors = []
        
        for row in reader:
            try:
                normalized_row = normalize_csv_row(row)
                name = normalized_row.get("name", "")
                client = normalized_row.get("client", "") or "Internal"
                reporting_area = normalized_row.get("reporting_area", "")
                
                if not name:
                    failure_count += 1
                    errors.append(f"Row {reader.line_num}: Missing required field 'name'")
                    continue

                manager_id = resolve_project_manager_id(normalized_row, current_user, db)

                status_raw = str(normalized_row.get("status", "true")).strip().lower()
                project_status = status_raw not in {"false", "0", "inactive", "no"}

                existing_project = db.query(Project).filter(
                    Project.name == name,
                    Project.client == client,
                ).first()
                if existing_project:
                    failure_count += 1
                    errors.append(
                        f"Row {reader.line_num}: Project '{name}' already exists for client '{client}'"
                    )
                    continue
                
                project = Project(
                    name=name,
                    client=client,
                    status=project_status,
                    manager_id=manager_id,
                    reporting_area=reporting_area
                )
                db.add(project)
                db.flush()
                
                member = ProjectMember(
                    project_id=project.id,
                    user_id=manager_id
                )
                db.add(member)
                db.commit()

                # Send notification email to manager
                manager = db.query(User).filter(User.id == manager_id).first()
                if manager:
                    await email_service.send_project_assignment_notification(
                        employee_email=manager.email,
                        employee_name=manager.name,
                        project_name=project.name
                    )

                success_count += 1
                
            except ValueError as e:
                db.rollback()
                failure_count += 1
                errors.append(f"Row {reader.line_num}: {str(e)}")
            except Exception as e:
                db.rollback()
                failure_count += 1
                errors.append(f"Row {reader.line_num}: {str(e)}")
                
        return api_response(
            status="success",
            status_code=200,
            message=f"Import finished: {success_count} success, {failure_count} failures",
            data={
                "accepted_headers": [
                    "name",
                    "client",
                    "reporting_area",
                    "manager_id",
                    "manager_email",
                    "manager_username",
                    "manager_name",
                    "status",
                ],
                "success_count": success_count,
                "failure_count": failure_count,
                "errors": errors[:10],
            },
            errors=errors if failure_count > 0 else [],
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to process CSV: {str(e)}")
