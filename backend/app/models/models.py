from datetime import datetime
from sqlalchemy import Column, BigInteger, String, Boolean, DateTime, ForeignKey, Text, DECIMAL, Date, UniqueConstraint, CheckConstraint
from sqlalchemy.orm import relationship
from app.core.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), nullable=False, unique=True, index=True)
    username = Column(String(100), nullable=True, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)
    status = Column(Boolean, nullable=False, default=True)
    parent_id = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    email_verified = Column(Boolean, nullable=False, default=False)
    verification_token = Column(String(255), nullable=True)
    password_reset_token = Column(String(255), nullable=True)
    password_reset_token_expires = Column(DateTime, nullable=True)
    requires_password_change = Column(Boolean, nullable=False, default=False)
    otp_code = Column(String(6), nullable=True)
    otp_expires_at = Column(DateTime, nullable=True)
    timezone = Column(String(100), nullable=False, default="Asia/Kolkata")
    deleted_at = Column(DateTime, nullable=True) # For 30-day retention
    
    # greytHR Static Fields
    greythr_id = Column(String(50), nullable=True, unique=True, index=True)
    greythr_manager_id = Column(String(50), nullable=True)
    joining_date = Column(Date, nullable=True)
    department = Column(String(100), nullable=True)
    designation = Column(String(100), nullable=True)

    # Relationships
    manager = relationship("User", remote_side=[id], backref="subordinates")
    roles = relationship("Role", secondary="user_roles", back_populates="users")
    projects = relationship("Project", secondary="project_members", back_populates="members", overlaps="member_details")
    time_entries = relationship("TimeEntry", back_populates="user", foreign_keys="[TimeEntry.user_id]")
    managed_projects = relationship("Project", secondary="project_managers", back_populates="managers")

    def __repr__(self):
        return f"<User(id={self.id}, name='{self.name}', email='{self.email}')>"


class Role(Base):
    __tablename__ = "roles"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False, unique=True)

    # Relationships
    users = relationship("User", secondary="user_roles", back_populates="roles")

    def __repr__(self):
        return f"<Role(id={self.id}, name='{self.name}')>"


class UserRole(Base):
    __tablename__ = "user_roles"

    user_id = Column(BigInteger, ForeignKey("users.id"), primary_key=True)
    role_id = Column(BigInteger, ForeignKey("roles.id"), primary_key=True)

    def __repr__(self):
        return f"<UserRole(user_id={self.user_id}, role_id={self.role_id})>"


class Project(Base):
    __tablename__ = "projects"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    client = Column(String(255), nullable=False)
    status = Column(Boolean, nullable=False, default=True)
    reporting_area = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    icon = Column(Text, nullable=True)  # Store as base64 or emoji
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True) # For 30-day retention

    # Relationships
    managers = relationship("User", secondary="project_managers", back_populates="managed_projects")
    members = relationship("User", secondary="project_members", back_populates="projects", overlaps="member_details")
    member_details = relationship("ProjectMember", back_populates="project", cascade="all, delete-orphan", overlaps="members,projects")
    time_entries = relationship("TimeEntry", back_populates="project")

    def __repr__(self):
        return f"<Project(id={self.id}, name='{self.name}', client='{self.client}')>"


class ProjectManager(Base):
    __tablename__ = "project_managers"

    project_id = Column(BigInteger, ForeignKey("projects.id"), primary_key=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), primary_key=True)

    def __repr__(self):
        return f"<ProjectManager(project_id={self.project_id}, user_id={self.user_id})>"


class ProjectMember(Base):
    __tablename__ = "project_members"

    project_id = Column(BigInteger, ForeignKey("projects.id"), primary_key=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), primary_key=True)
    bill_rate = Column(DECIMAL(10, 2), nullable=True)

    project = relationship("Project", back_populates="member_details", overlaps="members,projects")
    user = relationship("User", overlaps="members,projects")

    def __repr__(self):
        return f"<ProjectMember(project_id={self.project_id}, user_id={self.user_id})>"


class TimeEntry(Base):
    __tablename__ = "time_entries"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False, index=True)
    project_id = Column(BigInteger, ForeignKey("projects.id"), nullable=True, index=True)
    activity_type = Column(String(50), nullable=True)
    work_date = Column(Date, nullable=False, index=True)
    hours = Column(DECIMAL(5, 2), nullable=False)
    notes = Column(Text, nullable=True)
    status = Column(String(20), nullable=False, default="PENDING", index=True)
    approved_by_id = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    approval_date = Column(DateTime, nullable=True)
    rejection_reason = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    resubmission_notes = Column(Text, nullable=True)
    late_entry_reason = Column(Text, nullable=True) # For Admin/Late entries

    # Relationships
    user = relationship("User", foreign_keys=[user_id], back_populates="time_entries")
    project = relationship("Project", back_populates="time_entries")
    approved_by = relationship("User", foreign_keys=[approved_by_id])
    comments = relationship("TimeEntryComment", back_populates="time_entry", cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint("hours >= 0 AND hours <= 24", name="check_hours_range"),
    )

    def __repr__(self):
        return f"<TimeEntry(id={self.id}, user_id={self.user_id}, date={self.work_date}, hours={self.hours})>"


class TimeEntryComment(Base):
    __tablename__ = "time_entry_comments"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    time_entry_id = Column(BigInteger, ForeignKey("time_entries.id"), nullable=False, index=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    comment = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    time_entry = relationship("TimeEntry", back_populates="comments")
    user = relationship("User")

    def __repr__(self):
        return f"<TimeEntryComment(id={self.id}, entry_id={self.time_entry_id}, user_id={self.user_id})>"


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    type = Column(String(50), nullable=True) # e.g., 'APPROVAL', 'REJECTION'
    is_read = Column(Boolean, default=False)
    is_cleared = Column(Boolean, default=False)
    link = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    user = relationship("User", backref="notifications")

    def __repr__(self):
        return f"<Notification(id={self.id}, user_id={self.user_id}, title='{self.title}')>"

class EmailQueue(Base):
    __tablename__ = "email_queue"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    recipient = Column(String(255), nullable=False)
    subject = Column(String(255), nullable=False)
    body_html = Column(Text, nullable=False)
    status = Column(String(20), default="PENDING", index=True) # PENDING, SENT, FAILED
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    sent_at = Column(DateTime, nullable=True)


class TokenBlacklist(Base):
    """
    Stores invalidated JWT IDs (jti) so logged-out tokens cannot be reused.
    Only the opaque jti claim is stored (not the raw token), so even if this
    table were compromised it reveals nothing usable.
    Expired rows are purged by the /cron/cleanup job.
    """
    __tablename__ = "token_blacklist"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    jti = Column(String(64), nullable=False, unique=True, index=True)  # JWT ID claim only
    expires_at = Column(DateTime, nullable=False)                       # Token's own expiry
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    def __repr__(self):
        return f"<TokenBlacklist(jti='{self.jti}', expires_at={self.expires_at})>"

class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False, index=True)
    jti = Column(String(64), nullable=False, unique=True, index=True)
    expires_at = Column(DateTime, nullable=False)
    revoked_at = Column(DateTime, nullable=True)
    replaced_by_jti = Column(String(64), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    user = relationship("User")

    def __repr__(self):
        return f"<RefreshToken(user_id={self.user_id}, jti='{self.jti}', expires_at={self.expires_at})>"

