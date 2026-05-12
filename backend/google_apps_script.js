/**
 * Google Apps Script for Timetracker External Integrations
 * 
 * Instructions:
 * 1. Go to https://script.google.com
 * 2. Create a new project.
 * 3. Paste this code.
 * 4. Fill in the variables below.
 * 5. Set up Triggers (Clock icon):
 *    - nightlySync: Nightly (e.g., 1 AM - 2 AM)
 *    - dailyAttendanceReminder: Daily (e.g., 8 AM - 9 AM)
 */

var BACKEND_URL = "https://your-backend-on-render.com"; // Change to your actual backend URL
var CRON_SECRET = "tickmarks_cron_secure_99";
var GREYTHR_USERNAME = "YOUR_GREYTHR_ID";
var GREYTHR_PASSWORD = "YOUR_GREYTHR_PASSWORD";
var ADMIN_EMAIL = "karthiksureshiyer@gmail.com";

/**
 * Nightly trigger to sync employees.
 */
function nightlySync() {
  var url = BACKEND_URL + "/api/external/sync-greythr";
  var payload = {
    "username": GREYTHR_USERNAME,
    "password": GREYTHR_PASSWORD
  };
  var options = {
    "method": "post",
    "contentType": "application/json",
    "headers": {
      "X-Cron-Secret": CRON_SECRET
    },
    "payload": JSON.stringify(payload),
    "muteHttpExceptions": true
  };
  
  try {
    var response = UrlFetchApp.fetch(url, options);
    Logger.log("Sync Response: " + response.getContentText());
  } catch (e) {
    Logger.log("Error during sync trigger: " + e.toString());
  }
}

/**
 * Daily reminder to push attendance.
 */
function dailyAttendanceReminder() {
  var magicUrl = BACKEND_URL + "/api/external/push-attendance-magic?" + 
                 "token=" + CRON_SECRET + 
                 "&username=" + encodeURIComponent(GREYTHR_USERNAME) + 
                 "&password=" + encodeURIComponent(GREYTHR_PASSWORD);
                 
  var subject = "TimeTracker: Magic Attendance Push";
  var body = "Good morning! Click the link below to push your attendance to greytHR automatically:\n\n" +
             magicUrl + "\n\n" +
             "Note: This link will trigger the automation script on the backend.";
  
  var htmlBody = "<h3>Good morning!</h3>" +
                 "<p>Click the button below to push your attendance to greytHR automatically:</p>" +
                 "<a href='" + magicUrl + "' style='background-color: #0d9488; color: white; padding: 15px 25px; text-decoration: none; border-radius: 8px; font-weight: bold; display: inline-block;'>Push Attendance Now</a>" +
                 "<p style='font-size: 11px; color: #666; margin-top: 20px;'>Note: This link triggers the Playwright automation script on the backend server.</p>";

  MailApp.sendEmail({
    to: ADMIN_EMAIL,
    subject: subject,
    htmlBody: htmlBody
  });
  
  Logger.log("Attendance reminder sent.");
}
