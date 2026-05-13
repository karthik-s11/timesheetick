from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session
from app.schemas.schemas import FeedbackCreate, APIResponse
from app.services.email_service import email_service
from app.services.ai_service import ai_service
from app.core.database import get_db
from app.models.models import User

router = APIRouter()

async def process_ai_feedback(name: str, email: str, category: str, message: str, is_admin: bool):
    """Generate and send AI response in background."""
    print(f"DEBUG: Processing AI feedback for {email} (is_admin={is_admin})")
    try:
        ai_message = await ai_service.generate_feedback_response(name, category, message, is_admin)
        if ai_message:
            print(f"DEBUG: AI response generated, queuing email to {email}")
            await email_service.send_ai_feedback_response(email, name, ai_message)
        else:
            print(f"DEBUG: AI service returned no message (check API key or limits)")
    except Exception as e:
        print(f"DEBUG: AI process_ai_feedback failed: {e}")

@router.post("/feedback", response_model=APIResponse, include_in_schema=False)
async def submit_feedback(
    request: FeedbackCreate, 
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Submit support request or feedback."""
    # Check if user is an admin
    user = db.query(User).filter(User.email == request.email).first()
    is_admin = False
    if user:
        is_admin = any(role.name == "Admin" for role in user.roles)

    success = await email_service.send_support_feedback_email(
        name=request.name,
        email=request.email,
        category=request.category,
        message=request.message
    )
    
    if success:
        # Trigger AI response in background
        background_tasks.add_task(
            process_ai_feedback,
            request.name,
            request.email,
            request.category,
            request.message,
            is_admin
        )
    
    if not success:
        return APIResponse(
            status="error",
            statusCode=500,
            message="Failed to send feedback email. Please try again later.",
            data=None,
            errors=["Email delivery failure"]
        )
        
    return APIResponse(
        status="success",
        statusCode=200,
        message="Feedback submitted successfully. Thank you!",
        data=None,
        errors=[]
    )
