from sqlalchemy.orm import Session
from app.models.models import Notification, User
from app.services.email_service import EmailService
import asyncio

email_service = EmailService()

async def create_notification(
    db: Session,
    user_id: int,
    title: str,
    message: str,
    type: str,
    link: str = None
) -> Notification:
    """Centralized notification creation that triggers both DB entry and Email."""
    
    # 1. Create DB Notification
    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        type=type,
        link=link
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    
    # 2. Trigger Email Notification (Asynchronous)
    user = db.query(User).filter(User.id == user_id).first()
    if user and user.email:
        try:
            # We use asyncio.create_task to avoid blocking the API response
            asyncio.create_task(
                email_service.send_general_notification_email(
                    email=user.email,
                    name=user.name,
                    title=title,
                    message=message,
                    link=link
                )
            )
        except Exception as e:
            print(f"Error triggering notification email: {e}")
            
    return notif
