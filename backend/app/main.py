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
    """
    Run schema migrations at startup.

    Render's free-tier Postgres can drop idle SSL connections during a cold
    start.  We retry the whole block up to MAX_RETRIES times so that a
    transient network hiccup never prevents the API from coming up.
    Each ALTER TABLE runs in its own short-lived connection so that one
    failure cannot roll back the others.
    """
    import asyncio
    import time

    MAX_RETRIES = 4
    BASE_DELAY  = 2   # seconds (doubles each retry: 2, 4, 8)

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            print(f"Starting TimeTracker API... (attempt {attempt}/{MAX_RETRIES})")
            print(
                f"Environment: "
                f"{__import__('app.core.config', fromlist=['settings']).settings.ENVIRONMENT}"
            )

            if not engine:
                print("Skipping database initialization - engine not available")
                break

            # ── Helper: run one DDL statement, ignore if column already exists ──
            def safe_alter(ddl: str, label: str):
                try:
                    with engine.begin() as conn:
                        conn.execute(text(ddl))
                    print(f"  ✓ {label}")
                except Exception as exc:
                    # Column already exists or other non-fatal error
                    print(f"  · {label}: {exc}")

            # ── Step 1: Create all ORM-mapped tables (idempotent) ─────────────
            Base.metadata.create_all(bind=engine)
            print("Database tables initialized")

            from sqlalchemy import inspect, text

            # ── Step 2: users table migrations ────────────────────────────────
            with engine.connect() as conn:
                user_columns = {col["name"] for col in inspect(engine).get_columns("users")}

            safe_alter("ALTER TABLE users ADD COLUMN IF NOT EXISTS password_reset_token VARCHAR(255)",
                       "password_reset_token column")
            safe_alter("ALTER TABLE users ADD COLUMN IF NOT EXISTS password_reset_token_expires TIMESTAMP",
                       "password_reset_token_expires column")
            safe_alter("ALTER TABLE users ADD COLUMN IF NOT EXISTS username VARCHAR(100)",
                       "username column")
            safe_alter("ALTER TABLE users ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMP",
                       "deleted_at column (users)")
            safe_alter("ALTER TABLE users ADD COLUMN IF NOT EXISTS timezone VARCHAR(100) DEFAULT 'Asia/Kolkata'",
                       "timezone column (users)")

            # ── Step 3: projects table migrations ─────────────────────────────
            safe_alter("ALTER TABLE projects ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMP",
                       "deleted_at column (projects)")
            safe_alter("ALTER TABLE projects ADD COLUMN IF NOT EXISTS description TEXT",
                       "description column (projects)")
            safe_alter("ALTER TABLE projects ADD COLUMN IF NOT EXISTS icon TEXT",
                       "icon column (projects)")

            # ── Step 4: username unique index ─────────────────────────────────
            safe_alter("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_username ON users (username)",
                       "ix_users_username index")

            # ── Step 5: backfill usernames for existing users ─────────────────
            try:
                with engine.begin() as conn:
                    existing_users = conn.execute(
                        text("SELECT id, email FROM users WHERE username IS NULL OR TRIM(username) = '' ORDER BY id")
                    ).fetchall()
                    for user_id, email in existing_users:
                        generated_username = generate_default_username(email, user_id)
                        conn.execute(
                            text("UPDATE users SET username = :username WHERE id = :user_id"),
                            {"username": generated_username, "user_id": user_id},
                        )
                    if existing_users:
                        print(f"  ✓ Backfilled usernames for {len(existing_users)} users")
            except Exception as exc:
                print(f"  · username backfill: {exc}")

            # ── Step 6: time_entries table migrations ─────────────────────────
            safe_alter("ALTER TABLE time_entries ADD COLUMN IF NOT EXISTS activity_type VARCHAR(50)",
                       "activity_type column")
            safe_alter("ALTER TABLE time_entries ADD COLUMN IF NOT EXISTS late_entry_reason TEXT",
                       "late_entry_reason column")

            # Make project_id nullable if it isn't already (uses IF EXISTS guard via exception)
            try:
                with engine.connect() as conn:
                    cols = inspect(engine).get_columns("time_entries")
                    project_id_col = next((c for c in cols if c["name"] == "project_id"), None)

                if project_id_col and not project_id_col.get("nullable", True):
                    safe_alter("ALTER TABLE time_entries ALTER COLUMN project_id DROP NOT NULL",
                               "time_entries.project_id → nullable")
                else:
                    print("  · time_entries.project_id is already nullable (skipping ALTER)")
            except Exception as exc:
                print(f"  · project_id nullable check: {exc}")

            print("API startup completed successfully")
            break  # ← success, exit retry loop

        except Exception as exc:
            print(f"Database initialization error during startup (attempt {attempt}): {exc}")
            import traceback
            traceback.print_exc()

            if attempt < MAX_RETRIES:
                delay = BASE_DELAY ** attempt   # 2, 4, 8 seconds
                print(f"Retrying in {delay}s…")
                # Dispose the pool so we get fresh connections on next attempt
                try:
                    engine.dispose()
                except Exception:
                    pass
                time.sleep(delay)
            else:
                print("Max retries reached. API will start but some migrations may be incomplete.")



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
