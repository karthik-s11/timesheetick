from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, File, UploadFile, Request
import secrets
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.api.auth import get_current_user
from app.models.models import User, Role, UserRole, Notification
from app.schemas.schemas import (
    UserCreate, UserUpdate, UserResponse, APIResponse, RoleValueResponse
)
from app.core.responses import api_response, success_response
from app.services.email_service import email_service
import csv
import io

router = APIRouter()
def check_admin_or_manager(user: User) -> bool:
    return any(role.name in ["Admin", "Manager"] for role in user.roles)


def check_admin(user: User) -> bool:
    return any(role.name == "Admin" for role in user.roles)


def generate_default_username(email: str, user_id: int) -> str:
    email_prefix = email.split("@")[0][:4].lower()
    return f"{email_prefix}{user_id}"


def normalize_csv_row(row: dict) -> dict:
    normalized = {}
    for key, value in row.items():
        if key is None:
            continue
        normalized_key = key.strip().lower().replace(" ", "_")
        normalized[normalized_key] = value.strip() if isinstance(value, str) else value
    return normalized


async def send_user_provisioning_emails(user: User, manager: User, raw_password: str, base_url: Optional[str] = None):
    """Notify the user of their credentials and optionally alert their manager."""
    try:
        await email_service.send_admin_welcome_email(
            email=user.email,
            name=user.name,
            temporary_password=raw_password,
            username=user.username,
            token=user.verification_token,
            base_url=base_url
        )
    except Exception as e:
        print(f"Failed to send welcome email to user: {e}")

    if manager:
        manager_html = f"""
        <html><body>
            <div style="background: #f8fafc; padding: 30px; border-radius: 10px;">
                <h2>Team Member Provisioning Notice</h2>
                <p>Hello {manager.name},</p>
                <p>Please note that <b>{user.name} ({user.email})</b> has been officially provisioned in the system and assigned under your management.</p>
                <p>They are now ready to begin logging timesheets.</p>
            </div>
        </body></html>
        """
        try:
            await email_service.send_email(
                to_email=manager.email,
                subject=f"New Team Member Assigned: {user.name}",
                html_content=manager_html,
                text_content=f"{user.name} has been assigned to you."
            )
        except Exception as e:
            print(f"Failed to send email to manager: {e}")


async def provision_user(
    request: UserCreate,
    db: Session,
    base_url: Optional[str] = None
) -> tuple[User, str]:
    existing = db.query(User).filter(User.email.ilike(request.email)).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )

    from app.core.security import hash_password

    default_password = "Tickmarks@123"
    raw_password = request.password or default_password

    user = User(
        name=request.name,
        email=request.email,
        password_hash=hash_password(raw_password),
        status=True,
        email_verified=False, # Now requires verification
        requires_password_change=True,
        verification_token=secrets.token_urlsafe(32)
    )
    user.parent_id = request.parent_id
    db.add(user)
    db.commit()
    db.refresh(user)

    if hasattr(request, 'username') and request.username:
        provided = request.username.strip().lower().replace(' ', '')
        existing_uname = db.query(User).filter(User.username == provided, User.id != user.id).first()
        user.username = provided if not existing_uname else f"{provided}{user.id}"
    else:
        user.username = generate_default_username(request.email, user.id)
    db.commit()
    db.refresh(user)

    for role_name in request.roles:
        role = db.query(Role).filter(Role.name == role_name).first()
        if role:
            db.add(UserRole(user_id=user.id, role_id=role.id))

    if not request.roles:
        member_role = db.query(Role).filter(Role.name == "Member").first()
        if member_role:
            db.add(UserRole(user_id=user.id, role_id=member_role.id))

    db.commit()
    db.refresh(user)

    manager = db.query(User).filter(User.id == user.parent_id).first() if user.parent_id else None
    await send_user_provisioning_emails(user, manager, raw_password, base_url)

    return user, raw_password


def build_user_response(user: User, db: Session) -> dict:
    manager_name = None
    if user.parent_id:
        manager = db.query(User).filter(User.id == user.parent_id).first()
        if manager:
            manager_name = manager.name
    
    roles = [{"id": str(r.id), "value": r.name} for r in user.roles]
    
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "username": user.username,
        "status": user.status,
        "parent_id": user.parent_id,
        "manager_name": manager_name,
        "created_at": user.created_at.isoformat(),
        "roles": roles
    }


