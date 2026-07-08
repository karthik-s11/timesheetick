import re
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, Body
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import or_, desc, asc, func
from app.core.database import get_db
from app.api.auth import get_current_user
from app.models.models import User, Role, UserRole, Notification
from app.schemas.schemas import (
    UserCreate, UserUpdate, UserResponse, APIResponse, RoleValueResponse
)

router = APIRouter()
USERNAME_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_.-]{2,49}$")

def generate_default_username(email: str, user_id: int) -> str:
    base = email.split('@')[0]
    username = re.sub(r'[^a-zA-Z0-9_.-]', '', base).lower()
    if not username:
        username = f'user{user_id}'
    return f"{username}.{user_id}"


def normalize_username(username: str) -> str:
    return username.strip().lower()


def validate_username(username: str) -> str:
    normalized = normalize_username(username)
    if not normalized:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username is required"
        )
    if not USERNAME_PATTERN.fullmatch(normalized):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username must be 3-50 characters and may only contain letters, numbers, dots, underscores, and hyphens"
        )
    return normalized


def ensure_username_available(db: Session, username: str, exclude_user_id: Optional[int] = None):
    query = db.query(User).filter(func.lower(User.username) == username.lower())
    if exclude_user_id is not None:
        query = query.filter(User.id != exclude_user_id)
    if query.first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already taken"
        )

def check_admin_or_manager(user: User) -> bool:
    return any(role.name in ["Admin", "Manager"] for role in user.roles)


def check_admin(user: User) -> bool:
    return any(role.name == "Admin" for role in user.roles)


