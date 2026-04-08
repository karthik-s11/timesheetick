#!/usr/bin/env python3
"""Test SMTP on port 587 with STARTTLS"""
import asyncio
import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os

async def test_smtp_587():
    SMTP_HOST = "smtp.gmail.com"
    SMTP_PORT = 587
    SMTP_USER = "timesheetick@gmail.com"
    SMTP_PASSWORD = "vdbmlahkxfpplxux"
    TEST_EMAIL = "karthik_s@tickmarks.net"
    
    print("=" * 60)
    print("Testing SMTP on Port 587 with STARTTLS")
    print("=" * 60)
    
    try:
        print(f"\n1. Connecting to {SMTP_HOST}:{SMTP_PORT}...")
        # use_tls=False: Don't use TLS on connection
        # start_tls=True: Use STARTTLS after connect
        async with aiosmtplib.SMTP(hostname=SMTP_HOST, port=SMTP_PORT, timeout=10, use_tls=False, start_tls=True) as smtp:
            print("   ✓ Connected")
            
            print(f"\n2. Authenticating (STARTTLS automatically applied)...")
            await smtp.login(SMTP_USER, SMTP_PASSWORD)
            print("   ✓ Authentication successful")
            
            print(f"\n4. Creating email...")
            message = MIMEMultipart("alternative")
            message["From"] = "Timesheet Tickmarks <timesheetick@gmail.com>"
            message["To"] = TEST_EMAIL
            message["Subject"] = "SMTP 587 Test - Port Working"
            
            text_content = "This is a test email from port 587 with STARTTLS"
            html_content = "<html><body><p>This is a test email from port 587 with STARTTLS</p></body></html>"
            
            message.attach(MIMEText(text_content, "plain"))
            message.attach(MIMEText(html_content, "html"))
            print("   ✓ Email created")
            
            print(f"\n5. Sending email to {TEST_EMAIL}...")
            await smtp.send_message(message)
            print("   ✓ Email sent successfully")
            
        print("\n" + "=" * 60)
        print("✓ All Tests Passed - Port 587 with STARTTLS Works!")
        print("=" * 60)
        return True
        
    except asyncio.TimeoutError:
        print(f"\n✗ Timeout: Connection to {SMTP_HOST}:{SMTP_PORT} timed out")
        return False
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = asyncio.run(test_smtp_587())
    exit(0 if success else 1)
