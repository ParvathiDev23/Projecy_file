from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from backend.app.database.database import get_db
from backend.app.models.models import AlertItem
from backend.app.schemas.schemas import AlertResponse

router = APIRouter(prefix="/api/alerts", tags=["Emergency Alerts"])

@router.get("", response_model=List[AlertResponse])
def list_alerts(
    severity: Optional[str] = None,
    is_read: Optional[bool] = None,
    db: Session = Depends(get_db)
):
    query = db.query(AlertItem)
    if severity:
        query = query.filter(AlertItem.severity == severity)
    if is_read is not None:
        query = query.filter(AlertItem.is_read == is_read)
    return query.order_by(AlertItem.timestamp.desc()).limit(100).all()

@router.put("/{alert_id}/read")
def mark_alert_read(alert_id: str, db: Session = Depends(get_db)):
    alert = db.query(AlertItem).filter(AlertItem.alert_id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.is_read = True
    db.commit()
    return {"status": "success", "alert_id": alert_id, "is_read": True}

@router.put("/mark-all-read")
def mark_all_read(db: Session = Depends(get_db)):
    db.query(AlertItem).update({AlertItem.is_read: True})
    db.commit()
    return {"status": "success", "message": "All alerts marked as read."}
