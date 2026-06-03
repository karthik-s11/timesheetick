# CORS and API Issues Fix Guide

## Issues Identified

1. **CORS Errors**: "Access to fetch at 'https://timetracker-api-m8k7.onrender.com/api/time-entries/62/reject' from origin 'http://localhost:3000' has been blocked by CORS policy"
2. **Create Project Failing**
3. **Reject Entry Failing**

## Root Cause

The CORS errors occur when:
- The backend API on Render is sleeping (free tier limitation)
- The backend returns an error before CORS headers are added
- Network connectivity issues

## Changes Made

### 1. Backend CORS Configuration Updated (`backend/app/main.py`)

**Changes:**
- Changed `allow_methods` from specific list to `["*"]` for broader compatibility
- Increased `max_age` from 600 to 3600 seconds for better caching
- Ensured all required routes are properly registered including support router
- Added timezone column migration for users table

### 2. Frontend User Provisioning Fixed (`frontend/src/components/UserProvisioning.js`)

**Changes:**
- Fixed reporting manager list loading before modal opens
- Optimized table layout for better display
- Improved text overflow handling with ellipsis
- Better responsive design

## How to Fix the CORS Issues

### Option 1: Redeploy Backend to Render (Recommended)

1. **Commit the changes:**
   ```bash
   cd backend
   git add app/main.py
   git commit -m "Fix CORS configuration and add missing routes"
   git push
   ```

2. **Trigger Render deployment:**
   - Go to your Render dashboard
   - Find your backend service
   - Click "Manual Deploy" → "Deploy latest commit"
   - Wait for deployment to complete (usually 2-5 minutes)

3. **Verify the backend is running:**
   - Visit: https://timetracker-api-m8k7.onrender.com/health
   - Should return: `{"status": "healthy", "message": "API is running", "database": "healthy"}`

### Option 2: Wake Up the Backend

If the backend is just sleeping:
1. Visit https://timetracker-api-m8k7.onrender.com/ in your browser
2. Wait 30-60 seconds for it to wake up
3. Try your operations again

### Option 3: Test Locally

To test without deployment issues:

1. **Start the backend locally:**
   ```bash
   cd backend
   python -m uvicorn app.main:app --reload --port 8000
   ```

2. **Update frontend API URL temporarily:**
   - In `frontend/src/services/api.js`, change the API URL to `http://localhost:8000`

3. **Start the frontend:**
   ```bash
   cd frontend
   npm start
   ```

## Verification Steps

After redeploying, test these operations:

1. **Create Project:**
   - Go to Projects page
   - Click "Add Project"
   - Fill in details and submit
   - Should create successfully

2. **Reject Time Entry:**
   - Go to Approvals page
   - Find a pending entry
   - Click reject and provide reason
   - Should reject successfully

3. **User Provisioning:**
   - Go to User Provisioning
   - Click "Add User"
   - Verify reporting manager dropdown loads
   - Check table displays properly without horizontal scroll

## Common Issues and Solutions

### Issue: "Failed to fetch" Error
**Solution:** Backend is sleeping or down. Wake it up by visiting the health endpoint.

### Issue: CORS error persists after deployment
**Solution:** 
- Clear browser cache
- Hard refresh (Ctrl+Shift+R or Cmd+Shift+R)
- Check browser console for the actual error

### Issue: Backend won't start after deployment
**Solution:**
- Check Render logs for errors
- Verify all environment variables are set correctly
- Ensure database connection string is valid

## Backend Environment Variables Required

Make sure these are set in Render:

```
DATABASE_URL=<your-database-url>
SECRET_KEY=<your-secret-key>
SMTP_HOST=<smtp-server>
SMTP_PORT=587
SMTP_USER=<email>
SMTP_PASSWORD=<password>
FRONTEND_URL=https://timesheetick.vercel.app
ENVIRONMENT=production
```

## Testing Checklist

- [ ] Backend health endpoint responds
- [ ] Login works
- [ ] Create project works
- [ ] Approve/Reject time entries works
- [ ] User provisioning loads managers list
- [ ] Table displays properly without scroll issues

## Support

If issues persist after following this guide:
1. Check Render deployment logs
2. Check browser console for detailed error messages
3. Verify network connectivity
4. Try accessing from a different network/device
