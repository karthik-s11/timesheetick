from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import auth, notifications, projects, reports, time_entries, users, actions, support
from app.core.database import Base, engine
from app.core.responses import api_response, error_response
from app.api.users import generate_default_username

app = FastAPI(title="TimeTracker API")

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
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
    max_age=3600,
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc: RequestValidationError):
    validation_errors = []
    for err in exc.errors():
        location = " -> ".join(str(part) for part in err.get("loc", []))
        message = err.get("msg", "Invalid input")
        validation_errors.append(f"{location}: {message}" if location else message)

    return JSONResponse(
        status_code=422,
        content=api_response(
            status="error",
            status_code=422,
            message="Validation Error",
            data=None,
            errors=validation_errors,
        ),
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc: HTTPException):
    detail = exc.detail
    if isinstance(detail, list):
        errors = detail
        message = str(detail[0]) if detail else "Request failed"
    else:
        message = str(detail)
        errors = [message]

    return JSONResponse(
        status_code=exc.status_code,
        content=error_response(
            message,
            status_code=exc.status_code,
            errors=errors,
        ),
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content=error_response(
            "Internal server error",
            status_code=500,
            errors=[str(exc)],
        ),
    )


app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(users.router, prefix="/api/users", tags=["Users"])
app.include_router(projects.router, prefix="/api/projects", tags=["Projects"])
app.include_router(time_entries.router, prefix="/api/time-entries", tags=["Time Entries"])
app.include_router(reports.router, prefix="/api/reports", tags=["Reports"])
app.include_router(notifications.router, prefix="/api/notifications", tags=["Notifications"])
app.include_router(actions.router, prefix="/api/actions", tags=["Magic Links"])
app.include_router(support.router, prefix="/api/support", tags=["Support"])


