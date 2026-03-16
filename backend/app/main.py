from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.api import auth, users, projects, time_entries, reports
from app.core.database import engine, Base

app = FastAPI(title="TimeTracker API")

# CORS configuration - allow Vercel frontend and localhost for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://timesheetick.vercel.app",
        "http://localhost:3000",
        "http://localhost:8000",
        "*"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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
    """Test database connection on startup"""
    try:
        # Try to create all tables (idempotent - won't fail if they exist)
        Base.metadata.create_all(bind=engine)
        print("✓ Database tables initialized successfully")
    except Exception as e:
        print(f"✗ Database connection failed: {str(e)}")
        import traceback
        traceback.print_exc()

@app.get("/")
def read_root():
    return {"status": "online", "message": "TimeTracker API"}

# Health check endpoint
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "message": "API is running"
    }