def build_user_response(user: User, db: Session, managers_map: dict = None) -> dict:
    manager_name = None
    if user.parent_id:
        if managers_map is not None:
            manager_name = managers_map.get(user.parent_id)
        else:
            manager = db.query(User).filter(User.id == user.parent_id).first()
            if manager:
                manager_name = manager.name
    
    roles = [{"id": str(r.id), "value": r.name} for r in user.roles]
    
    return {
        "id": user.id,
        "name": user.name,
        "username": user.username,
        "email": user.email,
        "status": user.status,
        "parent_id": user.parent_id,
        "manager_name": manager_name,
        "created_at": user.created_at.isoformat(),
        "timezone": user.timezone or "Asia/Kolkata",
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
    request_data: dict = Body(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    requested_username = request_data.get('username', '')
    normalized_username = validate_username(requested_username)
    ensure_username_available(db, normalized_username, exclude_user_id=current_user.id)

    current_user.username = normalized_username
    db.commit()
    db.refresh(current_user)

    return {
        "status": "success",
        "statusCode": 200,
        "message": "Username updated successfully",
        "data": build_user_response(current_user, db),
        "errors": []
    }


@router.patch("/me/timezone")
async def update_my_timezone(
    request_data: dict = Body(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    requested_timezone = request_data.get('timezone', '')
    if not requested_timezone:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Timezone is required"
        )

    current_user.timezone = requested_timezone
    db.commit()
    db.refresh(current_user)

    return {
        "status": "success",
        "statusCode": 200,
        "message": "Timezone updated successfully",
        "data": build_user_response(current_user, db),
        "errors": []
    }


@router.get("")
async def list_users(
    page: int = Query(1, ge=1),
    size: int = Query(100, ge=1, le=1000),
    status_filter: Optional[bool] = None,
    sort_by: Optional[str] = Query("name"),
    sort_dir: Optional[str] = Query("asc"),
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not check_admin_or_manager(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin or Manager access required"
        )
    
    query = db.query(User).options(joinedload(User.roles))
    
    if status_filter is not None:
        query = query.filter(User.status == status_filter)
        
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            or_(
                User.name.ilike(search_term),
                User.email.ilike(search_term),
                User.username.ilike(search_term)
            )
        )
        
    if sort_by == "created_at":
        order_col = User.created_at
    elif sort_by == "active":
        # Sort by most recently active or just use created_at as proxy if no activity track
        # Alternatively, we can use ID as proxy for "newest"
        order_col = User.id
    else:
        order_col = User.name
        
    if sort_dir == "desc":
        query = query.order_by(desc(order_col))
    else:
        query = query.order_by(asc(order_col))
    
    total = query.count()
    users = query.offset((page - 1) * size).limit(size).all()
    
    # Pre-fetch managers to avoid N+1
    manager_ids = list({u.parent_id for u in users if u.parent_id})
    managers_map = {}
    if manager_ids:
        managers = db.query(User).filter(User.id.in_(manager_ids)).all()
        managers_map = {m.id: m.name for m in managers}
    
    import math
    return {
        "status": "success",
        "statusCode": 200,
        "message": "Users retrieved successfully",
        "data": {
            "users": [build_user_response(u, db, managers_map) for u in users],
            "total": total,
            "page": page,
            "size": size,
            "total_pages": math.ceil(total / size) if size > 0 else 1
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
    
    # Normalize the username field so empty input is treated as unset
    requested_username = validate_username(request.username) if request.username else None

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

    if requested_username:
        try:
            ensure_username_available(db, requested_username)
        except HTTPException as exc:
            return {
                "status": "error",
                "statusCode": exc.status_code,
                "message": exc.detail,
                "data": None,
                "errors": [exc.detail]
            }
    
    from app.core.security import hash_password
    
    # Use default password if not provided
    default_password = "Tickmarks@123"
    
    user = User(
        name=request.name,
        username=requested_username,
        email=request.email,
        password_hash=hash_password(request.password or default_password),
        status=True,
        email_verified=True,  # ← AUTO-VERIFIED (admin created them)
        timezone=request.timezone or "Asia/Kolkata",
        verification_token=None,  # ← No token needed
        parent_id=request.parent_id,
        requires_password_change=True  # ← Force OTP on first login
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    if not user.username:
        user.username = generate_default_username(user.email, user.id)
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

    # Queue welcome email directly into EmailQueue (synchronous)
    try:
        from app.models.models import EmailQueue
        actual_password = request.password if request.password else default_password
        frontend_url = "https://timesheetick.vercel.app"
        welcome_html = f"""
        <html><body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Welcome to Tickmarks TimeTracker</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px; border: 1px solid #e2e8f0;">
                <p style="font-size: 16px; color: #334155;">Hello {user.name},</p>
                <p style="font-size: 16px; color: #334155;">Your account has been created by <strong>{current_user.name}</strong>. Here are your login details:</p>
                <div style="background: white; padding: 20px; border-radius: 8px; margin: 20px 0; border: 1px solid #e2e8f0;">
                    <p style="margin: 5px 0; color: #64748b;"><strong>Login URL:</strong> <a href="{frontend_url}" style="color: #0d9488;">{frontend_url}</a></p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Username / Email:</strong> {user.username or user.email}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Temporary Password:</strong> <span style="font-family: monospace; background: #f1f5f9; padding: 2px 6px; border-radius: 4px;">{actual_password}</span></p>
                </div>
                <div style="background: #fffbeb; border-left: 4px solid #f59e0b; padding: 15px; margin: 20px 0; border-radius: 4px;">
                    <p style="margin: 0; color: #b45309; font-weight: bold;">First Login Steps:</p>
                    <ol style="margin: 8px 0 0 0; padding-left: 20px; color: #92400e; font-size: 14px; line-height: 1.8;">
                        <li>Log in using your username/email and the temporary password above.</li>
                        <li>You will receive a <strong>6-digit OTP</strong> to this email address.</li>
                        <li>Enter the OTP and set your new secure password to complete the setup.</li>
                    </ol>
                </div>
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{frontend_url}" style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); color: white; padding: 14px 35px; text-decoration: none; border-radius: 8px; font-weight: bold; display: inline-block;">Log In Now</a>
                </div>
            </div>
        </body></html>
        """
        eq = EmailQueue(recipient=user.email, subject="Your Tickmarks TimeTracker Account is Ready", body_html=welcome_html, status="PENDING")
        db.add(eq)
        db.commit()
    except Exception as e:
        print(f"Failed to queue welcome email: {e}")

    return {
        "status": "success",
        "statusCode": 201,
        "message": "User created successfully",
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
    if request.username is not None and request.username != user.username:
        normalized_username = validate_username(request.username)
        ensure_username_available(db, normalized_username, exclude_user_id=user.id)
        changes.append(f"Username changed to {normalized_username}")
        user.username = normalized_username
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
    if request.timezone is not None and request.timezone != user.timezone:
        changes.append(f"Timezone changed to {request.timezone}")
        user.timezone = request.timezone
    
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








