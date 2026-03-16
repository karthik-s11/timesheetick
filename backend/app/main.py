from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.api import auth, users, projects, time_entries, reports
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

@app.on_event("startup")
async def startup_event():
    """Initialize database on startup (non-blocking)"""
    try:
        if engine:
            Base.metadata.create_all(bind=engine)
            print("✓ Database tables initialized")
        else:
            print("⚠ Skipping database initialization - engine not available")
    except Exception as e:
        print(f"✗ Database initialization error during startup: {str(e)}")
        # Don't crash the app, just log the error
        import traceback
        traceback.print_exc()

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

