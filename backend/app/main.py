from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
# Import your routers here
from app.api import auth, users, projects, time_entries

app = FastAPI(title="TimeTracker API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# This is the part that was missing
app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(projects.router, prefix="/api/projects", tags=["projects"])
app.include_router(time_entries.router, prefix="/api/time-entries", tags=["time-entries"])

@app.get("/")
def read_root():
    return {"status": "online", "message": "TimeTracker API"}

@app.get("/api/health")
def health_check():
    return {"status": "healthy"}
