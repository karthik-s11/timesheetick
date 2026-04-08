# RENDER DEPLOYMENT SETUP GUIDE

## Email Configuration Issue

The error "Failed to send email: Timed out connecting to smtp.gmail.com on port 587" indicates that the backend cannot reach Gmail's SMTP server. This is likely due to:

1. **Missing Gmail App Password** - Gmail now requires an "App Password" for SMTP access, not your regular password
2. **Missing SMTP Credentials** - Environment variables not set on Render
3. **Network Firewall** - Render may need to be allowed to connect to Gmail

### Solution: Set Up Gmail App Password

1. **Enable 2-Factor Authentication (if not already enabled):**
   - Go to myaccount.google.com
   - Click "Security" in the left panel
   - Enable 2-Step Verification

2. **Generate App Password:**
   - Go to myaccount.google.com/apppasswords
   - Select "Mail" and "Windows Computer" (or your device)
   - Google will generate a 16-character password
   - Copy this password

3. **Set Render Environment Variables:**
   - Go to your Render service dashboard
   - Click "Environment" in the left panel
   - Add these variables:
     ```
     SMTP_USER=your-email@gmail.com
     SMTP_PASSWORD=xxxx-xxxx-xxxx-xxxx (the 16-char app password)
     SMTP_HOST=smtp.gmail.com
     SMTP_PORT=587
     SMTP_FROM=your-email@gmail.com
     ```

## Port Binding Issue

The error "Bind your service to at least one port" means the backend isn't binding to the PORT environment variable that Render provides.

### Solution: Verify Procfile and Configuration

Your `Procfile` should be:
```
web: uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

This is already correct in your project.

### Ensure Environment Variables are Set on Render:

- `PORT` - Render automatically sets this (usually 10000)
- `DATABASE_URL` - Your Neon PostgreSQL connection string
- All SMTP variables mentioned above

### Deployment Steps:

1. **Push to GitHub**
   ```bash
   git add .
   git commit -m "Fix port binding and email configuration"
   git push
   ```

2. **Redeploy on Render**
   - Go to your Render dashboard
   - Click the three dots menu on your service
   - Select "Redeploy"
   - Wait for deployment to complete

3. **Check Logs**
   - Click "Logs" in the service dashboard
   - Look for messages like:
     - "🚀 Starting server on 0.0.0.0:10000"
     - "✓ API startup completed successfully"
     - "✓ Database tables initialized"

## Troubleshooting

### If still getting timeout errors:

1. **Check credentials:**
   ```bash
   # Test from local environment first
   python -c "
   import os
   os.environ['SMTP_USER'] = 'your-email@gmail.com'
   os.environ['SMTP_PASSWORD'] = 'your-app-password'
   print('Credentials set, try sending test email')
   "
   ```

2. **Try Alternative SMTP Port:**
   - Some networks block port 587
   - Try port 465 (implicit SSL) instead
   - Update environment variables on Render

3. **Contact Render Support:**
   - If Render is blocked from Gmail's servers
   - Request network access to SMTP providers

## Health Check

Once deployed, test these endpoints:

```bash
# Health check
curl https://your-render-app.onrender.com/health

# API status
curl https://your-render-app.onrender.com/

# Should return: {"status": "online", "message": "TimeTracker API"}
```

## Files Updated

- `backend/app/main.py` - Added notifications router and better logging
- `backend/app/services/email_service.py` - Added better error handling and timeouts
- `backend/wsgi.py` - Created proper WSGI entry point
- `backend/Procfile` - Already configured correctly

## Next Steps

1. Add Gmail App Password to Render environment variables
2. Redeploy the service
3. Check logs for successful startup message
4. Test email sending by using password reset feature
