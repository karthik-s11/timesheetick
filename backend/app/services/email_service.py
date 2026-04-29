from datetime import datetime, timedelta
from typing import Optional, List, Dict
from jose import jwt
import aiosmtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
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

    def _get_deadline_expiry(self, work_date, timezone_name="Asia/Kolkata"):
        """Calculate Monday EOD deadline in UTC to use as JWT expiration."""
        from zoneinfo import ZoneInfo
        try:
            tz = ZoneInfo(timezone_name)
        except:
            tz = ZoneInfo("Asia/Kolkata")
        
        # Monday of week following work_date
        days_to_sunday = 6 - work_date.weekday()
        sunday = work_date + timedelta(days=days_to_sunday)
        monday = sunday + timedelta(days=1)
        
        # Local EOD
        local_eod = datetime.combine(monday, datetime.max.time())
        aware_eod = local_eod.replace(tzinfo=tz)
        
        return aware_eod

    def get_frontend_url(self, override: Optional[str] = None) -> str:
        """Get the frontend URL, optionally overridden by a dynamic origin (e.g., localhost:3000)."""
        if override:
            return override.rstrip('/')
        return self.frontend_url

    def _generate_action_token(self, payload: dict, expiry: datetime) -> str:
        """Generate a signed JWT token with a specific absolute expiry time."""
        to_encode = payload.copy()
        to_encode.update({"exp": expiry})
        return jwt.encode(to_encode, self.action_secret, algorithm=self.algorithm)

    async def send_email(
        self,
        to_email: str,
        subject: str,
        html_content: str,
        text_content: Optional[str] = None
    ) -> bool:
        """Send an email using SMTP."""
        if not self.username or not self.password:
            print(f"⚠ Email not configured. Would send to {to_email}: {subject}")
            return False

        message = MIMEMultipart("alternative")
        message["From"] = self.from_email
        message["To"] = to_email
        message["Subject"] = subject

        if text_content:
            message.attach(MIMEText(text_content, "plain"))
        message.attach(MIMEText(html_content, "html"))

        try:
            print(f"📧 Sending email to {to_email} via {self.host}:{self.port}")
            
            clean_password = self.password.strip() if self.password else self.password
            
            try:
                # Try primary port (usually 587 with STARTTLS)
                await aiosmtplib.send(
                    message,
                    hostname=self.host,
                    port=self.port,
                    username=self.username,
                    password=clean_password,
                    start_tls=(self.port == 587),
                    use_tls=(self.port == 465),
                    timeout=10 # Reduced timeout for faster fallback
                )
            except (aiosmtplib.SMTPConnectTimeoutError, ConnectionRefusedError, TimeoutError) as e:
                # If 587 fails/times out, try 465 as a fallback
                fallback_port = 465 if self.port == 587 else 587
                print(f"⚠ Connection to {self.host}:{self.port} failed. Trying fallback port {fallback_port}...")
                await aiosmtplib.send(
                    message,
                    hostname=self.host,
                    port=fallback_port,
                    username=self.username,
                    password=clean_password,
                    start_tls=(fallback_port == 587),
                    use_tls=(fallback_port == 465),
                    timeout=15
                )
            
            print(f"✓ Email sent successfully to {to_email}")
            return True
        except Exception as e:
            print(f"✗ Failed to send email after fallback: {e}")
            import traceback
            traceback.print_exc()
            return False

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
        
        text_content = f"""
        Welcome to Tickmarks TimeTracker
        
        Hello {name},
        
        Thank you for registering. Please verify your email by visiting:
        {verification_url}
        
        This link will expire in 24 hours.
        """
        
        return await self.send_email(
            to_email=email,
            subject="Verify Your Email - Tickmarks TimeTracker",
            html_content=html_content,
            text_content=text_content
        )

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
        text_content = f"Hello {name},\n\nYour 6-digit verification code is: {otp}\n\nThis code expires in 10 minutes."
        
        return await self.send_email(
            to_email=email,
            subject="Your Login Verification Code",
            html_content=html_content,
            text_content=text_content
        )

    async def send_weekly_reminder_email(self, email: str, name: str, pending_count: int) -> bool:
        """Send automated weekly reminder to managers about pending timesheets."""
        approvals_url = f"{self.frontend_url}/approvals"
        
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Pending Timesheet Approvals</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {name},</p>
                <p style="font-size: 16px; color: #334155;">This is an automated weekly reminder.</p>
                <div style="background: #fffbeb; border-left: 4px solid #f59e0b; padding: 15px; margin-top: 20px;">
                    <p style="font-size: 16px; color: #b45309; margin: 0;">You currently have <strong>{pending_count} time entries</strong> awaiting your approval.</p>
                </div>
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{approvals_url}" style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); color: white; padding: 15px 40px; text-decoration: none; border-radius: 8px; font-weight: bold; display: inline-block;">Review Time Entries</a>
                </div>
                <p style="font-size: 14px; color: #64748b; margin-top: 20px;">To ensure accurate payroll and tracking, please review and action these entries as soon as possible.</p>
            </div>
        </body>
        </html>
        """
        
        return await self.send_email(
            to_email=email,
            subject="Action Required: Pending Timesheet Approvals",
            html_content=html_content
        )

    async def send_weekly_report(
        self,
        manager_email: str,
        manager_name: str,
        manager_id: int,
        pending_entries: list,
        week_start: str,
        week_end: str
    ) -> bool:
        """Send weekly pending time entries report to manager with magic action buttons."""
        
        entries_html = ""
        total_hours = 0
        
        for entry in pending_entries:
            eid = entry.get('id')
            total_hours += float(entry.get('hours', 0))
            
            # Generate tokens for this specific entry relative to its work_date
            try:
                wdate = entry.get('work_date')
                if isinstance(wdate, str):
                    wdate = datetime.strptime(wdate, "%Y-%m-%d").date()
                deadline = self._get_deadline_expiry(wdate, entry.get('timezone', 'Asia/Kolkata'))
            except:
                deadline = datetime.utcnow() + timedelta(hours=48)

            approve_token = self._generate_action_token({"action": "APPROVE_ENTRY", "id": eid, "manager_id": manager_id}, deadline)
            reject_token = self._generate_action_token({"action": "REJECT_ENTRY", "id": eid, "manager_id": manager_id}, deadline)
            
            approve_url = f"{self.backend_url}/api/actions/approve?token={approve_token}"
            reject_url = f"{self.backend_url}/api/actions/reject?token={reject_token}"

            entries_html += f"""
            <tr>
                <td style="padding: 12px; border-bottom: 1px solid #e2e8f0;">{entry.get('user_name', 'N/A')}</td>
                <td style="padding: 12px; border-bottom: 1px solid #e2e8f0;">{entry.get('project_name', 'N/A')}</td>
                <td style="padding: 12px; border-bottom: 1px solid #e2e8f0;">{entry.get('work_date', 'N/A')}</td>
                <td style="padding: 12px; border-bottom: 1px solid #e2e8f0; text-align: center;">{entry.get('hours', 0)}</td>
                <td style="padding: 12px; border-bottom: 1px solid #e2e8f0; text-align: center; white-space: nowrap;">
                    <a href="{approve_url}" style="color: #10b981; font-weight: bold; text-decoration: none; margin-right: 10px;">Approve</a>
                    <a href="{reject_url}" style="color: #ef4444; font-weight: bold; text-decoration: none;">Reject</a>
                </td>
            </tr>
            """
        
        approvals_url = f"{self.frontend_url}/approvals"
        
        approve_all_html = ""
        if manager_id:
            # Bulk token valid for 48 hours as it covers multiple potentially different weeks
            expiry = datetime.utcnow() + timedelta(hours=48)
            bulk_token = self._generate_action_token({"action": "BULK_APPROVE", "manager_id": manager_id}, expiry)
            bulk_url = f"{self.backend_url}/api/actions/bulk-approve?token={bulk_token}"
            approve_all_html = f"""
            <div style="text-align: center; margin: 10px 0 30px 0;">
                <a href="{bulk_url}" style="color: #0d9488; font-weight: bold; text-decoration: underline; font-size: 14px;">Approve All Summary Entries Above</a>
            </div>
            """
        
        html_content = f"""
        <html>
        <body style="font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; max-width: 800px; margin: 0 auto; padding: 20px; background-color: #f1f5f9;">
            <div style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); padding: 40px 30px; text-align: center; border-radius: 16px 16px 0 0; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);">
                <h1 style="color: white; margin: 0; font-size: 28px;">Weekly Timesheet Summary</h1>
                <p style="color: rgba(255,255,255,0.9); margin-top: 10px; font-size: 16px;">{week_start} to {week_end}</p>
            </div>
            <div style="background: white; padding: 30px; border-radius: 0 0 16px 16px; box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);">
                <p style="font-size: 18px; color: #1e293b; margin-top: 0;">Hello {manager_name},</p>
                <p style="font-size: 16px; color: #475569;">You have <strong>{len(pending_entries)} entries</strong> totaling <strong>{total_hours:.2f} hours</strong> awaiting your action. You can click "Approve" or "Reject" directly below for each entry.</p>
                
                <div style="overflow-x: auto; margin: 25px 0;">
                    <table style="width: 100%; border-collapse: collapse; background: #ffffff;">
                        <thead>
                            <tr style="background: #f8fafc; border-bottom: 2px solid #e2e8f0;">
                                <th style="padding: 14px 12px; color: #64748b; text-align: left; font-size: 13px; text-transform: uppercase;">Employee</th>
                                <th style="padding: 14px 12px; color: #64748b; text-align: left; font-size: 13px; text-transform: uppercase;">Project</th>
                                <th style="padding: 14px 12px; color: #64748b; text-align: left; font-size: 13px; text-transform: uppercase;">Date</th>
                                <th style="padding: 14px 12px; color: #64748b; text-align: center; font-size: 13px; text-transform: uppercase;">Hrs</th>
                                <th style="padding: 14px 12px; color: #64748b; text-align: center; font-size: 13px; text-transform: uppercase;">Quick Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            {entries_html}
                        </tbody>
                    </table>
                </div>
                
                <div style="text-align: center; margin-top: 30px;">
                    <a href="{approvals_url}" style="background: #1e293b; color: white; padding: 14px 30px; text-decoration: none; border-radius: 8px; font-weight: bold; display: inline-block;">Open Full Approvals Portal</a>
                </div>
            </div>
            <div style="text-align: center; padding: 30px; color: #94a3b8; font-size: 13px;">
                <p>&copy; {datetime.now().year} Tickmarks TimeTracker. Secure Magic Links expire in 48 hours.</p>
            </div>
        </body>
        </html>
        """
        
        return await self.send_email(
            to_email=manager_email,
            subject=f"Timesheet Approvals Action Required ({week_start} - {week_end})",
            html_content=html_content
        )

    async def send_approval_notification(
        self,
        employee_email: str,
        employee_name: str,
        entry_details: dict,
        status: str,
        rejection_reason: Optional[str] = None
    ) -> bool:
        """Send notification when time entry is approved or rejected."""
        
        status_color = "#10b981" if status == "APPROVED" else "#ef4444"
        status_text = "Approved" if status == "APPROVED" else "Rejected"
        
        rejection_html = ""
        if rejection_reason:
            rejection_html = f"""
            <div style="background: #fef2f2; border-left: 4px solid #ef4444; padding: 15px; margin: 20px 0; border-radius: 4px;">
                <p style="margin: 0; color: #991b1b; font-weight: bold;">Rejection Reason:</p>
                <p style="margin: 5px 0 0 0; color: #7f1d1d;">{rejection_reason}</p>
            </div>
            """
        
        resubmit_info = ""
        if status == "REJECTED":
            resubmit_info = f"""
            <p style="font-size: 14px; color: #334155;">You can resubmit this time entry with corrected information from your timesheet page.</p>
            """
        
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Time Entry {status_text}</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {employee_name},</p>
                <p style="font-size: 16px; color: #334155;">Your time entry has been <strong style="color: {status_color};">{status_text.lower()}</strong>:</p>
                
                <div style="background: white; padding: 20px; border-radius: 8px; margin: 20px 0; box-shadow: 0 1px 3px rgba(0,0,0,0.1);">
                    <p style="margin: 5px 0; color: #64748b;"><strong>Project:</strong> {entry_details.get('project_name', 'N/A')}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Date:</strong> {entry_details.get('work_date', 'N/A')}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Hours:</strong> {entry_details.get('hours', 0)}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Notes:</strong> {entry_details.get('notes', 'None')}</p>
                </div>
                
                {rejection_html}
                {resubmit_info}
            </div>
            <div style="text-align: center; padding: 20px; color: #94a3b8; font-size: 12px;">
                <p>&copy; {datetime.now().year} Tickmarks. All rights reserved.</p>
            </div>
        </body>
        </html>
        """
        
        return await self.send_email(
            to_email=employee_email,
            subject=f"Time Entry {status_text} - Tickmarks TimeTracker",
            html_content=html_content
        )

    async def send_manager_action_confirmation(
        self,
        manager_email: str,
        manager_name: str,
        employee_name: str,
        entry_details: dict,
        status: str
    ) -> bool:
        """Send confirmation email to the manager who just approved/rejected an entry."""
        status_color = "#10b981" if status == "APPROVED" else "#ef4444"
        status_text = "Approved" if status == "APPROVED" else "Rejected"
        
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: {status_color}; padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Action Confirmed</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {manager_name},</p>
                <p style="font-size: 16px; color: #334155;">You have successfully <strong>{status_text.lower()}</strong> the time entry for <strong>{employee_name}</strong>.</p>
                
                <div style="background: white; padding: 20px; border-radius: 8px; margin: 20px 0; border: 1px solid #e2e8f0;">
                    <p style="margin: 5px 0; color: #64748b;"><strong>Project/Activity:</strong> {entry_details.get('project_name', 'N/A')}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Date:</strong> {entry_details.get('work_date', 'N/A')}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Hours:</strong> {entry_details.get('hours', 0)}</p>
                    <p style="margin: 5px 0; color: {status_color}; font-weight: bold;"><strong>Status:</strong> {status}</p>
                </div>
                
                <p style="font-size: 14px; color: #64748b;">This action has been recorded and the employee has been notified.</p>
            </div>
            <div style="text-align: center; padding: 20px; color: #94a3b8; font-size: 12px;">
                <p>&copy; {datetime.now().year} Tickmarks. All rights reserved.</p>
            </div>
        </body>
        </html>
        """
        
        return await self.send_email(
            to_email=manager_email,
            subject=f"Confirmation: Timesheet {status_text} for {employee_name}",
            html_content=html_content
        )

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
            <div style="text-align: center; padding: 20px; color: #94a3b8; font-size: 12px;">
                <p>&copy; {datetime.now().year} Tickmarks. All rights reserved.</p>
            </div>
        </body>
        </html>
        """
        
        text_content = f"""
        Password Reset Request
        
        Hello {name},
        
        We received a request to reset your password. Visit the link below:
        {reset_url}
        
        This link will expire in 24 hours.
        If you did not request this, please ignore this email.
        """
        
        return await self.send_email(
            to_email=email,
            subject="Reset Your Password - Tickmarks TimeTracker",
            html_content=html_content,
            text_content=text_content
        )

    async def send_password_changed_email(self, email: str, name: str, changed_by: Optional[str] = None) -> bool:
        """Send password changed notification."""
        if changed_by:
            message_text = f"An administrator ({changed_by}) has reset your password."
            additional_info = f"<p style=\"font-size: 14px; color: #64748b;\">Your password was reset by: <strong>{changed_by}</strong></p>"
        else:
            message_text = "Your password has been successfully changed."
            additional_info = ""
        
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Password Changed</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {name},</p>
                <p style="font-size: 16px; color: #334155;">{message_text}</p>
                {additional_info}
                <p style="font-size: 14px; color: #64748b; margin-top: 20px;">If you did not authorize this change or have any concerns, please contact the support team immediately.</p>
                <div style="background: #fef2f2; border-left: 4px solid #dc2626; padding: 15px; margin-top: 20px;">
                    <p style="font-size: 14px; color: #991b1b; margin: 0;"><strong>Security Tip:</strong> Never share your password with anyone. Our support staff will never ask for your password.</p>
                </div>
            </div>
            <div style="text-align: center; padding: 20px; color: #94a3b8; font-size: 12px;">
                <p>&copy; {datetime.now().year} Tickmarks. All rights reserved.</p>
            </div>
        </body>
        </html>
        """
        
        return await self.send_email(
            to_email=email,
            subject="Your Password Has Been Changed - Tickmarks TimeTracker",
            html_content=html_content
        )


    async def send_admin_welcome_email(self, email: str, name: str, temporary_password: str, username: str, token: str, base_url: Optional[str] = None) -> bool:
        """Send welcome email to users created by an administrator with a verification link."""
        f_url = self.get_frontend_url(base_url)
        verification_url = f"{f_url}/verify-email?token={token}"
        
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Account Created</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {name},</p>
                <p style="font-size: 16px; color: #334155;">An administrator has created an account for you on the Tickmarks TimeTracker portal. Please verify your email address to activate your account.</p>
                
                <div style="background: white; padding: 20px; border-radius: 8px; margin: 20px 0; border: 1px solid #e2e8f0;">
                    <p style="margin: 5px 0; color: #64748b;"><strong>Username:</strong> {username}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Email:</strong> {email}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Temporary Password:</strong> <code style="background: #f1f5f9; padding: 2px 6px; border-radius: 4px; font-weight: bold;">{temporary_password}</code></p>
                </div>
                
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{verification_url}" style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); color: white; padding: 15px 40px; text-decoration: none; border-radius: 8px; font-weight: bold; display: inline-block;">Verify Email & Activate Account</a>
                </div>
                
                <p style="font-size: 14px; color: #64748b;">After verification, you will receive instructions on how to log in and set your permanent password.</p>
            </div>
            <div style="text-align: center; padding: 20px; color: #94a3b8; font-size: 12px;">
                <p>&copy; {datetime.now().year} Tickmarks. All rights reserved.</p>
            </div>
        </body>
        </html>
        """
        
        text_content = f"""
        Account Created - Tickmarks TimeTracker
        
        Hello {name},
        
        An admin has created an account for you with the following credentials:
        Username: {username}
        Email: {email}
        Temporary Password: {temporary_password}
        
        Please verify your email by clicking link below:
        {verification_url}
        """
        
        return await self.send_email(
            to_email=email,
            subject="Account Created: Please Verify Your Email",
            html_content=html_content,
            text_content=text_content
        )

    async def send_post_verification_instructions(self, email: str, name: str) -> bool:
        """Send follow-up instructions after a user verifies their admin-created account."""
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: #10b981; padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Email Verified!</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {name},</p>
                <p style="font-size: 16px; color: #334155;">Thank you for verifying your email. Your account is now active.</p>
                
                <div style="background: white; padding: 20px; border-radius: 8px; margin: 20px 0; border: 1px solid #e2e8f0;">
                    <p style="margin: 0; color: #475569;"><strong>Next Step:</strong> You can now log in to the portal using your temporary password. Upon your first login, a security OTP will be sent to your email to allow you to set your new permanent password.</p>
                </div>
                
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{self.frontend_url}" style="background: #10b981; color: white; padding: 15px 40px; text-decoration: none; border-radius: 8px; font-weight: bold; display: inline-block;">Go to Login Portal</a>
                </div>
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=email, subject="Your Account is Ready - Tickmarks TimeTracker", html_content=html_content)

    async def send_email_log_confirmation(self, email: str, name: str, entry_details: dict) -> bool:
        """Confirm that a time entry has been logged via the email automation."""
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: #0d9488; padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Time Entry Logged</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {name},</p>
                <p style="font-size: 16px; color: #334155;">Your time entry has been successfully logged and sent to your manager for approval.</p>
                
                <div style="background: white; padding: 20px; border-radius: 8px; margin: 20px 0; border: 1px solid #e2e8f0;">
                    <p style="margin: 5px 0;"><strong>Project:</strong> {entry_details.get('project')}</p>
                    <p style="margin: 5px 0;"><strong>Hours:</strong> {entry_details.get('hours')}h</p>
                    <p style="margin: 5px 0;"><strong>Notes:</strong> {entry_details.get('notes')}</p>
                </div>
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=email, subject="Time Entry Logged Successfully", html_content=html_content)
        
        text_content = f"""
        Welcome to Tickmarks TimeTracker
        
        Hello {name},
        
        An account has been created for you.
        Portal: {login_url}
        Username: {email}
        Temporary Password: {temporary_password}
        
        You will be required to change your password on your first login.
        """
        
        return await self.send_email(
            to_email=email,
            subject="Welcome to Tickmarks TimeTracker - Account Created",
            html_content=html_content,
            text_content=text_content
        )
    async def send_manager_onboarding_notification(self, manager_email: str, manager_name: str, employee_name: str) -> bool:
        """Alert a manager when a new employee is assigned to them."""
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">New Employee Assigned</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {manager_name},</p>
                <p style="font-size: 16px; color: #334155;">This is to notify you that <strong>{employee_name}</strong> has been successfully onboarded and assigned to your team.</p>
                
                <div style="background: white; padding: 20px; border-radius: 8px; margin: 20px 0; border: 1px solid #e2e8f0;">
                    <p style="margin: 5px 0; color: #64748b;"><strong>Employee Name:</strong> {employee_name}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Status:</strong> Active</p>
                </div>
                
                <p style="font-size: 14px; color: #64748b;">You can now manage their time entries and approvals via your dashboard.</p>
            </div>
            <div style="text-align: center; padding: 20px; color: #94a3b8; font-size: 12px;">
                <p>&copy; {datetime.now().year} Tickmarks. All rights reserved.</p>
            </div>
        </body>
        </html>
        """
        return await self.send_email(
            to_email=manager_email,
            subject=f"New Employee Assigned: {employee_name} - Tickmarks",
            html_content=html_content
        )

    async def send_timesheet_submission_notification(self, manager_email: str, manager_name: str, employee_name: str, project_name: str, total_hours: float, entry_id: Optional[int] = None, notes: Optional[str] = None, manager_id: Optional[int] = None, work_date: Optional[datetime.date] = None, emp_timezone: str = "Asia/Kolkata") -> bool:
        """Alert the project manager when a timesheet is submitted with quick action links."""
        
        magic_links_html = ""
        text_magic_links = ""
        
        if entry_id and manager_id:
            # Synchronize link expiry with the Monday EOD deadline
            if work_date:
                deadline = self._get_deadline_expiry(work_date, emp_timezone)
            else:
                deadline = datetime.utcnow() + timedelta(hours=48)

            approve_token = self._generate_action_token({"action": "APPROVE_ENTRY", "id": entry_id, "manager_id": manager_id}, deadline)
            reject_token = self._generate_action_token({"action": "REJECT_ENTRY", "id": entry_id, "manager_id": manager_id}, deadline)
            
            approve_url = f"{self.backend_url}/api/actions/approve?token={approve_token}"
            reject_url = f"{self.backend_url}/api/actions/reject?token={reject_token}"
            
            magic_links_html = f"""
            <div style="text-align: center; margin: 30px 0;">
                <a href="{approve_url}" style="background: #10b981; color: white; padding: 12px 25px; text-decoration: none; border-radius: 6px; font-weight: bold; margin-right: 10px; display: inline-block;">Approve Entry</a>
                <a href="{reject_url}" style="background: #ef4444; color: white; padding: 12px 25px; text-decoration: none; border-radius: 6px; font-weight: bold; display: inline-block;">Reject Entry</a>
            </div>
            <p style="text-align: center; font-size: 11px; color: #94a3b8; margin-top: 10px;">(Magic links expire in 48 hours. No login required.)</p>
            """
            text_magic_links = f"\nApprove: {approve_url}\nReject: {reject_url}\n"
        else:
            magic_links_html = f"""
            <div style="text-align: center; margin: 30px 0;">
                <a href="{self.frontend_url}/approvals" style="background: #0d9488; color: white; padding: 12px 30px; text-decoration: none; border-radius: 6px; font-weight: bold;">Review Entry</a>
            </div>
            """
        
        notes_html = ""
        if notes:
            notes_html = f"""
            <div style="background: #f1f5f9; padding: 15px; border-left: 4px solid #cbd5e1; margin-bottom: 20px;">
                <p style="margin: 0; font-size: 14px; color: #475569; font-style: italic;">"{notes}"</p>
            </div>
            """

        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Timesheet Submission</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {manager_name},</p>
                <p style="font-size: 16px; color: #334155;"><strong>{employee_name}</strong> has submitted a new timesheet entry for your project <strong>{project_name}</strong>.</p>
                
                {notes_html}
                
                <div style="background: white; padding: 20px; border-radius: 8px; margin: 20px 0; border: 1px solid #e2e8f0;">
                    <p style="margin: 5px 0; color: #64748b;"><strong>Project:</strong> {project_name}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Hours:</strong> {total_hours}h</p>
                </div>
                
                {magic_links_html}
            </div>
            <div style="text-align: center; padding: 20px; color: #94a3b8; font-size: 12px;">
                <p>&copy; {datetime.now().year} Tickmarks. All rights reserved.</p>
            </div>
        </body>
        </html>
        """
        
        text_content = f"""
        Hello {manager_name},
        
        {employee_name} has submitted a new timesheet entry for your project {project_name}.
        
        Project: {project_name}
        Hours: {total_hours}h
        Notes: {notes if notes else 'N/A'}
        
        {text_magic_links}
        
        Review full details at: {self.frontend_url}/approvals
        """

        return await self.send_email(
            to_email=manager_email,
            subject=f"New Timesheet Entry: {employee_name} - {project_name}",
            html_content=html_content,
            text_content=text_content
        )

    async def send_timesheet_submission_receipt(
        self, 
        employee_email: str, 
        employee_name: str, 
        project_name: str, 
        total_hours: float, 
        notes: Optional[str] = None, 
        work_date: Optional[datetime.date] = None
    ) -> bool:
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
                    <p style="margin: 5px 0; color: #64748b;"><strong>Project/Activity:</strong> {project_name}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Date:</strong> {date_str}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Hours:</strong> {total_hours}h</p>
                    <p style="margin: 5px 0; color: #f59e0b; font-weight: bold;"><strong>Status:</strong> PENDING</p>
                </div>
                
                <p style="font-size: 14px; color: #64748b;">You can view the full details on your time tracking dashboard. You will receive another notification once your manager reviews this entry.</p>
            </div>
            <div style="text-align: center; padding: 20px; color: #94a3b8; font-size: 12px;">
                <p>&copy; {datetime.now().year} Tickmarks. All rights reserved.</p>
            </div>
        </body>
        </html>
        """

        return await self.send_email(
            to_email=employee_email,
            subject=f"Timesheet Submitted: {project_name} ({total_hours}h)",
            html_content=html_content
        )

    async def send_general_notification_email(self, email: str, name: str, title: str, message: str, link: Optional[str] = None) -> bool:
        """Send a general notification email to complement an in-app notification."""
        
        call_to_action = ""
        if link:
            full_link = f"{self.frontend_url}{link}" if link.startswith('/') else link
            call_to_action = f"""
            <div style="text-align: center; margin: 30px 0;">
                <a href="{full_link}" style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); color: white; padding: 12px 25px; text-decoration: none; border-radius: 6px; font-weight: bold; display: inline-block;">View Details</a>
            </div>
            """

        html_content = f"""
        <html>
        <body style="font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%); padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0; font-size: 22px;">{title}</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px; border: 1px solid #e2e8f0; border-top: none;">
                <p style="font-size: 16px; color: #334155;">Hello {name},</p>
                <div style="background: white; padding: 20px; border-radius: 8px; margin: 20px 0; border-left: 4px solid #0891b2; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
                    <p style="margin: 0; font-size: 15px; color: #475569; white-space: pre-wrap;">{message}</p>
                </div>
                {call_to_action}
            </div>
            <div style="text-align: center; padding: 20px; color: #94a3b8; font-size: 12px;">
                <p>&copy; {datetime.now().year} Tickmarks TimeTracker.</p>
            </div>
        </body>
        </html>
        """
        
        return await self.send_email(
            to_email=email,
            subject=f"Notification: {title}",
            html_content=html_content
        )

    async def send_timesheet_status_notification(self, employee_email: str, employee_name: str, status: str, entry_id: int, hours: float, project_name: str) -> bool:
        """Notify employee about approval/rejection of their timesheet."""
        status_color = "#10b981" if status == "APPROVED" else "#ef4444"
        
        resubmit_info = ""
        if status == "REJECTED":
            resubmit_info = f"""
            <div style="background: #fffbeb; border-left: 4px solid #f59e0b; padding: 15px; margin: 20px 0; border-radius: 4px;">
                <p style="margin: 0; color: #b45309; font-weight: bold;">Action Required:</p>
                <p style="margin: 5px 0 0 0; color: #92400e; font-size: 14px;">You must resubmit this time entry with corrected information. Please visit the <a href="{self.frontend_url}/timesheets" style="color: #0d9488; text-decoration: underline;">Timesheets page</a> to edit and resubmit.</p>
            </div>
            """
            
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: {status_color}; padding: 30px; text-align: center; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">Timesheet {status.capitalize()}</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {employee_name},</p>
                <p style="font-size: 16px; color: #334155;">Your timesheet entry for <strong>{project_name}</strong> has been <strong>{status.lower()}</strong>.</p>
                
                <div style="background: white; padding: 20px; border-radius: 8px; margin: 20px 0; border: 1px solid #e2e8f0;">
                    <p style="margin: 5px 0; color: #64748b;"><strong>Entry ID:</strong> #{entry_id}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Project:</strong> {project_name}</p>
                    <p style="margin: 5px 0; color: #64748b;"><strong>Hours:</strong> {hours}h</p>
                    <p style="margin: 5px 0; color: {status_color}; font-weight: bold;"><strong>Status:</strong> {status}</p>
                </div>
                
                {resubmit_info}
                
                <p style="font-size: 14px; color: #64748b;">You can view the full details on your time tracking dashboard.</p>
            </div>
            <div style="text-align: center; padding: 20px; color: #94a3b8; font-size: 12px;">
                <p>&copy; {datetime.now().year} Tickmarks. All rights reserved.</p>
            </div>
        </body>
        </html>
        """
        return await self.send_email(
            to_email=employee_email,
            subject=f"Timesheet {status.capitalize()}: Entry #{entry_id}",
            html_content=html_content
        )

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
                <p style="font-size: 16px; color: #334155;">You can now log in to the portal and start tracking your time.</p>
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
                <h1 style="color: white; margin: 0;">Project Role Update</h1>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px;">
                <p style="font-size: 16px; color: #334155;">Hello {employee_name},</p>
                <p style="font-size: 16px; color: #334155;">This is to inform you that you have been removed from the project: <strong>{project_name}</strong>.</p>
                <p style="font-size: 16px; color: #334155;">If this was unexpected, please contact your project manager or administrator.</p>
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
                <p style="color: #94a3b8; margin-top: 10px;">Category: {category}</p>
            </div>
            <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 10px 10px; border: 1px solid #e2e8f0;">
                <p style="font-size: 14px; color: #64748b; margin-bottom: 20px;">You have received a new message from the Tickmarks TimeTracker feedback form.</p>
                
                <div style="background: white; padding: 20px; border-radius: 8px; margin-bottom: 20px;">
                    <p style="margin: 5px 0;"><strong>From:</strong> {name}</p>
                    <p style="margin: 5px 0;"><strong>Email:</strong> {email}</p>
                    <p style="margin: 5px 0;"><strong>Category:</strong> {category}</p>
                </div>
                
                <div style="background: #f1f5f9; padding: 20px; border-radius: 8px; border-left: 4px solid #334155;">
                    <p style="margin: 0; color: #1e293b; white-space: pre-wrap;">{message}</p>
                </div>
                
                <p style="font-size: 12px; color: #94a3b8; margin-top: 30px; text-align: center;">
                    Submitted on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
                </p>
            </div>
        </body>
        </html>
        """
        
        return await self.send_email(
            to_email=support_email,
            subject=f"Tickmarks Support: [{category}] from {name}",
            html_content=html_content
        )

    async def send_daily_submission_reminder(self, email: str, name: str, user_id: int) -> bool:
        """Send daily reminder to employees to submit their timesheet with a magic link."""
        token = self._generate_action_token({"action": "MAGIC_SUBMIT", "id": user_id}, expires_in_hours=24)
        magic_url = f"{self.backend_url}/api/actions/submit?token={token}"
        
        html_content = f"""
        <html>
        <body style="font-family: 'Segoe UI', sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: #0f172a; padding: 40px; text-align: center; border-radius: 16px 16px 0 0;">
                <h1 style="color: white; margin: 0; font-size: 24px;">Daily Time Tracker Reminder</h1>
            </div>
            <div style="background: #ffffff; padding: 40px; border-radius: 0 0 16px 16px; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1); border: 1px solid #e2e8f0;">
                <p style="font-size: 18px; color: #1e293b;">Hi {name},</p>
                <p style="font-size: 16px; color: #475569; line-height: 1.6;">Don't forget to track your hours for today! Keeping your timesheet up-to-date ensures accurate project reporting and timely payroll processing.</p>
                
                <div style="text-align: center; margin: 40px 0;">
                    <a href="{magic_url}" style="background: #0d9488; color: white; padding: 16px 40px; text-decoration: none; border-radius: 12px; font-weight: bold; font-size: 16px; display: inline-block; box-shadow: 0 4px 6px rgba(13, 148, 136, 0.2);">Log Time Now</a>
                    <p style="font-size: 13px; color: #94a3b8; margin-top: 15px;">(One-click secure login link - valid for 24 hours)</p>
                </div>
                
                <p style="font-size: 14px; color: #64748b;">If you've already logged your time for today, you can safely ignore this email.</p>
            </div>
        </body>
        </html>
        """
        return await self.send_email(to_email=email, subject="Quick Reminder: Track your time today!", html_content=html_content)

email_service = EmailService()



