from datetime import datetime, timedelta
import datetime as dt_module
from typing import Optional, List, Dict
from jose import jwt
from app.core.config import settings

class EmailService:
    def __init__(self):
        self.host = settings.SMTP_HOST
        self.port = settings.SMTP_PORT
        self.username = settings.SMTP_USER
        self.password = settings.SMTP_PASSWORD
        self.from_email = settings.SMTP_FROM
        self.frontend_url = settings.FRONTEND_URL
        self.backend_url = settings.BACKEND_URL
        self.action_secret = settings.ACTION_SECRET_KEY
        self.algorithm = settings.ALGORITHM

    def get_frontend_url(self, override: Optional[str] = None) -> str:
        """Get the frontend URL, optionally overridden by a dynamic origin (e.g., localhost:3000)."""
        if override:
            return override.rstrip('/')
        return self.frontend_url

    def _generate_action_token(self, payload: dict, expires_at: Optional[datetime] = None, expires_in_hours: int = 48) -> str:
        """Generate a signed JWT token for email actions."""
        to_encode = payload.copy()
        if expires_at:
            expire = expires_at
        else:
            expire = datetime.utcnow() + timedelta(hours=expires_in_hours)
        to_encode.update({"exp": expire})
        return jwt.encode(to_encode, self.action_secret, algorithm=self.algorithm)

    def _get_deadline_expiry(self, work_date: dt_module.date, emp_timezone: str = "Asia/Kolkata") -> datetime:
        """Calculate the next Monday 23:59:59 based on the work date's week."""
        try:
            import pytz
            tz_str = emp_timezone if emp_timezone else "Asia/Kolkata"
            tz = pytz.timezone(tz_str)
            
            # Convert date to a datetime at start of day in user's timezone
            local_dt = tz.localize(datetime.combine(work_date, datetime.min.time()))
            
            # Find the Monday of the FOLLOWING week
            days_until_monday = (7 - local_dt.weekday()) % 7
            if days_until_monday == 0: days_until_monday = 7 
            
            deadline_date = local_dt + timedelta(days=days_until_monday)
            deadline_eod = deadline_date.replace(hour=23, minute=59, second=59)
            
            return deadline_eod.astimezone(pytz.UTC).replace(tzinfo=None)
        except Exception as e:
            print(f"Timezone error ({emp_timezone}): {e}. Falling back to default deadline.")
            # Fallback: Default to 7 days from now at EOD
            return datetime.utcnow() + timedelta(days=7)

    async def send_email(
        self,
        to_email: str,
        subject: str,
        html_content: str,
        text_content: Optional[str] = None
    ) -> bool:
        """Queue an email in the database to be sent by the Google Apps Script relay."""
        from app.core.database import SessionLocal
        from app.models.models import EmailQueue
        
        db = SessionLocal()
        try:
            new_email = EmailQueue(
                recipient=to_email,
                subject=subject,
                body_html=html_content,
                status="PENDING"
            )
            db.add(new_email)
            db.commit()
            print(f"Email queued in DB for {to_email}: {subject}")
            return True
        except Exception as e:
            print(f"Failed to queue email: {e}")
            db.rollback()
            return False
        finally:
            db.close()

    async def send_verification_email(self, email: str, name: str, token: str, base_url: Optional[str] = None) -> bool:
        """Send email verification link."""
        f_url = self.get_frontend_url(base_url)
        verification_url = f"{f_url}/verify-email?token={token}"
        
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Welcome to Tickmarks TimeTracker</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {name},</p>
                <p style="font-size: 16px; color: #334155;">Thank you for registering with Tickmarks TimeTracker. Please verify your email address by clicking the button below:</p>
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{verification_url}" style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); color: white; padding: 15px 40px; text-decoration: none; border-radius: 8px; font-weight: bold; display: inline-block;">Verify Email Address</a>
                </div>
                <p style="font-size: 14px; color: #64748b;">Or copy and paste this link into your browser:</p>
                <p style="font-size: 12px; color: #0d9488; word-break: break-all;">{verification_url}</p>
                <p style="font-size: 14px; color: #64748b; margin-top: 30px;">This link will expire in 24 hours. If you did not create an account, you can safely ignore this email.</p>
            </div>
            <div style="text-align: center; padding: 20px; color: #94a3b8; font-size: 12px;">
                <p>&copy; {datetime.now().year} Tickmarks. All rights reserved.</p>
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=email, subject="Verify Your Email - Tickmarks TimeTracker", html_content=html_content)

    async def send_otp_email(self, email: str, name: str, otp: str) -> bool:
        """Send 6-digit OTP for first-time password changes."""
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Security Verification</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {name},</p>
                <p style="font-size: 16px; color: #334155;">To complete your first-time secure login and set your new password, please use the following 6-digit code:</p>
                <div style="text-align: center; margin: 30px 0;">
                    <div style="background: #ffffff; border: 2px dashed #0891b2; color: #0f172a; padding: 20px 40px; font-size: 32px; letter-spacing: 8px; font-weight: bold; display: inline-block; border-radius: 8px;">
                        {otp}
                    </div>
                </div>
                <p style="font-size: 14px; color: #64748b; margin-top: 30px;">This code is valid for 10 minutes. Do not share this code with anyone.</p>
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=email, subject="Your Login Verification Code", html_content=html_content)

    async def send_password_reset_email(self, email: str, name: str, token: str, base_url: Optional[str] = None) -> bool:
        """Send password reset link."""
        f_url = self.get_frontend_url(base_url)
        reset_url = f"{f_url}/reset-password?token={token}"
        
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Password Reset Request</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {name},</p>
                <p style="font-size: 16px; color: #334155;">We received a request to reset your password. Click the button below to create a new password:</p>
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{reset_url}" style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); color: white; padding: 15px 40px; text-decoration: none; border-radius: 8px; font-weight: bold; display: inline-block;">Reset Password</a>
                </div>
                <p style="font-size: 14px; color: #64748b;">Or copy and paste this link into your browser:</p>
                <p style="font-size: 12px; color: #0d9488; word-break: break-all;">{reset_url}</p>
                <p style="font-size: 14px; color: #64748b; margin-top: 30px;"><strong>Important:</strong> This link will expire in 24 hours. If you did not request a password reset, please ignore this email or contact support.</p>
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=email, subject="Password Reset Request - Tickmarks TimeTracker", html_content=html_content)

    async def send_password_changed_email(self, email: str, name: str) -> bool:
        """Notify user that their password has been successfully changed."""
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: #0f172a; padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Password Changed</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px; border: 1px solid #e2e8f0;">
                <p style="font-size: 16px; color: #334155;">Hello {name},</p>
                <p style="font-size: 16px; color: #334155;">This is a security notification to inform you that your password for Tickmarks TimeTracker was successfully changed on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} UTC.</p>
                <div style="background: #fffbeb; border-left: 4px solid #f59e0b; padding: 15px; margin: 20px 0; border-radius: 4px;">
                    <p style="margin: 0; color: #b45309; font-weight: bold;">Didn't do this?</p>
                    <p style="margin: 5px 0 0 0; color: #92400e; font-size: 14px;">If you did not change your password, please contact your administrator immediately and use the "Forgot Password" link to secure your account.</p>
                </div>
                <p style="font-size: 14px; color: #64748b;">If you made this change, you can safely ignore this email.</p>
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=email, subject="Security Alert: Password Changed - Tickmarks", html_content=html_content)

    async def send_timesheet_submission_notification(self, manager_email: str, manager_name: str, employee_name: str, project_name: str, total_hours: float, entry_id: Optional[int] = None, notes: Optional[str] = None, manager_id: Optional[int] = None, work_date: Optional[dt_module.date] = None, emp_timezone: str = "Asia/Kolkata", is_activity: bool = False) -> bool:
        """Alert the project manager when a timesheet is submitted with quick action links."""
        magic_links_html = ""
        if entry_id and manager_id:
            # Synchronize link expiry with the Monday EOD deadline
            if work_date:
                deadline = self._get_deadline_expiry(work_date, emp_timezone)
            else:
                deadline = datetime.utcnow() + timedelta(hours=48)

            approve_token = self._generate_action_token({"action": "APPROVE_ENTRY", "id": entry_id, "manager_id": manager_id}, expires_at=deadline)
            reject_token = self._generate_action_token({"action": "REJECT_ENTRY", "id": entry_id, "manager_id": manager_id}, expires_at=deadline)
            
            approve_url = f"{self.backend_url}/api/actions/approve?token={approve_token}"
            reject_url = f"{self.backend_url}/api/actions/reject?token={reject_token}"
            
            magic_links_html = f"""
            <div style="text-align: center; margin: 30px 0;">
                <a href="{approve_url}" style="background: #10b981; color: white; padding: 12px 25px; text-decoration: none; border-radius: 6px; font-weight: bold; margin-right: 10px; display: inline-block;">Approve Entry</a>
                <a href="{reject_url}" style="background: #ef4444; color: white; padding: 12px 25px; text-decoration: none; border-radius: 6px; font-weight: bold; display: inline-block;">Reject Entry</a>
            </div>
            <p style="text-align: center; font-size: 11px; color: #94a3b8; margin-top: 10px;">(Magic links expire on the following Monday at EOD. No login required.)</p>
            """
            
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">New Timesheet Submission</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {manager_name},</p>
                <p style="font-size: 16px; color: #334155;"><strong>{employee_name}</strong> has submitted a new timesheet entry for your review.</p>
                
                <div style="background: white; padding: 20px; border-radius: 8px; margin: 20px 0; border: 1px solid #e2e8f0;">
                    <p style="margin: 5px 0; color: #64748b;"><strong>Employee:</strong> {employee_name}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>{'Activity Type' if is_activity else 'Project'}:</strong> {project_name}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Total Hours:</strong> {total_hours}h</p>
                    {f'<p style="margin: 5px 0; color: #64748b;"><strong>Notes:</strong> {notes}</p>' if notes else ''}
                </div>
                
                {magic_links_html}
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=manager_email, subject=f"Timesheet Submission: {employee_name} - {project_name}", html_content=html_content)

    async def send_timesheet_submission_receipt(self, employee_email: str, employee_name: str, project_name: str, total_hours: float, notes: Optional[str] = None, work_date: Optional[dt_module.date] = None) -> bool:
        """Send a receipt email to the employee confirming their timesheet submission."""
        notes_html = ""
        if notes:
            notes_html = f"""
            <div style="background: #f1f5f9; padding: 15px; border-left: 4px solid #cbd5e1; margin-bottom: 20px;">
                <p style="margin: 0; font-size: 14px; color: #475569; font-style: italic;">"{notes}"</p>
            </div>
            """
        date_str = work_date.isoformat() if work_date else "N/A"
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Submission Receipt</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {employee_name},</p>
                <p style="font-size: 16px; color: #334155;">Your timesheet entry has been successfully submitted and is now pending approval.</p>
                {notes_html}
                <div style="background: white; padding: 20px; border-radius: 8px; margin: 20px 0; border: 1px solid #e2e8f0;">
                    <p style="margin: 5px 0; color: #64748b;"><strong>Project:</strong> {project_name}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Date:</strong> {date_str}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Hours:</strong> {total_hours}h</p>
                    <p style="margin: 5px 0; color: #f59e0b; font-weight: bold;"><strong>Status:</strong> PENDING</p>
                </div>
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=employee_email, subject=f"Timesheet Submitted: {project_name} ({total_hours}h)", html_content=html_content)

    async def send_account_created_email(self, employee_email: str, employee_name: str, username: str, temporary_password: str, created_by: str) -> bool:
        """Send welcome email to a newly created user with their login credentials."""
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Welcome to Tickmarks TimeTracker</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px; border: 1px solid #e2e8f0;">
                <p style="font-size: 16px; color: #334155;">Hello {employee_name},</p>
                <p style="font-size: 16px; color: #334155;">Your account has been created by <strong>{created_by}</strong>. Here are your login details:</p>

                <div style="background: white; padding: 20px; border-radius: 8px; margin: 20px 0; border: 1px solid #e2e8f0;">
                    <p style="margin: 5px 0; color: #64748b;"><strong>Login URL:</strong> <a href="{self.frontend_url}" style="color: #0d9488;">{self.frontend_url}</a></p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Username / Email:</strong> {username}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Temporary Password:</strong> <span style="font-family: monospace; background: #f1f5f9; padding: 2px 6px; border-radius: 4px;">{temporary_password}</span></p>
                </div>

                <div style="background: #fffbeb; border-left: 4px solid #f59e0b; padding: 15px; margin: 20px 0; border-radius: 4px;">
                    <p style="margin: 0; color: #b45309; font-weight: bold;">First Login Steps:</p>
                    <ol style="margin: 8px 0 0 0; padding-left: 20px; color: #92400e; font-size: 14px; line-height: 1.8;">
                        <li>Log in using your username/email and the temporary password above.</li>
                        <li>You will receive a <strong>6-digit OTP</strong> to this email address.</li>
                        <li>Enter the OTP and set your new secure password to complete the setup.</li>
                    </ol>
                </div>

                <div style="text-align: center; margin: 30px 0;">
                    <a href="{self.frontend_url}" style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); color: white; padding: 14px 35px; text-decoration: none; border-radius: 8px; font-weight: bold; display: inline-block;">Log In Now</a>
                </div>
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=employee_email, subject="Your Tickmarks TimeTracker Account is Ready", html_content=html_content)

    async def send_boss_fyi_receipt(self, boss_email: str, boss_name: str, employee_name: str, project_name: str, total_hours: float, notes: Optional[str] = None, work_date: Optional[dt_module.date] = None) -> bool:
        """Send an FYI email to the reporting manager confirming their employee's submission."""
        notes_html = ""
        if notes:
            notes_html = f"""
            <div style="background: #f1f5f9; padding: 15px; border-left: 4px solid #cbd5e1; margin-bottom: 20px;">
                <p style="margin: 0; font-size: 14px; color: #475569; font-style: italic;">"{notes}"</p>
            </div>
            """
        date_str = work_date.isoformat() if work_date else "N/A"
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: #334155; padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Employee Submission (FYI)</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {boss_name},</p>
                <p style="font-size: 16px; color: #334155;">Your employee <strong>{employee_name}</strong> has submitted a time entry for <strong>{project_name}</strong>.</p>
                <p style="font-size: 14px; color: #64748b;">(This entry has been sent to the Project Manager for approval. This is an informational receipt for your records.)</p>
                {notes_html}
                <div style="background: white; padding: 20px; border-radius: 8px; margin: 20px 0; border: 1px solid #e2e8f0;">
                    <p style="margin: 5px 0; color: #64748b;"><strong>Employee:</strong> {employee_name}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Project:</strong> {project_name}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Date:</strong> {date_str}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Hours:</strong> {total_hours}h</p>
                </div>
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=boss_email, subject=f"Employee Submission FYI: {employee_name} - {project_name}", html_content=html_content)

    async def send_timesheet_status_notification(self, employee_email: str, employee_name: str, project_name: str, status: str, manager_name: str, rejection_reason: Optional[str] = None, entry_details: Dict = None) -> bool:
        """Notify employee about approval/rejection of their timesheet."""
        status_color = "#10b981" if status == "APPROVED" else "#ef4444"
        resubmit_info = ""
        if status == "REJECTED":
            resubmit_info = f"""
            <div style="background: #fffbeb; border-left: 4px solid #f59e0b; padding: 15px; margin: 20px 0; border-radius: 4px;">
                <p style="margin: 0; color: #b45309; font-weight: bold;">Action Required:</p>
                <p style="margin: 5px 0 0 0; color: #92400e; font-size: 14px;">Please resubmit this entry with corrected information on the <a href="{self.frontend_url}/timesheets" style="color: #0d9488; text-decoration: underline;">Timesheets page</a>.</p>
            </div>
            """
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: {status_color}; padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Timesheet {status.title()}</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {employee_name},</p>
                <p style="font-size: 16px; color: #334155;">Your timesheet entry for <strong>{project_name}</strong> has been <strong>{status}</strong> by {manager_name}.</p>
                {f'<p style="background: #fee2e2; border-left: 4px solid #ef4444; padding: 15px; color: #991b1b;"><strong>Reason:</strong> {rejection_reason}</p>' if rejection_reason else ''}
                {resubmit_info}
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=employee_email, subject=f"Timesheet {status.title()}: {project_name}", html_content=html_content)

    async def send_boss_rejection_fyi(self, boss_email: str, boss_name: str, employee_name: str, project_name: str, rejection_reason: str, manager_name: str) -> bool:
        """Notify reporting manager when their employee's time entry is rejected by a Project Manager."""
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: #ef4444; padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Employee Entry Rejected</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {boss_name},</p>
                <p style="font-size: 16px; color: #334155;">This is an FYI that <strong>{employee_name}'s</strong> time entry for <strong>{project_name}</strong> was rejected by the Project Manager ({manager_name}).</p>
                <div style="background: #fee2e2; border-left: 4px solid #ef4444; padding: 15px; margin: 20px 0; border-radius: 4px;">
                    <p style="margin: 0; color: #991b1b;"><strong>Rejection Reason:</strong></p>
                    <p style="margin: 5px 0 0 0; color: #991b1b; font-style: italic;">"{rejection_reason}"</p>
                </div>
                <p style="font-size: 14px; color: #64748b;">The employee has been notified and asked to resubmit.</p>
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=boss_email, subject=f"Employee Entry Rejected: {employee_name} - {project_name}", html_content=html_content)

    async def send_boss_approval_fyi(self, boss_email: str, boss_name: str, employee_name: str, project_name: str, manager_name: str, entry_details: Dict) -> bool:
        """Notify reporting manager when their employee's time entry is approved by a Project Manager."""
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: #10b981; padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Employee Entry Approved</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px; border: 1px solid #e2e8f0;">
                <p style="font-size: 16px; color: #334155;">Hello {boss_name},</p>
                <p style="font-size: 16px; color: #334155;">This is an FYI that <strong>{employee_name}'s</strong> time entry for <strong>{project_name}</strong> has been approved by the Project Manager ({manager_name}).</p>
                
                <div style="background: white; padding: 20px; border-radius: 8px; margin: 20px 0; border: 1px solid #e2e8f0;">
                    <p style="margin: 5px 0; color: #64748b;"><strong>Employee:</strong> {employee_name}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Date:</strong> {entry_details.get('work_date', 'N/A')}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Hours:</strong> {entry_details.get('hours', 0)}h</p>
                    <p style="margin: 5px 0; color: #10b981; font-weight: bold;"><strong>Status:</strong> APPROVED</p>
                </div>
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=boss_email, subject=f"Employee Entry Approved: {employee_name} - {project_name}", html_content=html_content)

    async def send_manager_action_confirmation(self, manager_email: str, manager_name: str, employee_name: str, status: str, entry_details: Dict) -> bool:
        """Send confirmation to manager after they use a magic link."""
        status_text = "Approved" if status == "APPROVED" else "Rejected"
        status_color = "#10b981" if status == "APPROVED" else "#ef4444"
        
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: #334155; padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Action Confirmed</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px; border: 1px solid #e2e8f0;">
                <p style="font-size: 16px; color: #334155;">Hello {manager_name},</p>
                <p style="font-size: 16px; color: #334155;">You have successfully <strong>{status_text}</strong> the timesheet entry for <strong>{employee_name}</strong>.</p>
                
                <div style="background: white; padding: 20px; border-radius: 8px; margin: 20px 0; border: 1px solid #e2e8f0;">
                    <p style="margin: 5px 0; color: #64748b;"><strong>Employee:</strong> {employee_name}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Date:</strong> {entry_details.get('work_date', 'N/A')}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Hours:</strong> {entry_details.get('hours', 0)}</p>
                    <p style="margin: 5px 0; color: {status_color}; font-weight: bold;"><strong>Status:</strong> {status}</p>
                </div>
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=manager_email, subject=f"Confirmation: Timesheet {status_text} for {employee_name}", html_content=html_content)

    async def send_verification_success_notification(self, email: str, name: str) -> bool:
        """Send notification after successful email verification."""
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: #0d9488; padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Account Verified!</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {name},</p>
                <p style="font-size: 16px; color: #334155;">Your email address has been successfully verified. Your account is now fully active.</p>
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{self.frontend_url}" style="background: #0d9488; color: white; padding: 12px 30px; text-decoration: none; border-radius: 6px; font-weight: bold;">Go to Login</a>
                </div>
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=email, subject="Email Verified - Tickmarks TimeTracker", html_content=html_content)

    async def send_project_assignment_notification(self, employee_email: str, employee_name: str, project_name: str) -> bool:
        """Notify an employee when they are assigned to a project."""
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: #0d9488; padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Project Assignment</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {employee_name},</p>
                <p style="font-size: 16px; color: #334155;">You have been assigned to the project: <strong>{project_name}</strong>.</p>
                <p style="font-size: 16px; color: #334155;">You can now start logging time entries for this project in your timesheet dashboard.</p>
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=employee_email, subject=f"Assigned to Project: {project_name}", html_content=html_content)

    async def send_project_removal_notification(self, employee_email: str, employee_name: str, project_name: str) -> bool:
        """Notify an employee when they are removed from a project."""
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: #ef4444; padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Project Removal</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {employee_name},</p>
                <p style="font-size: 16px; color: #334155;">This is to inform you that you have been removed from the project: <strong>{project_name}</strong>.</p>
                <p style="font-size: 16px; color: #334155;">You will no longer be able to log time entries for this project.</p>
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=employee_email, subject=f"Removed from Project: {project_name}", html_content=html_content)

    async def send_support_feedback_email(self, name: str, email: str, category: str, message: str) -> bool:
        """Forward user support requests and feedback to admin."""
        support_email = "timesheetick@gmail.com"
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: #334155; padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">New Support Request</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px; border: 1px solid #e2e8f0;">
                <p style="margin: 5px 0;"><strong>From:</strong> {name}</p>
                <p style="margin: 5px 0;"><strong>Email:</strong> {email}</p>
                <p style="margin: 5px 0;"><strong>Category:</strong> {category}</p>
                <div style="background: #f1f5f9; padding: 20px; border-radius: 8px; border-left: 4px solid #334155;">
                    <p style="margin: 0; color: #1e293b; white-space: pre-wrap;">{message}</p>
                </div>
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=support_email, subject=f"Tickmarks Support: [{category}] from {name}", html_content=html_content)

    async def send_comment_receipt(self, email: str, name: str, project_name: str, comment_text: str) -> bool:
        """Confirm to the commenter that their comment was posted."""
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: #0d9488; padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Comment Posted</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px; border: 1px solid #e2e8f0;">
                <p style="font-size: 16px; color: #334155;">Hello {name},</p>
                <p style="font-size: 16px; color: #334155;">Your comment has been successfully posted in <strong>{project_name}</strong>.</p>
                <div style="background: #f1f5f9; padding: 20px; border-radius: 8px; border-left: 4px solid #0d9488; margin: 20px 0;">
                    <p style="margin: 0; color: #1e293b; font-style: italic;">"{comment_text}"</p>
                </div>
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=email, subject=f"Comment Posted: {project_name}", html_content=html_content)

    async def send_ai_feedback_response(self, email: str, name: str, ai_message: str) -> bool:
        """Send an AI-generated response to user feedback."""
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%); padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Support Response</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px; border: 1px solid #e2e8f0;">
                <div style="color: #334155; line-height: 1.6; white-space: pre-wrap;">
{ai_message}
                </div>
                <p style="margin-top: 30px; font-size: 12px; color: #94a3b8; border-top: 1px solid #e2e8f0; padding-top: 10px;">
                    This is an automated response generated by our AI support assistant to help you faster. If you need further assistance, our team will also review your request shortly.
                </p>
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=email, subject="Response to your Tickmarks Feedback", html_content=html_content)

    async def send_comment_alert(self, email: str, recipient_name: str, commenter_name: str, project_name: str, comment_text: str) -> bool:
        """Notify others in the project that a new comment was posted."""
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: #0f172a; padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">New Comment in {project_name}</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px; border: 1px solid #e2e8f0;">
                <p style="font-size: 16px; color: #334155;">Hello {recipient_name},</p>
                <p style="font-size: 16px; color: #334155;"><strong>{commenter_name}</strong> posted a new comment in the project <strong>{project_name}</strong>.</p>
                <div style="background: #f1f5f9; padding: 20px; border-radius: 8px; border-left: 4px solid #0f172a; margin: 20px 0;">
                    <p style="margin: 0; color: #1e293b; font-style: italic;">"{comment_text}"</p>
                </div>
                <p style="font-size: 14px; color: #64748b;">You can view the full discussion on your timesheet dashboard.</p>
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=email, subject=f"New Comment: {commenter_name} in {project_name}", html_content=html_content)

    async def send_general_notification_email(self, email: str, name: str, title: str, message: str, link: Optional[str] = None) -> bool:
        """Send a general purpose notification email."""
        action_button = ""
        if link:
            f_url = self.get_frontend_url()
            full_link = f"{f_url}{link}" if link.startswith('/') else link
            action_button = f"""
            <div style="text-align: center; margin: 30px 0;">
                <a href="{full_link}" style="background: #0d9488; color: white; padding: 12px 30px; text-decoration: none; border-radius: 6px; font-weight: bold;">View Details</a>
            </div>
            """
            
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: #0f172a; padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">{title}</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px; border: 1px solid #e2e8f0;">
                <p style="font-size: 16px; color: #334155;">Hello {name},</p>
                <p style="font-size: 16px; color: #334155; line-height: 1.6;">{message}</p>
                {action_button}
                <p style="font-size: 14px; color: #64748b; margin-top: 30px;">You can also check your notifications in the portal.</p>
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=email, subject=f"Notification: {title}", html_content=html_content)

email_service = EmailService()
