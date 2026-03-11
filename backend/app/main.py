from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.core.config import settings
from app.api import auth, users, projects, time_entries, reports
from app.services.scheduler import start_scheduler, stop_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    print("Starting TimeTracker API...")
    start_scheduler()
    yield
    # Shutdown
    print("Shutting down TimeTracker API...")
    stop_scheduler()


app = FastAPI(
    title="Tickmarks TimeTracker API",
    description="Time tracking and management system for Tickmarks",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router, prefix="/api")
app.include_router(users.router, prefix="/api")
app.include_router(projects.router, prefix="/api")
app.include_router(time_entries.router, prefix="/api")
app.include_router(reports.router, prefix="/api")


@app.get("/")
async def root():
    return {"message": "TimeTracker API is running"}


@app.get("/health")
async def health():
    return {"status": "healthy"}


# Temporary endpoint to fix malformed password hash for admin user
@app.post("/api/reset-admin")
async def reset_admin_password():
    from app.core.database import SessionLocal
    from app.core.security import hash_password
    from app.models.models import User
    
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.email == "admin@tickmarks.com").first()
        if not admin:
            return {"message": "Admin user not found"}
        
        admin.password_hash = hash_password("Admin@123")
        admin.email_verified = True
        admin.status = True
        db.commit()
        return {"message": "Admin password reset successfully"}
    finally:
        db.close()


# Seed endpoint for initial setup
@app.post("/api/seed")
async def seed_database():
    from app.core.database import SessionLocal
    from app.core.security import hash_password
    from app.models.models import User, Role, UserRole, Project, ProjectMember
    
    db = SessionLocal()
    try:
        # Check if already seeded
        if db.query(Role).count() > 0:
            return {"message": "Database already seeded"}
        
        # Create roles
        admin_role = Role(name="Admin")
        manager_role = Role(name="Manager")
        member_role = Role(name="Member")
        db.add_all([admin_role, manager_role, member_role])
        db.commit()
        
        # Create admin user
        admin_user = User(
            name="Admin User",
            email="admin@tickmarks.com",
            password_hash=hash_password("Admin@123"),
            status=True,
            email_verified=True
        )
        db.add(admin_user)
        db.commit()
        db.refresh(admin_user)
        
        # Assign admin role
        admin_user_role = UserRole(user_id=admin_user.id, role_id=admin_role.id)
        db.add(admin_user_role)
        db.commit()
        
        # Create sample manager
        manager_user = User(
            name="John Manager",
            email="manager@tickmarks.com",
            password_hash=hash_password("Manager@123"),
            status=True,
            email_verified=True,
            parent_id=admin_user.id
        )
        db.add(manager_user)
        db.commit()
        db.refresh(manager_user)
        
        manager_user_role = UserRole(user_id=manager_user.id, role_id=manager_role.id)
        db.add(manager_user_role)
        db.commit()
        
        # Create sample employee
        employee_user = User(
            name="Jane Employee",
            email="employee@tickmarks.com",
            password_hash=hash_password("Employee@123"),
            status=True,
            email_verified=True,
            parent_id=manager_user.id
        )
        db.add(employee_user)
        db.commit()
        db.refresh(employee_user)
        
        employee_user_role = UserRole(user_id=employee_user.id, role_id=member_role.id)
        db.add(employee_user_role)
        db.commit()
        
        # Create sample project
        project = Project(
            name="Website Redesign",
            client="Acme Corp",
            status=True,
            manager_id=manager_user.id,
            reporting_area="Audit"
        )
        db.add(project)
        db.commit()
        db.refresh(project)
        
        # Add members to project
        pm1 = ProjectMember(project_id=project.id, user_id=manager_user.id)
        pm2 = ProjectMember(project_id=project.id, user_id=employee_user.id, bill_rate=75.00)
        db.add_all([pm1, pm2])
        db.commit()
        
        return {
            "message": "Database seeded successfully",
            "users": {
                "admin": {"email": "admin@tickmarks.com", "password": "Admin@123"},
                "manager": {"email": "manager@tickmarks.com", "password": "Manager@123"},
                "employee": {"email": "employee@tickmarks.com", "password": "Employee@123"}
            }
        }
    finally:
        db.close()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)



