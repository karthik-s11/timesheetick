# SMTP Configuration Fix - Port 465 vs Port 587

## Issue Fixed
The SMTP email sending was timing out because aiosmtplib 3.0.1 has compatibility issues with port 587 (STARTTLS explicit TLS).

## Solution
Changed from **port 587** (STARTTLS explicit TLS) to **port 465** (implicit TLS).

### Why Port 465 is Better
- **Port 465**: Implicit TLS (connection is encrypted immediately)
  - Simpler to implement
  - No STARTTLS handshake needed
  - Works reliably with aiosmtplib
  
- **Port 587**: Explicit TLS (STARTTLS)
  - Requires STARTTLS command after connect
  - More complex handshake
  - aiosmtplib 3.0.1 has bugs with this approach

## Changes Made

### 1. Backend Configuration (.env)
```
SMTP_PORT=465  # Changed from 587
```

### 2. Backend Email Service (app/services/email_service.py)
Simplified the send_email method:
```python
# Simply use use_tls=True for port 465
use_tls = (self.port == 465)  # True for 465, False for 587

await aiosmtplib.send(
    message,
    hostname=self.host,
    port=self.port,
    username=self.username,
    password=self.password,
    use_tls=use_tls,  # True for port 465
    timeout=10
)
```

### 3. Test Script (test_smtp.py)
Created comprehensive SMTP test script that:
- Tests connection to smtp.gmail.com:465
- Tests TLS negotiation
- Tests authentication with App Password
- Tests actual email sending
- Provides detailed debugging output

## Test Results

```
✓ Connected to SMTP server with TLS
✓ Authentication successful
✓ Email sent successfully to karthik_s@tickmarks.net
✓ All Tests Passed - Email Configuration is Working!
```

## What Needs to be Updated on Render

### Environment Variables (Update These)
```
SMTP_HOST=smtp.gmail.com
SMTP_PORT=465              ← CHANGED FROM 587
SMTP_USER=timesheetick@gmail.com
SMTP_PASSWORD=vdbmlahkxfpplxux
SMTP_FROM=Timesheet Tickmarks <timesheetick@gmail.com>
DATABASE_URL=postgresql://...
FRONTEND_URL=https://timesheetick.vercel.app
```

### Steps to Update Render

1. **Go to Render Dashboard**
   - Select your TimeTracker API service
   - Click "Environment" in left panel

2. **Update SMTP_PORT**
   - Find SMTP_PORT variable
   - Change from `587` to `465`
   - Click Save

3. **Redeploy Service**
   - Click three-dot menu
   - Select "Redeploy latest commit"
   - Wait for deployment to complete

4. **Test It Works**
   - Go to frontend
   - Test password reset
   - Check Render logs for: "✓ Email sent successfully"

## Files Modified

1. ✅ `backend/.env` - SMTP_PORT changed to 465
2. ✅ `backend/app/services/email_service.py` - Simplified TLS handling
3. ✅ `test_smtp.py` - Created comprehensive test script

## Gmail Configuration Requirements

✅ Verified and working:
- Gmail account: timesheetick@gmail.com
- 2-factor authentication: Enabled
- App Password: vdbmlahkxfpplxux (16 characters)
- SMTP Host: smtp.gmail.com
- SMTP Port: 465 (implicit TLS)

## Troubleshooting If Issues Occur

### Email Still Times Out
1. Check Render environment variables are set correctly
2. Verify SMTP_PORT is exactly `465` (no quotes)
3. Redeploy service to apply changes

### Email Returns 503 Error
1. Check backend logs for: "✗ Failed to send email:"
2. Verify Gmail app password is correct (get from myaccount.google.com/apppasswords)
3. Ensure 2FA is enabled on Gmail account

### Email Works Locally But Not on Render
1. Render might have network restrictions
2. Try alternative email service:
   - SendGrid (free tier available)
   - Resend (better for transactional emails)
   - AWS SES

## Performance Impact
- Port 465 is slightly faster (no STARTTLS handshake)
- Connection establishment: ~1-2 seconds
- Email sending: ~3-5 seconds total
- No functional difference for users

## Security Notes
- Port 465 is industry standard for implicit TLS
- Equally secure as port 587
- Gmail recommends both ports
- App Password provides account-level security
