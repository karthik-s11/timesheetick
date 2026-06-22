from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from app.core.config import settings

# Initialize database connection safely
engine = None
SessionLocal = None

try:
    if settings.DATABASE_URL:
        # ── Connection arguments ──────────────────────────────────────────────
        # TCP keepalives prevent Render (and most cloud networks) from silently
        # dropping idle SSL connections, which causes the notorious
        # "SSL connection has been closed unexpectedly" OperationalError.
        #
        #   keepalives_idle   = send first keepalive probe after 30 s of idle
        #   keepalives_interval = re-probe every 10 s if no ack received
        #   keepalives_count  = declare the connection dead after 5 missed probes
        #   connect_timeout   = abort a new connection attempt after 10 s
        _connect_args = {
            "connect_timeout": 10,
            "keepalives": 1,
            "keepalives_idle": 30,
            "keepalives_interval": 10,
            "keepalives_count": 5,
        }

        engine = create_engine(
            settings.DATABASE_URL.replace("postgres://", "postgresql://"),
            # Validate connections before use — returns a dead connection to the
            # pool immediately rather than handing it to application code.
            pool_pre_ping=True,
            # Recycle connections every 10 minutes (shorter than Render's idle
            # timeout) so the pool never hands out a stale connection.
            pool_recycle=600,
            # Pool sizing for Render's free tier (1 CPU, limited DB connections)
            pool_size=5,
            max_overflow=2,
            pool_timeout=30,
            connect_args=_connect_args,
            echo=settings.ENVIRONMENT == "development",
        )
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        print("Database engine initialized")
    else:
        print("DATABASE_URL not configured - API will run but database features unavailable")
except Exception as e:
    print(f"Database initialization error: {str(e)}")
    print("  API will still start but database operations will fail")

Base = declarative_base()


def get_db():
    if SessionLocal is None:
        raise RuntimeError("Database not configured. Set DATABASE_URL environment variable.")
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
