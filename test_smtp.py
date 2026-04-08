#!/usr/bin/env python3
"""
SMTP Email Test Script
Tests Gmail SMTP connection and email sending with provided credentials
"""

import asyncio
import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import sys

# Configuration
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465  # Use port 465 for implicit TLS (simpler)
SMTP_USER = "timesheetick@gmail.com"
SMTP_PASSWORD = "vdbmlahkxfpplxux"  # Gmail App Password
SMTP_FROM = "timesheetick@gmail.com"
TEST_RECIPIENT = "karthik_s@tickmarks.net"

async def test_smtp_connection():
    """Test basic SMTP connection"""
    print(f"🔍 Testing SMTP connection to {SMTP_HOST}:{SMTP_PORT}...")
    
    try:
        # Test connection with timeout
        async with asyncio.timeout(10):
            # Port 465 uses implicit TLS (easier than 587)
            print("  Creating connection with TLS...")
            async with aiosmtplib.SMTP(
                hostname=SMTP_HOST, 
                port=SMTP_PORT, 
                timeout=10,
                use_tls=True  # Use implicit TLS for port 465
            ) as client:
                print("  ✓ Connected to SMTP server with TLS")
                
                # Login (no STARTTLS needed)
                print(f"  🔑 Authenticating as {SMTP_USER}...")
                await client.login(SMTP_USER, SMTP_PASSWORD)
                print("  ✓ Authentication successful")
                
            print("✓ SMTP connection test passed")
            return True
    except asyncio.TimeoutError:
        print(f"✗ Connection timeout after 10 seconds")
        print(f"  - Check if port {SMTP_PORT} is open/reachable")
        print(f"  - Check firewall settings")
        print(f"  - Check network connectivity to {SMTP_HOST}")
        return False
    except aiosmtplib.SMTPAuthenticationError as e:
        print(f"✗ Authentication failed: {e}")
        print(f"  - Check if SMTP_PASSWORD is correct")
        print(f"  - Gmail requires App Password, not regular password")
        print(f"  - Get App Password from: https://myaccount.google.com/apppasswords")
        return False
    except Exception as e:
        print(f"✗ Connection error: {e}")
        import traceback
        traceback.print_exc()
        return False

async def test_send_email():
    """Test sending an actual email"""
    print(f"\n📧 Testing email sending to {TEST_RECIPIENT}...")
    
    # Create message
    message = MIMEMultipart("alternative")
    message["From"] = SMTP_FROM
    message["To"] = TEST_RECIPIENT
    message["Subject"] = "Test Email from TimeTracker - SMTP Configuration Test"
    
    text_content = """
Test Email - SMTP Configuration

This is a test email to verify that SMTP email sending is working correctly.

If you received this email, the SMTP configuration is working!

Time Tracker Application
"""
    
    html_content = """
<html>
    <head></head>
    <body>
        <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
            <h2>Test Email - SMTP Configuration</h2>
            <p>This is a test email to verify that SMTP email sending is working correctly.</p>
            <p style="background: #ecfdf5; padding: 16px; border-radius: 8px; border-left: 4px solid #10b981; color: #065f46;">
                <strong>✓ If you received this email, the SMTP configuration is working!</strong>
            </p>
            <p style="color: #64748b; font-size: 12px; margin-top: 32px;">
                Time Tracker Application
            </p>
        </div>
    </body>
</html>
"""
    
    message.attach(MIMEText(text_content, "plain"))
    message.attach(MIMEText(html_content, "html"))
    
    try:
        print(f"  Connecting and sending via {SMTP_HOST}:{SMTP_PORT}...")
        async with asyncio.timeout(30):  # Increased to 30 seconds
            await aiosmtplib.send(
                message,
                hostname=SMTP_HOST,
                port=SMTP_PORT,
                username=SMTP_USER,
                password=SMTP_PASSWORD,
                use_tls=True,  # Port 465 uses implicit TLS
                timeout=20  # 20 second connection timeout
            )
        print(f"✓ Email sent successfully to {TEST_RECIPIENT}")
        return True
    except asyncio.TimeoutError:
        print(f"✗ Email send timeout after 30 seconds")
        print(f"  - Network connection may be slow")
        print(f"  - SMTP server may be unresponsive")
        print(f"  - Try again or check Gmail account settings")
        return False
    except aiosmtplib.SMTPAuthenticationError as e:
        print(f"✗ Authentication failed: {e}")
        return False
    except Exception as e:
        print(f"✗ Email send failed: {e}")
        import traceback
        traceback.print_exc()
        return False

async def main():
    """Run all tests"""
    print("=" * 60)
    print("SMTP Email Configuration Test")
    print("=" * 60)
    print(f"\nConfiguration:")
    print(f"  SMTP_HOST: {SMTP_HOST}")
    print(f"  SMTP_PORT: {SMTP_PORT}")
    print(f"  SMTP_USER: {SMTP_USER}")
    print(f"  SMTP_PASSWORD: {'*' * len(SMTP_PASSWORD)} ({len(SMTP_PASSWORD)} chars)")
    print(f"  TEST_RECIPIENT: {TEST_RECIPIENT}")
    print()
    
    # Test connection
    connection_ok = await test_smtp_connection()
    
    if not connection_ok:
        print("\n" + "=" * 60)
        print("❌ SMTP Connection Failed - Email sending will not work")
        print("=" * 60)
        print("\nTroubleshooting steps:")
        print("1. Verify SMTP_PASSWORD is a Gmail App Password (16 characters)")
        print("   - NOT your regular Gmail password")
        print("   - Get it from: https://myaccount.google.com/apppasswords")
        print("\n2. Check your internet connection")
        print("   - Try: ping smtp.gmail.com")
        print("\n3. Check firewall/network settings")
        print("   - Port 587 must be open for outbound connections")
        print("\n4. Check Gmail account settings")
        print("   - Less secure apps must be disabled (using App Password)")
        print("   - 2-factor authentication must be enabled")
        sys.exit(1)
    
    # Test email sending
    email_ok = await test_send_email()
    
    print("\n" + "=" * 60)
    if email_ok:
        print("✓ All Tests Passed - Email Configuration is Working!")
        print("=" * 60)
        print("\nYou can now deploy to Render with confidence.")
        print("Check your inbox at:", TEST_RECIPIENT)
        sys.exit(0)
    else:
        print("❌ Email Send Test Failed")
        print("=" * 60)
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
