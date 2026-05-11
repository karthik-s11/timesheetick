from sqlalchemy.orm import Session
from app.models.models import Notification, User
from app.services.email_service import EmailService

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
    
    # 2. Queue Email Notification (write to EmailQueue table)
    user = db.query(User).filter(User.id == user_id).first()
    if user and user.email:
        try:
            await email_service.send_general_notification_email(
                email=user.email,
                name=user.name,
                title=title,
                message=message,
                link=link
            )
        except Exception as e:
            print(f"Error queuing notification email: {e}")
            
    return notif
