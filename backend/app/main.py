from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.api import auth, users, projects, time_entries, reports, notifications
from app.core.database import engine, Base

app = FastAPI(title="TimeTracker API")

# CORS configuration - specific origins to prevent browser blocking
origins = [
    "https://timesheetick.vercel.app",
    "https://ticksheet-app.netlify.app",
    "http://localhost:3000",
    "http://localhost:8000",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:8000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["*"],
    max_age=600,
)

# Custom handler to force 422 errors into your specific format
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "status": "error",
            "statusCode": 422,
            "message": "Validation Error",
            "data": None,
            "errors": exc.errors()
        },
    )

app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(users.router, prefix="/api/users", tags=["Users"])
app.include_router(projects.router, prefix="/api/projects", tags=["Projects"])
app.include_router(time_entries.router, prefix="/api/time-entries", tags=["Time Entries"])
app.include_router(reports.router, prefix="/api/reports", tags=["Reports"])
app.include_router(notifications.router, prefix="/api/notifications", tags=["Notifications"])

@app.on_event("startup")
async def startup_event():
    """Initialize database on startup (non-blocking)"""
    try:
        print("🚀 Starting TimeTracker API...")
        print(f"📊 Environment: {__import__('app.core.config', fromlist=['settings']).settings.ENVIRONMENT}")
        
        if engine:
            # Create all tables defined in models
            Base.metadata.create_all(bind=engine)
            print("✓ Database tables initialized")
            
            # Ensure critical columns exist (for migrations)
            from sqlalchemy import text, inspect
            
            with engine.begin() as connection:
                # Check if columns exist before adding them
                inspector = inspect(engine)
                columns = [col['name'] for col in inspector.get_columns('users')]
                
                if 'password_reset_token' not in columns:
                    try:
                        connection.execute(text(
                            "ALTER TABLE users ADD COLUMN password_reset_token VARCHAR(255)"
                        ))
                        print("✓ Added password_reset_token column")
                    except Exception as e:
                        print(f"⚠ password_reset_token column: {str(e)}")
                
                if 'password_reset_token_expires' not in columns:
                    try:
                        connection.execute(text(
                            "ALTER TABLE users ADD COLUMN password_reset_token_expires TIMESTAMP"
                        ))
                        print("✓ Added password_reset_token_expires column")
                    except Exception as e:
                        print(f"⚠ password_reset_token_expires column: {str(e)}")
        else:
            print("⚠ Skipping database initialization - engine not available")
        
        print("✓ API startup completed successfully")
    except Exception as e:
        print(f"✗ Database initialization error during startup: {str(e)}")
        # Don't crash the app, just log the error
        import traceback
        traceback.print_exc()

@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    print("🛑 Shutting down TimeTracker API...")

@app.get("/")
def read_root():
    return {"status": "online", "message": "TimeTracker API"}

# Health check endpoint
@app.get("/health")
def health_check():
    from app.core.database import engine
    db_status = "healthy" if engine else "not_configured"
    return {
        "status": "healthy",
        "message": "API is running",
        "database": db_status
    }

