from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, File, UploadFile
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import text
from app.core.database import get_db
from app.api.auth import get_current_user
from app.models.models import User, Role, Project, ProjectMember, TimeEntry
from app.schemas.schemas import ProjectCreate, ProjectUpdate, ProjectMemberAdd
from app.services.email_service import email_service
from app.core.responses import api_response, success_response

router = APIRouter()
def check_admin(user: User) -> bool:
    return any(role.name == "Admin" for role in user.roles)


def check_manager(user: User) -> bool:
    return any(role.name == "Manager" for role in user.roles)


def check_admin_or_manager(user: User) -> bool:
    return any(role.name in ["Admin", "Manager"] for role in user.roles)


def build_project_response(project: Project, db: Session = None, members_map: dict = None) -> dict:
    """Build project response. members_map is {project_id: [member_dicts]} for bulk use."""
    manager_ids = []
    managers_res = []
    
    if project.managers:
        for m in project.managers:
            manager_ids.append(m.id)
            managers_res.append({
                "id": m.id,
                "name": m.name,
                "email": m.email,
                "username": m.username
            })
    
    # Use pre-fetched members if available, otherwise load lazily
    if members_map is not None:
        members = members_map.get(project.id, [])
    elif db is not None:
        raw = db.query(ProjectMember).filter(ProjectMember.project_id == project.id).all()
        members = [{"user_id": m.user_id, "user_name": m.user.name if m.user else str(m.user_id), "bill_rate": float(m.bill_rate) if m.bill_rate else None} for m in raw]
    else:
        members = []

    return {
        "id": project.id,
        "name": project.name,
        "client": project.client,
        "status": project.status,
        "manager_ids": manager_ids,
        "managers": managers_res,
        "members": members,
        "reporting_area": project.reporting_area,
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
    manager_id_raw = row.get("manager_id")
    manager_email = row.get("manager_email")
    manager_username = row.get("manager_username")
    manager_name = row.get("manager_name")

    if manager_id_raw:
        try:
            manager_id = int(manager_id_raw)
        except ValueError as exc:
            raise ValueError(f"Invalid manager_id '{manager_id_raw}'") from exc

        manager = db.query(User).filter(User.id == manager_id).first()
        if not manager:
            raise ValueError(f"Manager not found for manager_id '{manager_id_raw}'")
        return manager.id

    if manager_email:
        manager = db.query(User).filter(User.email == manager_email).first()
        if not manager:
            raise ValueError(f"Manager not found for manager_email '{manager_email}'")
        return manager.id

    if manager_username:
        manager = db.query(User).filter(User.username == manager_username).first()
        if not manager:
            raise ValueError(f"Manager not found for manager_username '{manager_username}'")
        return manager.id

    if manager_name:
        manager = db.query(User).filter(User.name == manager_name).first()
        if not manager:
            raise ValueError(f"Manager not found for manager_name '{manager_name}'")
        return manager.id

    return current_user.id


@router.get("")
async def list_projects(
    page: int = Query(1, ge=1),
    size: int = Query(100, ge=1, le=100),
    status_filter: Optional[bool] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Eager-load managers and members in a single query to avoid N+1
    query = db.query(Project).options(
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
    
    total = query.count()
    projects = query.offset((page - 1) * size).limit(size).all()

    # Build members map from already-loaded relationships (no extra queries)
    # project.members is already loaded via joinedload
    # We need user names — fetch all relevant users in ONE query
    all_user_ids = set()
    for p in projects:
        for pm in p.members:
            all_user_ids.add(pm.user_id)

    users_by_id = {}
    if all_user_ids:
        users = db.query(User.id, User.name, User.email).filter(User.id.in_(all_user_ids)).all()
        users_by_id = {u.id: u for u in users}

    members_map = {}
    for p in projects:
        members_map[p.id] = [
            {
                "user_id": pm.user_id,
                "user_name": users_by_id[pm.user_id].name if pm.user_id in users_by_id else str(pm.user_id),
                "user_email": users_by_id[pm.user_id].email if pm.user_id in users_by_id else None,
                "bill_rate": float(pm.bill_rate) if pm.bill_rate else None
            }
            for pm in p.members
        ]
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "Projects retrieved successfully",
        "data": {
            "projects": [build_project_response(p, members_map=members_map) for p in projects],
            "total": total,
            "page": page,
            "size": size
        },
        "errors": []
    }


@router.post("")
async def create_project(
    request: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not check_admin_or_manager(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin or Manager access required"
        )
    
    project = Project(
        name=request.name,
        client=request.client,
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
            await email_service.send_project_assignment_notification(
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
                await email_service.send_project_assignment_notification(
                    employee_email=manager.email,
                    employee_name=manager.name,
                    project_name=project.name
                )
    if request.reporting_area is not None:
        project.reporting_area = request.reporting_area
    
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
    
    project.status = False
    db.commit()
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "Project deactivated successfully",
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
    
    # Admin or project manager can add members
    if not check_admin(current_user) and project.manager_id != current_user.id:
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
    
    if not check_admin(current_user) and project.manager_id != current_user.id:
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