@router.get("/me")
async def get_current_user_info(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return {
        "status": "success",
        "statusCode": 200,
        "message": "Current user info retrieved",
        "data": build_user_response(current_user, db),
        "errors": []
    }


@router.patch("/me/username")
async def update_my_username(
    username: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    new_username = username.strip().lower().replace(' ', '')
    existing = db.query(User).filter(User.username == new_username).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username already taken")
    
    current_user.username = new_username
    db.commit()
    db.refresh(current_user)
    return success_response("Username updated")


@router.get("")
async def list_users(
    page: int = Query(1, ge=1),
    size: int = Query(100, ge=1, le=100),
    status_filter: Optional[bool] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not check_admin_or_manager(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin or Manager access required"
        )
    
    query = db.query(User)
    
    if status_filter is not None:
        query = query.filter(User.status == status_filter)
    
    total = query.count()
    users = query.offset((page - 1) * size).limit(size).all()
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "Users retrieved successfully",
        "data": {
            "users": [build_user_response(u, db) for u in users],
            "total": total,
            "page": page,
            "size": size
        },
        "errors": []
    }


@router.post("")
async def create_user(
    request: UserCreate,
    http_request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not check_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    
    origin = http_request.headers.get("origin")
    user, _ = await provision_user(request, db, origin)

    return {
        "status": "success",
        "statusCode": 201,
        "message": "User created successfully with default password 'Tickmarks@123'",
        "data": build_user_response(user, db),
        "errors": []
    }


@router.post("/import")
async def import_users(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not check_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )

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
        required_headers = {"name", "email"}
        if not required_headers.issubset(normalized_headers):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Invalid CSV format. Required headers: name, email. "
                    "Supported optional headers: username, parent_id, manager_id, roles, password"
                ),
            )

        success_count = 0
        failure_count = 0
        errors = []

        for row in reader:
            try:
                normalized_row = normalize_csv_row(row)
                name = normalized_row.get("name", "")
                email = normalized_row.get("email", "")
                username = normalized_row.get("username", "")
                parent_id_raw = normalized_row.get("parent_id") or normalized_row.get("manager_id")
                roles_raw = normalized_row.get("roles", "")
                password = normalized_row.get("password", "")

                if not name or not email:
                    failure_count += 1
                    errors.append(f"Row {reader.line_num}: Missing required fields 'name' or 'email'")
                    continue

                parent_id = None
                if parent_id_raw:
                    try:
                        parent_id = int(parent_id_raw)
                    except ValueError as exc:
                        raise ValueError(f"Invalid parent_id '{parent_id_raw}'") from exc

                roles = [role.strip() for role in roles_raw.split(",") if role.strip()] if roles_raw else ["Member"]

                request_model = UserCreate(
                    name=name,
                    email=email,
                    username=username or None,
                    password=password or None,
                    parent_id=parent_id,
                    roles=roles,
                )
                await provision_user(request_model, db)
                success_count += 1
            except HTTPException as exc:
                db.rollback()
                failure_count += 1
                errors.append(f"Row {reader.line_num}: {exc.detail}")
            except Exception as exc:
                db.rollback()
                failure_count += 1
                errors.append(f"Row {reader.line_num}: {str(exc)}")

        return api_response(
            status="success",
            status_code=200,
            message=f"Import finished: {success_count} success, {failure_count} failures",
            data={
                "accepted_headers": [
                    "name",
                    "email",
                    "username",
                    "parent_id",
                    "manager_id",
                    "roles",
                    "password",
                ],
                "success_count": success_count,
                "failure_count": failure_count,
                "errors": errors[:10],
            },
            errors=errors if failure_count > 0 else [],
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to process CSV: {str(exc)}")


@router.get("/{user_id}")
async def get_user(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "User retrieved successfully",
        "data": build_user_response(user, db),
        "errors": []
    }


@router.put("/{user_id}")
async def update_user(
    user_id: int,
    request: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not check_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Track changes for notifications
    changes = []
    
    if request.name is not None and request.name != user.name:
        changes.append(f"Name changed to {request.name}")
        user.name = request.name
    if request.email is not None and request.email != user.email:
        changes.append(f"Email changed to {request.email}")
        user.email = request.email
    if request.status is not None and request.status != user.status:
        status_text = "activated" if request.status else "deactivated"
        changes.append(f"Account {status_text}")
        user.status = request.status
    if request.parent_id is not None and request.parent_id != user.parent_id:
        changes.append(f"Manager changed")
        user.parent_id = request.parent_id
    
    db.commit()
    db.refresh(user)
    
    # Create notification for the user about their details being changed
    if changes and user_id != current_user.id:
        notification = Notification(
            user_id=user_id,
            title="Profile Updated",
            message=f"Your profile was updated by {current_user.name}: {', '.join(changes)}",
            type="PROFILE_UPDATE",
            link="/dashboard"
        )
        db.add(notification)
        
        try:
            import asyncio
            asyncio.create_task(
                email_service.send_general_notification_email(
                    email=user.email,
                    name=user.name,
                    title="Profile Updated",
                    message=f"Your profile was updated by {current_user.name}: {', '.join(changes)}",
                    link="/dashboard"
                )
            )
        except Exception as e:
            print(f"Failed to send profile update email: {e}")
        db.commit()
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "User updated successfully",
        "data": build_user_response(user, db),
        "errors": []
    }


@router.delete("/{user_id}")
async def delete_user(
    user_id: int,
    hard_delete: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not check_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    if hard_delete:
        # Check if user is a manager of any active projects before marking for deletion
        is_manager = db.query(Project).filter(Project.manager_id == user_id, Project.status == True).first()
        if is_manager:
              raise HTTPException(
                status_code=400,
                detail=f"User is a manager of project '{is_manager.name}'. Reassign the project before deleting."
            )
        user.status = False
        user.deleted_at = datetime.utcnow()
        message = "User marked for permanent deletion (30-day retention starts now)"
    else:
        user.status = False
        user.deleted_at = None # Ensure it's not marked for deletion
        message = "User deactivated successfully"
    
    db.commit()
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": message,
        "data": None,
        "errors": []
    }


@router.put("/{user_id}/roles")
async def update_user_roles(
    user_id: int,
    roles: List[str],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not check_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Remove existing roles
    db.query(UserRole).filter(UserRole.user_id == user_id).delete()
    
    # Add new roles
    for role_name in roles:
        role = db.query(Role).filter(Role.name == role_name).first()
        if role:
            user_role = UserRole(user_id=user_id, role_id=role.id)
            db.add(user_role)
    
    db.commit()
    db.refresh(user)
    
    # Create notification for role change
    if user_id != current_user.id:
        notification = Notification(
            user_id=user_id,
            title="Role Changed",
            message=f"Your role was updated by {current_user.name} to: {', '.join(roles)}",
            type="ROLE_UPDATE",
            link="/dashboard"
        )
        db.add(notification)
        db.commit()
        
        try:
            import asyncio
            asyncio.create_task(
                email_service.send_general_notification_email(
                    email=user.email,
                    name=user.name,
                    title="Role Changed",
                    message=f"Your role was updated by {current_user.name} to: {', '.join(roles)}",
                    link="/dashboard"
                )
            )
        except Exception as e:
            print(f"Failed to send role update email: {e}")
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "User roles updated successfully",
        "data": build_user_response(user, db),
        "errors": []
    }


@router.get("/managers/list")
async def list_managers(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    managers = db.query(User).join(UserRole).join(Role).filter(
        Role.name.in_(["Admin", "Manager"])
    ).distinct().all()
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "Managers retrieved successfully",
        "data": [{"id": m.id, "name": m.name, "email": m.email} for m in managers],
        "errors": []
    }


@router.post("/{user_id}/reset-password")
async def reset_user_password(
    user_id: int,
    request: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Admin endpoint to reset a user's password"""
    if not check_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    
    new_password = request.get('new_password')
    if not new_password or len(new_password) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be at least 6 characters"
        )
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    from app.core.security import hash_password
    
    user.password_hash = hash_password(new_password)
    db.commit()
    
    # Send password changed notification email
    try:
        from app.services.email_service import email_service
        await email_service.send_password_changed_email(
            email=user.email,
            name=user.name,
            changed_by=current_user.name
        )
    except Exception as e:
        print(f"Failed to send password changed email: {str(e)}")
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": f"Password reset for {user.name}. Notification sent to {user.email}",
        "data": None,
        "errors": []
    }

from pydantic import BaseModel
class PasswordUpdateRequest(BaseModel):
    old_password: str
    new_password: str

@router.post("/me/password")
async def update_my_password(
    request: PasswordUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    from app.core.security import verify_password, hash_password
    
    if not verify_password(request.old_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Incorrect old password")
        
    if request.old_password == request.new_password:
        raise HTTPException(status_code=400, detail="New password cannot be the same as the old password")
        
    current_user.password_hash = hash_password(request.new_password)
    db.commit()
    return success_response("Password updated successfully")
