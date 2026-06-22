import axios from 'axios';

// Ensure this matches your Render URL in Vercel Environment Variables
const API_BASE_URL = process.env.REACT_APP_API_URL || 'https://timetracker-api-m8k7.onrender.com/api';
const BACKEND_BASE = API_BASE_URL.replace('/api', '');

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 30000, // 30s timeout so requests don't hang forever
});

// ─── Maintenance Mode Detection ──────────────────────────────────────────────
// Status codes that indicate the backend is down / deploying
const MAINTENANCE_STATUSES = new Set([502, 503, 504]);
let maintenanceActive = false;
let recoveryInterval = null;

const fireMaintenanceEvent = () => {
  if (!maintenanceActive) {
    maintenanceActive = true;
    window.dispatchEvent(new CustomEvent('app:maintenance'));
    // Poll the health endpoint every 15 s until the backend comes back
    if (!recoveryInterval) {
      recoveryInterval = setInterval(async () => {
        try {
          const res = await fetch(`${BACKEND_BASE}/health`, { method: 'GET', cache: 'no-store' });
          if (res.ok) {
            maintenanceActive = false;
            clearInterval(recoveryInterval);
            recoveryInterval = null;
            window.dispatchEvent(new CustomEvent('app:recovered'));
          }
        } catch (_) { /* still down, keep polling */ }
      }, 15000);
    }
  }
};

// Keep backend warm: ping /health every 10 minutes to prevent Render cold starts
const pingBackend = () => {
  fetch(`${BACKEND_BASE}/health`, { method: 'GET', cache: 'no-store' }).catch(() => {});
};
pingBackend(); // Ping immediately on app load
setInterval(pingBackend, 10 * 60 * 1000); // Then every 10 minutes

// Request interceptor to add auth token
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Response interceptor to handle errors
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error.response?.status;
    const isNetworkError = !error.response && (error.code === 'ECONNABORTED' || error.message === 'Network Error');

    // Trigger maintenance overlay for gateway errors or complete network failures
    if (MAINTENANCE_STATUSES.has(status) || isNetworkError) {
      fireMaintenanceEvent();
    }

    if (status === 401) {
      localStorage.removeItem('token');
      localStorage.removeItem('user');
      window.location.href = '/';
    }
    return Promise.reject(error);
  }
);

// Auth API
export const authAPI = {
  // Corrected path and data mapping
  login: async (identifier, password) => {
    const response = await api.post('/auth/login', { identifier, password });
    return response; 
  },
  logout: () => api.post('/auth/logout'),
  register: (data) => api.post('/auth/register', data),
  verifyEmail: (token) => api.get(`/auth/verify-email?token=${token}`),
  resendVerification: (email) => api.post('/auth/resend-verification', null, { params: { email } }),
  requestPasswordReset: (email) => api.post('/auth/request-password-reset', { email }),
  resetPassword: (token, newPassword) => api.post('/auth/reset-password', { token, new_password: newPassword }),
  verifyFirstLogin: (data) => api.post('/auth/verify-first-login', data),
  // Corrected path
  getCurrentUser: () => api.get('/users/me'),
};

// Users API
export const usersAPI = {
  list: (params) => api.get('/users', { params }),
  get: (id) => api.get(`/users/${id}`),
  create: (data) => api.post('/users', data),
  update: (id, data) => api.put(`/users/${id}`, data),
  delete: (id) => api.delete(`/users/${id}`),
  updateRoles: (id, roles) => api.put(`/users/${id}/roles`, roles),
  getManagers: () => api.get('/users/managers/list'),
  resetPassword: (id, newPassword) => api.post(`/users/${id}/reset-password`, { new_password: newPassword }),
  updateMyPassword: (data) => api.post('/users/me/password', data),
  getMyProfile: () => api.get('/users/me'),
  updateMyUsername: (username) => api.patch(`/users/me/username?username=${encodeURIComponent(username)}`),
  updateMyTimezone: (timezone) => api.patch(`/users/me/timezone?timezone=${encodeURIComponent(timezone)}`),
};

// Projects API
export const projectsAPI = {
  // Removed redundant /projects/projects
  list: (params) => api.get('/projects', { params }),
  get: (id) => api.get(`/projects/${id}`),
  create: (data) => api.post('/projects', data),
  update: (id, data) => api.put(`/projects/${id}`, data),
  delete: (id) => api.delete(`/projects/${id}`),
  getMembers: (id) => api.get(`/projects/${id}/members`),
  addMember: (id, data) => api.post(`/projects/${id}/members`, data),
  removeMember: (projectId, userId) => api.delete(`/projects/${projectId}/members/${userId}`),
};

// Time Entries API
export const timeEntriesAPI = {
  // Removed redundant /time-entries/time-entries
  list: (params) => api.get('/time-entries', { params }),
  get: (id) => api.get(`/time-entries/${id}`),
  create: (data) => api.post('/time-entries', data),
  update: (id, data) => api.put(`/time-entries/${id}`, data),
  delete: (id) => api.delete(`/time-entries/${id}`),
  approve: (id, data) => api.post(`/time-entries/${id}/approve`, data),
  reject: (id, data) => api.post(`/time-entries/${id}/reject`, data),
  resubmit: (id, data) => api.post(`/time-entries/${id}/resubmit`, data),
  getPendingApprovals: (params) => api.get('/time-entries/pending/approvals', { params }),
  bulkApprove: (entryIds) => api.post('/time-entries/bulk-approve', { entry_ids: entryIds }),
  bulkReject: (entryIds, reason) => api.post('/time-entries/bulk-reject', { entry_ids: entryIds, rejection_reason: reason }),
  bulkApproveFiltered: (params) => api.post('/time-entries/bulk-approve-filtered', null, { params }),
  addComment: (id, comment) => api.post(`/time-entries/${id}/comments`, { comment }),
};

// Reports API
export const reportsAPI = {
  getSummary: (params) => api.get('/reports/summary', { params }),
  getDaily: (params) => api.get('/reports/daily', { params }),
  getByReportingArea: (params) => api.get('/reports/by-reporting-area', { params }),
  getUserReport: (userId, params) => api.get(`/reports/user/${userId}`, { params }),
};

// Notifications API
export const notificationsAPI = {
  getNotifications: (params) => api.get('/notifications', { params }),
  markAsRead: (id) => api.patch(`/notifications/${id}/read`),
  markAllAsRead: () => api.post('/notifications/read-all'),
  clearAll: () => api.post('/notifications/clear-all'),
};

export const importAPI = {
  users: (file) => {
    const formData = new FormData();
    formData.append('file', file);
    return api.post('/users/import', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },
  projects: (file) => {
    const formData = new FormData();
    formData.append('file', file);
    return api.post('/projects/import', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },
  timeEntries: (file) => {
    const formData = new FormData();
    formData.append('file', file);
    return api.post('/time-entries/import', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },
};

export const supportAPI = {
  submitFeedback: (data) => api.post('/support/feedback', data),
};

export default api;