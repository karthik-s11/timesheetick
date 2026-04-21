from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.api.auth import get_current_user
from app.models.models import User, Role, UserRole, Notification
from app.schemas.schemas import (
    UserCreate, UserUpdate, UserResponse, APIResponse, RoleValueResponse
)
from app.core.responses import success_response

router = APIRouter()
def check_admin_or_manager(user: User) -> bool:
    return any(role.name in ["Admin", "Manager"] for role in user.roles)


def check_admin(user: User) -> bool:
    return any(role.name == "Admin" for role in user.roles)


def generate_default_username(email: str, user_id: int) -> str:
    email_prefix = email.split("@")[0][:4].lower()
    return f"{email_prefix}{user_id}"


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
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not check_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    
    # Check email exists
    existing = db.query(User).filter(User.email == request.email).first()
    if existing:
        return {
            "status": "error",
            "statusCode": 400,
            "message": "Email already registered",
            "data": None,
            "errors": ["Email already registered"]
        }
    
    from app.core.security import hash_password
    
    # Use default password if not provided
    default_password = "Tickmarks@123"
    
    user = User(
        name=request.name,
        email=request.email,
        password_hash=hash_password(request.password or "Tickmarks@123"),
        status=True,
        email_verified=True,
        requires_password_change=True,
        verification_token=None
    )
    user.parent_id = request.parent_id
    db.add(user)
    db.commit()
    db.refresh(user)

    # Auto-generate username: first 4 chars of email prefix + user ID
    if hasattr(request, 'username') and request.username:
        # Use provided username if given (e.g., from Greythr CSV)
        provided = request.username.strip().lower().replace(' ', '')
        # Check uniqueness
        existing_uname = db.query(User).filter(User.username == provided, User.id != user.id).first()
        user.username = provided if not existing_uname else f"{provided}{user.id}"
    else:
        user.username = generate_default_username(request.email, user.id)
    db.commit()
    db.refresh(user)

    
    # Assign roles
    for role_name in request.roles:
        role = db.query(Role).filter(Role.name == role_name).first()
        if role:
            user_role = UserRole(user_id=user.id, role_id=role.id)
            db.add(user_role)
    
    if not request.roles:
        member_role = db.query(Role).filter(Role.name == "Member").first()
        if member_role:
            user_role = UserRole(user_id=user.id, role_id=member_role.id)
            db.add(user_role)
    
    db.commit()
    db.refresh(user)

    from app.services.email_service import email_service
    
    # Dispatch email to the new User
    welcome_html = f"""
    <html><body>
        <h2>Welcome to Tickmarks TimeTracker, {user.name}!</h2>
        <p>An administrator has successfully provisioned your account.</p>
        <p>Your username is: <b style="font-size:18px;">{user.username}</b></p>
        <p>Your temporary login password is: <b style="font-size:18px;">{request.password or default_password}</b></p>
        <p>You can log in using either your email address or your username.</p>
        <p>Please log in and update your password immediately in the settings panel.</p>
    </body></html>
    """
    try:
        await email_service.send_email(
            to_email=user.email,
            subject="Welcome to Tickmarks TimeTracker - Account Provisioned",
            html_content=welcome_html,
            text_content=(
                f"Welcome {user.name}. "
                f"Your username is {user.username}. "
                f"Your password is {request.password or default_password}. "
                f"You can log in using either your email address or your username."
            )
        )
    except Exception as e:
        print(f"Failed to send email to user: {e}")

    # Dispatch explicit CC notification to the Manager
    if user.parent_id:
        manager = db.query(User).filter(User.id == user.parent_id).first()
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

    return {
        "status": "success",
        "statusCode": 201,
        "message": "User created successfully with default password 'Tickmarks@123'",
        "data": build_user_response(user, db),
        "errors": []
    }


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
    
    # Soft delete
    user.status = False
    db.commit()
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "User deactivated successfully",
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
        
    current_user.password_hash = hash_password(request.new_password)
    db.commit()
    return success_response("Password updated successfully")
