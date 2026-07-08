from datetime import datetime, timedelta
from fastapi.responses import JSONResponse
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import hash_password, verify_password, create_access_token, decode_access_token, get_token_jti_and_exp
from app.core.config import settings
from app.models.models import User, Role, UserRole, TokenBlacklist
from app.schemas.schemas import (
    LoginRequest, RegisterRequest, LoginResponse, UserProfileResponse, 
    TokenResponse, APIResponse, FirstLoginOTPRequest
)
from app.services.email_service import email_service
from app.core.responses import success_response
from fastapi import Request
import secrets

router = APIRouter()
security = HTTPBearer(auto_error=False)

def check_admin(user: User) -> bool:
    return any(role.name == "Admin" for role in user.roles)

def check_manager(user: User) -> bool:
    return any(role.name == "Manager" for role in user.roles)

def check_admin_or_manager(user: User) -> bool:
    return any(role.name in ["Admin", "Manager"] for role in user.roles)

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> User:
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = credentials.credentials
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )

    # Reject tokens that have been explicitly invalidated via logout
    jti = payload.get("jti")
    if jti:
        blacklisted = db.query(TokenBlacklist).filter(TokenBlacklist.jti == jti).first()
        if blacklisted:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has been revoked. Please log in again."
            )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload"
        )
    
    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )
    
    return user


def get_user_profile(user: User, db: Session) -> dict:
    """Build user profile response with roles."""
    manager_name = None
    if user.parent_id:
        manager = db.query(User).filter(User.id == user.parent_id).first()
        if manager:
            manager_name = manager.name
    
    roles = []
    for role in user.roles:
        roles.append({"id": str(role.id), "value": role.name})
    
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "username": user.username,
        "status": user.status,
        "parent_id": user.parent_id,
        "manager_name": manager_name,
        "created_at": user.created_at,
        "timezone": getattr(user, "timezone", "Asia/Kolkata"),
        "roles": roles
    }


