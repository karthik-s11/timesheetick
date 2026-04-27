import asyncio
import aiosmtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import sys
import os

# Add the parent directory to sys.path
sys.path.append(os.path.join(os.getcwd(), 'app'))
from app.core.config import settings

async def test_email():
    print("Testing SMTP connection...")
    message = MIMEMultipart("alternative")
    message["From"] = settings.SMTP_FROM
    message["To"] = "timesheetick@gmail.com"
    message["Subject"] = "SMTP Test"
    message.attach(MIMEText("This is a test email.", "plain"))
    
    try:
        await aiosmtplib.send(
            message,
            hostname=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            username=settings.SMTP_USER,
            password=settings.SMTP_PASSWORD,
            start_tls=True
        )
        print("SMTP Test Successful!")
    except Exception as e:
        print(f"SMTP Test Failed: {str(e)}")

if __name__ == "__main__":
    asyncio.run(test_email())
