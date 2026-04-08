# Email Error Handling - Deployment Checklist

## ✅ Changes Completed

### Backend (app/api/auth.py)
- [x] request_password_reset: Returns HTTP 503 if email fails
- [x] resend_verification: Returns HTTP 503 if email fails  
- [x] register: Improved error logging for email failures
- [x] All endpoints return proper JSON response structure

### Backend (app/services/email_service.py)
- [x] send_email: Added 10-15 second timeouts
- [x] Returns False on timeout instead of exception
- [x] Improved logging with emoji indicators
- [x] Handles asyncio timeout properly

### Frontend (components/ForgotPassword.js)
- [x] Checks response.data.status in addition to HTTP status
- [x] Handles 503 (Service Unavailable) errors
- [x] Handles 429 (Too Many Requests) errors
- [x] Handles network errors gracefully
- [x] Improved error message display styling

### Frontend (components/Register.js)
- [x] Improved error display styling
- [x] Uses consistent red error theme

## 🔍 Testing Checklist

### Before Deployment
- [ ] Test locally with valid Gmail App Password
  ```bash
  # Run backend: python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
  # Test password reset endpoint
  curl -X POST http://localhost:8000/api/auth/request-password-reset \
    -H "Content-Type: application/json" \
    -d '{"email": "test@example.com"}'
  ```

- [ ] Check backend logs for:
  - "📧 Sending email to..." messages
  - "✓ Email sent successfully..." messages
  - No "✗ Failed to send email" messages (unless intentionally testing)

### After Deployment to Render
- [ ] Verify Render environment variables are set:
  - DATABASE_URL ✓
  - SMTP_USER = timesheetick@gmail.com ✓
  - SMTP_PASSWORD = vdbmlahkxfpplxux ✓
  - SMTP_HOST = smtp.gmail.com ✓
  - SMTP_PORT = 587 ✓

- [ ] Test password reset from frontend:
  1. Go to /forgot-password
  2. Enter email address
  3. Should see success message or error with details
  4. Check Render logs for email sending status

- [ ] Test registration from frontend:
  1. Go to /register
  2. Create new account
  3. Should see "Please check your email" message
  4. Check email for verification link
  5. Check Render logs for "📧 Sending email" messages

### Error Scenarios to Test
- [ ] **Invalid Email Address**: Should still show "link sent" (security)
- [ ] **Network Timeout**: Stop SMTP connection, should show service unavailable
- [ ] **Wrong Password**: Set fake SMTP password, should show error after timeout
- [ ] **Multiple Requests**: Send 5+ requests rapidly, should show rate limit error

## 📋 Render Deployment Steps

1. **Push Code to GitHub**
   ```bash
   git add -A
   git commit -m "Fix email error handling in frontend and backend"
   git push
   ```

2. **Verify Environment Variables on Render**
   - Go to Service Settings → Environment
   - Confirm all SMTP variables are present
   - Do NOT commit .env to GitHub

3. **Trigger Redeploy**
   - Go to Service Dashboard
   - Click three-dot menu → Redeploy
   - Wait for build to complete

4. **Monitor Logs**
   - Go to Logs tab
   - Look for startup messages
   - Test functionality and watch for email logs

## 🚨 Troubleshooting

### If Email Still Times Out on Render
1. Verify SMTP credentials are correct in .env:
   - SMTP_PASSWORD should be 16-char app password, NOT regular password
   - Get new app password from: https://myaccount.google.com/apppasswords

2. Check if Render can reach Gmail:
   - Render servers might be blocked from SMTP ports
   - Consider alternative email service (SendGrid, Resend, etc.)

3. Check Render logs for exact error:
   - Look for "Failed to send email:" messages
   - See full traceback for debugging

### If Frontend Shows Success But Email Didn't Send
- This is FIXED in this version
- Frontend now shows error if backend email fails
- Check Render logs for: "✗ Failed to send email"

### If Users Can't Verify Email After Registration
- Check if verification email was actually sent
- Look in Render logs for "📧 Sending email to" messages
- Ask user to check spam/promotions folder
- Use resend verification endpoint if needed

## 📊 Monitoring

### Healthy System Signs
```
✓ Email sent successfully to user@example.com
✓ Password reset link has been sent to your email
✓ Verification email sent
```

### Warning Signs
```
⚠ Email not configured (missing SMTP credentials)
⚠ Failed to send password reset email to...
✗ Connection timeout to smtp.gmail.com:587
```

## 🔗 Useful Links
- Gmail App Password: https://myaccount.google.com/apppasswords
- Render Logs: https://dashboard.render.com → Select Service → Logs
- Render Environment: https://dashboard.render.com → Select Service → Environment
- Gmail SMTP Info: https://support.google.com/a/answer/176600

## 📝 Notes
- Gmail App Password: `vdbmlahkxfpplxux` (keep secure!)
- Port 587 is correct (TLS, not SSL which is 465)
- Timeouts set to 15 seconds total per email send
- All email sends are logged with timestamps
