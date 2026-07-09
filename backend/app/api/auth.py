from datetime import datetime, timedelta
from fastapi.responses import JSONResponse
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_access_token,
    get_token_jti_and_exp,
)
from app.core.config import settings
from app.models.models import User, Role, UserRole, TokenBlacklist, RefreshToken
from app.schemas.schemas import (
    LoginRequest, RegisterRequest, LoginResponse, UserProfileResponse,
    TokenResponse, APIResponse, FirstLoginOTPRequest, RefreshTokenRequest, RefreshTokenResponse
)
from app.services.email_service import email_service
from app.core.responses import success_response
from fastapi import Request
import secrets
import re

router = APIRouter()
security = HTTPBearer(auto_error=False)


def issue_token_pair(user: User, db: Session) -> TokenResponse:
    access_token = create_access_token(data={"sub": str(user.id)})
    refresh_token = create_refresh_token(data={"sub": str(user.id)})

    refresh_payload = decode_access_token(refresh_token)
    if not refresh_payload:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to create refresh token")

    db.add(
        RefreshToken(
            user_id=user.id,
            jti=refresh_payload["jti"],
            expires_at=datetime.utcfromtimestamp(refresh_payload["exp"]),
        )
    )
    db.query(RefreshToken).filter(RefreshToken.expires_at < datetime.utcnow()).delete()
    db.commit()

    profile = get_user_profile(user, db)
    return TokenResponse(
        token=access_token,
        refresh_token=refresh_token,
        profile=UserProfileResponse(**profile),
    )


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
    if not payload or payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )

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
            otp = str(secrets.randbelow(900000) + 100000)
            user.otp_code = otp
            user.otp_expires_at = datetime.utcnow() + timedelta(minutes=10)
            db.commit()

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

        return LoginResponse(
            status="success",
            statusCode=200,
            message="Login successful",
            data=issue_token_pair(user, db),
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
    request: RefreshTokenRequest | None = None,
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
        existing = db.query(TokenBlacklist).filter(TokenBlacklist.jti == jti).first()
        if not existing:
            db.add(TokenBlacklist(jti=jti, expires_at=expires_at))
            db.query(TokenBlacklist).filter(TokenBlacklist.expires_at < datetime.utcnow()).delete()

    if request and request.refresh_token:
        refresh_payload = decode_access_token(request.refresh_token)
        if refresh_payload and refresh_payload.get("type") == "refresh":
            refresh_jti = refresh_payload.get("jti")
            if refresh_jti:
                stored_refresh = db.query(RefreshToken).filter(RefreshToken.jti == refresh_jti).first()
                if stored_refresh and not stored_refresh.revoked_at:
                    stored_refresh.revoked_at = datetime.utcnow()

    db.commit()

    return {"status": "success", "statusCode": 200, "message": "Logged out successfully", "data": None, "errors": []}


@router.post("/refresh")
async def refresh_tokens(request: RefreshTokenRequest, db: Session = Depends(get_db)):
    payload = decode_access_token(request.refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token")

    refresh_jti = payload.get("jti")
    user_id = payload.get("sub")
    if not refresh_jti or not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token payload")

    stored_token = db.query(RefreshToken).filter(RefreshToken.jti == refresh_jti).first()
    if not stored_token or stored_token.revoked_at or stored_token.expires_at < datetime.utcnow():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token has been revoked or expired")

    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    if not user.status or not user.email_verified:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account is not active")

    new_access_token = create_access_token(data={"sub": str(user.id)})
    new_refresh_token = create_refresh_token(data={"sub": str(user.id)})
    new_refresh_payload = decode_access_token(new_refresh_token)
    if not new_refresh_payload:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to rotate refresh token")

    stored_token.revoked_at = datetime.utcnow()
    stored_token.replaced_by_jti = new_refresh_payload["jti"]
    db.add(
        RefreshToken(
            user_id=user.id,
            jti=new_refresh_payload["jti"],
            expires_at=datetime.utcfromtimestamp(new_refresh_payload["exp"]),
        )
    )
    db.query(RefreshToken).filter(RefreshToken.expires_at < datetime.utcnow()).delete()
    db.commit()

    return {
        "status": "success",
        "statusCode": 200,
        "message": "Token refreshed successfully",
        "data": RefreshTokenResponse(token=new_access_token, refresh_token=new_refresh_token),
        "errors": [],
    }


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

    if pwd == settings.DEFAULT_PASSWORD:
        return LoginResponse(status="error", statusCode=400, message="New password cannot be the default password.", data=None, errors=["Invalid password"])

    if verify_password(pwd, user.password_hash):
        return LoginResponse(status="error", statusCode=400, message="New password cannot be the same as the current password.", data=None, errors=["Invalid password"])

    user.password_hash = hash_password(pwd)
    user.requires_password_change = False
    user.otp_code = None
    user.otp_expires_at = None
    db.commit()

    return LoginResponse(
        status="success",
        statusCode=200,
        message="Password changed successfully",
        data=issue_token_pair(user, db),
        errors=[]
    )


@router.post("/register", response_model=LoginResponse)
async def register(request: RegisterRequest, http_request: Request, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(User.email == request.email).first()
    if existing_user:
        return LoginResponse(
            status="error",
            statusCode=400,
            message="Email already registered",
            data=None,
            errors=["Email already registered"]
        )

    user = User(
        name=request.name,
        email=request.email,
        password_hash=hash_password(request.password),
        status=False,
        email_verified=False,
        verification_token=secrets.token_urlsafe(32)
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    member_role = db.query(Role).filter(Role.name == "Member").first()
    if member_role:
        user_role = UserRole(user_id=user.id, role_id=member_role.id)
        db.add(user_role)

    db.commit()

    origin = http_request.headers.get("origin")
    background_tasks.add_task(
        email_service.send_verification_email,
        email=user.email,
        name=user.name,
        token=user.verification_token,
        base_url=origin
    )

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
        return {
            "status": "success",
            "statusCode": 200,
            "message": "If the email exists, a password reset link has been sent.",
            "data": None,
            "errors": []
        }

    reset_token = secrets.token_urlsafe(32)
    user.password_reset_token = reset_token
    user.password_reset_token_expires = datetime.utcnow() + timedelta(hours=24)
    db.commit()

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

    if not isinstance(new_password, str) or len(new_password) < 8 or not re.search(r"[A-Z]", new_password) or not re.search(r"\d", new_password) or not re.search(r"[!@#$%^&*(),.?\":{}|<>]", new_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 8 characters, with 1 uppercase, 1 number, and 1 special character."
        )

    if new_password == settings.DEFAULT_PASSWORD:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password cannot be the default password."
        )

    if verify_password(new_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password cannot be the same as the current password."
        )

    user.password_hash = hash_password(new_password)
    user.password_reset_token = None
    user.password_reset_token_expires = None
    user.requires_password_change = False
    db.commit()

    try:
        background_tasks.add_task(
            email_service.send_password_changed_email,
            email=user.email,
            name=user.name
        )
    except Exception as e:
        print(f"Failed to queue password changed email: {str(e)}")

    return success_response("Password has been reset successfully")