@router.post("/login", response_model=LoginResponse)
async def login(request: LoginRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    try:
        # Support login via email OR username
        identifier = request.identifier.strip()
        if "@" in identifier:
            user = db.query(User).filter(User.email.ilike(identifier)).first()
        else:
            user = db.query(User).filter(User.username.ilike(identifier)).first()
        
        if not user or not verify_password(request.password, user.password_hash):
            return LoginResponse(
                status="error",
                statusCode=401,
                message="Invalid credentials",
                data=None,
                errors=["Invalid email/username or password"]
            )
        
        if not user.status:
            # Check if email is verified. If verified but status is False, it means pending admin approval.
            if user.email_verified:
                message = "Your account is pending administrator activation. Please contact support."
            else:
                message = "Please verify your email address before logging in."
                
            return LoginResponse(
                status="error",
                statusCode=403,
                message=message,
                data=None,
                errors=[message]
            )
        
        if not user.email_verified:
            return LoginResponse(
                status="error",
                statusCode=403,
                message="Please verify your email address",
                data=None,
                errors=["Email not verified"]
            )
        
        if getattr(user, "requires_password_change", False):
            import secrets
            from datetime import timedelta
            otp = str(secrets.randbelow(900000) + 100000)
            user.otp_code = otp
            user.otp_expires_at = datetime.utcnow() + timedelta(minutes=10)
            db.commit()
            
            # Queue OTP email directly into EmailQueue (synchronous, no async needed)
            try:
                from app.models.models import EmailQueue
                otp_html = f"""
                <html><body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
                    <div style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                        <h1 style="color: white; margin: 0;">Security Verification</h1>
                    </div>
                    <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                        <p style="font-size: 16px; color: #334155;">Hello {user.name},</p>
                        <p style="font-size: 16px; color: #334155;">To complete your first-time secure login and set your new password, please use the following 6-digit code:</p>
                        <div style="text-align: center; margin: 30px 0;">
                            <div style="background: #ffffff; border: 2px dashed #0891b2; color: #0f172a; padding: 20px 40px; font-size: 32px; letter-spacing: 8px; font-weight: bold; display: inline-block; border-radius: 8px;">
                                {otp}
                            </div>
                        </div>
                        <p style="font-size: 14px; color: #64748b; margin-top: 30px;">This code is valid for 10 minutes. Do not share this code with anyone.</p>
                    </div>
                </body></html>
                """
                eq = EmailQueue(recipient=user.email, subject="Your Login Verification Code", body_html=otp_html, status="PENDING")
                db.add(eq)
                db.commit()
            except Exception as e:
                print(f"Failed to queue OTP email: {str(e)}")
            
            return LoginResponse(
                status="otp_required",
                statusCode=403,
                message="First-time login detected. Please check your email for the OTP.",
                data=None,
                errors=[]
            )
        
        access_token = create_access_token(data={"sub": str(user.id)})
        profile = get_user_profile(user, db)
        
        return LoginResponse(
            status="success",
            statusCode=200,
            message="Login successful",
            data=TokenResponse(token=access_token, profile=UserProfileResponse(**profile)),
            errors=[]
        )
    except Exception as e:
        import traceback
        print(f"Login error: {str(e)}")
        traceback.print_exc()
        return LoginResponse(
            status="error",
            statusCode=500,
            message=f"Server error: {str(e)}",
            data=None,
            errors=[str(e)]
        )



@router.post("/logout")
async def logout(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    Invalidate the current JWT by storing its jti in the blacklist table.
    The token cannot be used again even if it hasn't expired yet.
    """
    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")

    token = credentials.credentials
    result = get_token_jti_and_exp(token)
    if result:
        jti, expires_at = result
        # Only insert if not already blacklisted (idempotent)
        existing = db.query(TokenBlacklist).filter(TokenBlacklist.jti == jti).first()
        if not existing:
            db.add(TokenBlacklist(jti=jti, expires_at=expires_at))
            # Also opportunistically purge any already-expired rows to keep the table small
            db.query(TokenBlacklist).filter(TokenBlacklist.expires_at < datetime.utcnow()).delete()
            db.commit()

    return {"status": "success", "statusCode": 200, "message": "Logged out successfully", "data": None, "errors": []}


import re

@router.post("/verify-first-login", response_model=LoginResponse)
async def verify_first_login(request: FirstLoginOTPRequest, db: Session = Depends(get_db)):
    identifier = request.identifier.strip()
    if "@" in identifier:
        user = db.query(User).filter(User.email.ilike(identifier)).first()
    else:
        user = db.query(User).filter(User.username.ilike(identifier)).first()
    if not user:
        return LoginResponse(status="error", statusCode=404, message="User not found", data=None, errors=["User not found"])
    
    if not getattr(user, "requires_password_change", False):
        return LoginResponse(status="error", statusCode=400, message="Password change not required", data=None, errors=["Not required"])
        
    if not user.otp_code or user.otp_code != request.otp:
        return LoginResponse(status="error", statusCode=400, message="Invalid OTP", data=None, errors=["Invalid OTP"])
        
    if not user.otp_expires_at or user.otp_expires_at < datetime.utcnow():
        return LoginResponse(status="error", statusCode=400, message="OTP expired", data=None, errors=["OTP expired"])
        
    pwd = request.new_password
    if len(pwd) < 8 or not re.search(r"[A-Z]", pwd) or not re.search(r"\d", pwd) or not re.search(r"[!@#$%^&*(),.?\":{}|<>]", pwd):
        msg = "Password must be at least 8 characters, with 1 uppercase, 1 number, and 1 special character."
        return LoginResponse(status="error", statusCode=400, message=msg, data=None, errors=[msg])
    
    # Policy: Cannot match default password
    if pwd == settings.DEFAULT_PASSWORD:
        return LoginResponse(status="error", statusCode=400, message="New password cannot be the default password.", data=None, errors=["Invalid password"])
        
    # Policy: Cannot match current password
    if verify_password(pwd, user.password_hash):
        return LoginResponse(status="error", statusCode=400, message="New password cannot be the same as the current password.", data=None, errors=["Invalid password"])
        
    user.password_hash = hash_password(pwd)
    user.requires_password_change = False
    user.otp_code = None
    user.otp_expires_at = None
    db.commit()
    
    access_token = create_access_token(data={"sub": str(user.id)})
    profile = get_user_profile(user, db)
    return LoginResponse(
        status="success",
        statusCode=200,
        message="Password changed successfully",
        data=TokenResponse(token=access_token, profile=UserProfileResponse(**profile)),
        errors=[]
    )


@router.post("/register", response_model=LoginResponse)
async def register(request: RegisterRequest, http_request: Request, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    # Check if email exists
    existing_user = db.query(User).filter(User.email == request.email).first()
    if existing_user:
        return LoginResponse(
            status="error",
            statusCode=400,
            message="Email already registered",
            data=None,
            errors=["Email already registered"]
        )
    
    # Create user as DEACTIVATED (status=False) until Admin review
    user = User(
        name=request.name,
        email=request.email,
        password_hash=hash_password(request.password),
        status=False, # ← Pending Admin Approval
        email_verified=False,
        verification_token=secrets.token_urlsafe(32)
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    
    # Default role is ALWAYS 'Member' for self-registration
    member_role = db.query(Role).filter(Role.name == "Member").first()
    if member_role:
        user_role = UserRole(user_id=user.id, role_id=member_role.id)
        db.add(user_role)
    
    db.commit()
    
    # Send verification email
    origin = http_request.headers.get("origin")
    background_tasks.add_task(
        email_service.send_verification_email,
        email=user.email,
        name=user.name,
        token=user.verification_token,
        base_url=origin
    )
    
    # Return success immediately
    return LoginResponse(
        status="success",
        statusCode=201,
        message="Registration successful. Please check your email to verify your account.",
        data=None,
        errors=[]
    )


@router.get("/verify-email")
async def verify_email(token: str, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.verification_token == token).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid verification token"
        )
    
    user.email_verified = True
    user.verification_token = None
    db.commit()
    
    # Send follow-up email
    from app.services.email_service import email_service
    if user.requires_password_change:
        background_tasks.add_task(
            email_service.send_post_verification_instructions,
            email=user.email,
            name=user.name
        )
    else:
        background_tasks.add_task(
            email_service.send_verification_success_notification,
            email=user.email,
            name=user.name
        )
    
    return success_response("Email verified successfully")


@router.post("/resend-verification")
async def resend_verification(email: str, http_request: Request, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == email).first()
    
    if not user:
        # Standard security practice: don't reveal if email exists
        return {
            "status": "success",
            "statusCode": 200,
            "message": "If the email exists, a verification link has been sent.",
            "data": None,
            "errors": []
        }
    
    if user.email_verified:
        return {
            "status": "success",
            "statusCode": 200,
            "message": "Email is already verified.",
            "data": None,
            "errors": []
        }
    
    user.verification_token = secrets.token_urlsafe(32)
    db.commit()
    
    origin = http_request.headers.get("origin")
    background_tasks.add_task(
        email_service.send_verification_email,
        email=user.email,
        name=user.name,
        token=user.verification_token,
        base_url=origin
    )
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "Verification email sent.",
        "data": None,
        "errors": []
    }


@router.post("/request-password-reset")
async def request_password_reset(request: dict, http_request: Request, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    email = request.get('email')
    user = db.query(User).filter(User.email == email).first()
    
    if not user:
        # Standard security practice: don't reveal if email exists
        return {
            "status": "success",
            "statusCode": 200,
            "message": "If the email exists, a password reset link has been sent.",
            "data": None,
            "errors": []
        }
    
    # Generate a password reset token (valid for 24 hours)
    reset_token = secrets.token_urlsafe(32)
    user.password_reset_token = reset_token
    user.password_reset_token_expires = datetime.utcnow() + timedelta(hours=24)
    db.commit()
    
    # Send password reset email
    origin = http_request.headers.get("origin")
    background_tasks.add_task(
        email_service.send_password_reset_email,
        email=user.email,
        name=user.name,
        token=reset_token,
        base_url=origin
    )
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "Password reset link has been sent to your email.",
        "data": None,
        "errors": []
    }


@router.post("/reset-password")
async def reset_password(request: dict, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    token = request.get('token')
    new_password = request.get('new_password')
    
    if not token or not new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token and new password are required"
        )
    
    user = db.query(User).filter(
        User.password_reset_token == token,
        User.password_reset_token_expires > datetime.utcnow()
    ).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token"
        )
    
    # Policy: Password Strength & Checks
    if not isinstance(new_password, str) or len(new_password) < 8 or not re.search(r"[A-Z]", new_password) or not re.search(r"\d", new_password) or not re.search(r"[!@#$%^&*(),.?\":{}|<>]", new_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 8 characters, with 1 uppercase, 1 number, and 1 special character."
        )
    
    # Policy: Cannot match default password
    if new_password == settings.DEFAULT_PASSWORD:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password cannot be the default password."
        )
        
    # Policy: Cannot match current password
    if verify_password(new_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password cannot be the same as the current password."
        )
        
    # Update password
    user.password_hash = hash_password(new_password)
    user.password_reset_token = None
    user.password_reset_token_expires = None
    user.requires_password_change = False  # Password is newly set, clear the force flag
    db.commit()
    
    # Send confirmation email
    try:
        background_tasks.add_task(
            email_service.send_password_changed_email,
            email=user.email,
            name=user.name
        )
    except Exception as e:
        print(f"Failed to queue password changed email: {str(e)}")
    
    return success_response("Password has been reset successfully")