@app.on_event("startup")
async def startup_event():
    try:
        print("Starting TimeTracker API...")
        print(
            f"Environment: "
            f"{__import__('app.core.config', fromlist=['settings']).settings.ENVIRONMENT}"
        )

        if engine:
            Base.metadata.create_all(bind=engine)
            print("Database tables initialized")

            from sqlalchemy import inspect, text

            with engine.begin() as connection:
                inspector = inspect(engine)
                user_columns = [col["name"] for col in inspector.get_columns("users")]

                if "password_reset_token" not in user_columns:
                    try:
                        connection.execute(
                            text("ALTER TABLE users ADD COLUMN password_reset_token VARCHAR(255)")
                        )
                        print("Added password_reset_token column")
                    except Exception as exc:
                        print(f"password_reset_token column: {exc}")

                if "password_reset_token_expires" not in user_columns:
                    try:
                        connection.execute(
                            text(
                                "ALTER TABLE users ADD COLUMN password_reset_token_expires TIMESTAMP"
                            )
                        )
                        print("Added password_reset_token_expires column")
                    except Exception as exc:
                        print(f"password_reset_token_expires column: {exc}")

                if "username" not in user_columns:
                    try:
                        connection.execute(
                            text("ALTER TABLE users ADD COLUMN username VARCHAR(100)")
                        )
                        print("Added username column")
                    except Exception as exc:
                        print(f"username column: {exc}")

                if "deleted_at" not in user_columns:
                    try:
                        connection.execute(
                            text("ALTER TABLE users ADD COLUMN deleted_at TIMESTAMP")
                        )
                        print("Added deleted_at column to users")
                    except Exception as exc:
                        print(f"deleted_at column (users): {exc}")

                if "timezone" not in user_columns:
                    try:
                        connection.execute(
                            text("ALTER TABLE users ADD COLUMN timezone VARCHAR(100) DEFAULT 'Asia/Kolkata'")
                        )
                        print("Added timezone column to users")
                    except Exception as exc:
                        print(f"timezone column (users): {exc}")

                project_columns = [col["name"] for col in inspector.get_columns("projects")]
                if "deleted_at" not in project_columns:
                    try:
                        connection.execute(
                            text("ALTER TABLE projects ADD COLUMN deleted_at TIMESTAMP")
                        )
                        print("Added deleted_at column to projects")
                    except Exception as exc:
                        print(f"deleted_at column (projects): {exc}")

                if "description" not in project_columns:
                    try:
                        connection.execute(
                            text("ALTER TABLE projects ADD COLUMN description TEXT")
                        )
                        print("Added description column to projects")
                    except Exception as exc:
                        print(f"description column (projects): {exc}")

                if "icon" not in project_columns:
                    try:
                        connection.execute(
                            text("ALTER TABLE projects ADD COLUMN icon TEXT")
                        )
                        print("Added icon column to projects")
                    except Exception as exc:
                        print(f"icon column (projects): {exc}")

                try:
                    connection.execute(
                        text(
                            "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_username "
                            "ON users (username)"
                        )
                    )
                    print("Ensured ix_users_username exists")
                except Exception as exc:
                    print(f"username index: {exc}")

                try:
                    existing_users = connection.execute(
                        text(
                            "SELECT id, email FROM users "
                            "WHERE username IS NULL OR TRIM(username) = '' "
                            "ORDER BY id"
                        )
                    ).fetchall()
                    for user_id, email in existing_users:
                        generated_username = generate_default_username(email, user_id)
                        connection.execute(
                            text(
                                "UPDATE users "
                                "SET username = :username "
                                "WHERE id = :user_id"
                            ),
                            {"username": generated_username, "user_id": user_id},
                        )
                    if existing_users:
                        print(f"Backfilled usernames for {len(existing_users)} users")
                except Exception as exc:
                    print(f"username backfill: {exc}")

                time_entry_columns = [
                    col["name"] for col in inspector.get_columns("time_entries")
                ]

                if "activity_type" not in time_entry_columns:
                    try:
                        connection.execute(
                            text("ALTER TABLE time_entries ADD COLUMN activity_type VARCHAR(50)")
                        )
                        print("Added activity_type column")
                    except Exception as exc:
                        print(f"activity_type column: {exc}")

                if "late_entry_reason" not in time_entry_columns:
                    try:
                        connection.execute(
                            text("ALTER TABLE time_entries ADD COLUMN late_entry_reason TEXT")
                        )
                        print("Added late_entry_reason column")
                    except Exception as exc:
                        print(f"late_entry_reason column: {exc}")

                # Only run the alter column statement if the project_id column is currently NOT nullable
                cols = inspector.get_columns("time_entries")
                project_id_col = next((col for col in cols if col["name"] == "project_id"), None)
                if project_id_col and not project_id_col.get("nullable", True):
                    try:
                        connection.execute(
                            text("ALTER TABLE time_entries ALTER COLUMN project_id DROP NOT NULL")
                        )
                        print("Updated time_entries.project_id to allow null values")
                    except Exception as exc:
                        print(f"project_id nullable update: {exc}")
                else:
                    print("time_entries.project_id is already nullable or column not found (skipping ALTER)")
        else:
            print("Skipping database initialization - engine not available")

        print("API startup completed successfully")
    except Exception as exc:
        print(f"Database initialization error during startup: {exc}")
        import traceback

        traceback.print_exc()


@app.on_event("shutdown")
async def shutdown_event():
    print("Shutting down TimeTracker API...")


@app.get("/", include_in_schema=False)
def read_root():
    return {"status": "online", "message": "TimeTracker API"}


@app.get("/health", include_in_schema=False)
def health_check():
    from app.core.database import engine as db_engine
    from sqlalchemy import text
    
    db_status = "unhealthy"
    try:
        if db_engine:
            with db_engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            db_status = "healthy"
        else:
            db_status = "not_configured"
    except Exception as e:
        db_status = f"unhealthy: {str(e)}"
        
    return {
        "status": "healthy" if db_status == "healthy" else "degraded",
        "message": "API is running",
        "database": db_status,
    }
