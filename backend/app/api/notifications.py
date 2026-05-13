from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.api.auth import get_current_user
from app.models.models import User, Notification
from app.schemas.schemas import NotificationResponse, NotificationSummary, APIResponse

router = APIRouter()

@router.get("", response_model=APIResponse)
async def list_notifications(
    include_cleared: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get notifications for the current user."""
    query = db.query(Notification).filter(Notification.user_id == current_user.id)
    
    if not include_cleared:
        query = query.filter(Notification.is_cleared == False)
        
    notifications = query.order_by(Notification.created_at.desc()).limit(100).all()
    
    unread_count = db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_read == False,
        Notification.is_cleared == False
    ).count()
    
    data = {
        "notifications": [
            {
                "id": n.id,
                "user_id": n.user_id,
                "title": n.title,
                "message": n.message,
                "type": n.type,
                "is_read": n.is_read,
                "is_cleared": n.is_cleared,
                "link": n.link,
                "created_at": n.created_at
            } for n in notifications
        ],
        "unread_count": unread_count
    }
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "Notifications retrieved",
        "data": data,
        "errors": []
    }

@router.post("/clear-all", response_model=APIResponse)
async def clear_all_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Soft-clear all notifications (hide from dropdown but keep in DB)."""
    db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_cleared == False
    ).update({"is_cleared": True, "is_read": True})
    
    db.commit()
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "All notifications cleared from dropdown",
        "data": None,
        "errors": []
    }

@router.delete("/cleanup", response_model=APIResponse)
async def cleanup_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete notifications older than 7 days for current user."""
    from datetime import datetime, timedelta
    cutoff = datetime.utcnow() - timedelta(days=7)
    
    db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.created_at < cutoff
    ).delete()
    
    db.commit()
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "Old notifications cleaned up",
        "data": None,
        "errors": []
    }

@router.patch("/{notification_id}/read", response_model=APIResponse)
async def mark_as_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Mark a specific notification as read."""
    notification = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.user_id == current_user.id
    ).first()
    
    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found")
    
    notification.is_read = True
    db.commit()
    
    return {
        "status": "success",
        "statusCode": 200,
        "message": "Notification marked as read",
        "data": None,
        "errors": []
    }
