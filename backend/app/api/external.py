import os
import subprocess
import json
import sys
from fastapi import APIRouter, Header, HTTPException, BackgroundTasks
from pydantic import BaseModel
from app.core.database import SessionLocal
from app.models.models import User
from app.core.security import hash_password
from datetime import datetime

router = APIRouter()

CRON_SECRET = os.getenv("CRON_SECRET", "tickmarks_cron_secure_99")

class SyncRequest(BaseModel):
    username: str
    password: str

class AttendanceRequest(BaseModel):
    username: str
    password: str

@router.post("/sync-greythr", include_in_schema=False)
async def trigger_sync(
    request: SyncRequest,
    background_tasks: BackgroundTasks, 
    x_cron_secret: str = Header(None)
):
    if x_cron_secret != CRON_SECRET:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    def run_full_sync(u, p):
        try:
            env = os.environ.copy()
            env["GREYTHR_USERNAME_SYNC"] = u
            env["GREYTHR_PASSWORD_SYNC"] = p
            # 1. Scrape
            print("Running scraper...")
            subprocess.run([sys.executable, "scrape_greythr.py"], env=env, capture_output=True, text=True)
            # 2. Sync
            print("Running sync...")
            subprocess.run([sys.executable, "sync_greythr_employees.py", "employees_deep.json"], capture_output=True, text=True)
        except Exception as e:
            print(f"Error during full sync: {e}")

    background_tasks.add_task(run_full_sync, request.username, request.password)
    return {"status": "success", "message": "Full sync task started in background"}

@router.post("/push-attendance", include_in_schema=False)
async def trigger_attendance(
    request: AttendanceRequest,
    background_tasks: BackgroundTasks, 
    x_cron_secret: str = Header(None)
):
    if x_cron_secret != CRON_SECRET:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    def run_attendance_task(username, password):
        try:
            env = os.environ.copy()
            env["GREYTHR_USERNAME"] = username
            env["GREYTHR_PASSWORD"] = password
            subprocess.run([sys.executable, "attendance_automation.py"], env=env, capture_output=True, text=True)
        except Exception as e:
            print(f"Error calling attendance script: {e}")

    background_tasks.add_task(run_attendance_task, request.username, request.password)
    return {"status": "success", "message": "Attendance push started in background"}

@router.get("/push-attendance-magic", include_in_schema=False)
async def trigger_attendance_magic(
    token: str,
    username: str,
    password: str,
    background_tasks: BackgroundTasks
):
    if token != CRON_SECRET:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    def run_attendance_task(u, p):
        try:
            env = os.environ.copy()
            env["GREYTHR_USERNAME"] = u
            env["GREYTHR_PASSWORD"] = p
            subprocess.run([sys.executable, "attendance_automation.py"], env=env, capture_output=True, text=True)
        except Exception as e:
            print(f"Error calling attendance script: {e}")

    background_tasks.add_task(run_attendance_task, username, password)
    return {"status": "success", "message": "Magic attendance push started"}
