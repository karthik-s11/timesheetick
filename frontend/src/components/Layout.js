import React, { useState } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import useAuthStore from '../stores/authStore';
import {
  LayoutDashboard,
  Calendar,
  CheckSquare,
  FolderKanban,
  BarChart3,
  Users,
  LogOut,
  ChevronLeft,
  ChevronRight,
  Bell,
  MessageSquare,
  Menu,
  X,
} from 'lucide-react';
import useNotificationStore from '../stores/notificationStore';
import { useEffect } from 'react';
import ErrorBoundary from './ErrorBoundary';
import FloatingSupport from './FloatingSupport';

const Layout = ({ children }) => {
  const navigate = useNavigate();
  const location = useLocation();
  const { user, logout, isAdmin, isManager } = useAuthStore();
  const { notifications, unreadCount, fetchNotifications, markAsRead, markAllAsRead } = useNotificationStore();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [showNotifications, setShowNotifications] = useState(false);

  useEffect(() => {
    if (user) {
      fetchNotifications();
      const interval = setInterval(fetchNotifications, 30000);
      return () => clearInterval(interval);
    }
  }, [user, fetchNotifications]);

  const navItems = [
    { path: '/dashboard', icon: LayoutDashboard, label: 'Dashboard' },
    { path: '/timesheets', icon: Calendar, label: 'Timesheets' },
    ...(isAdmin() || isManager()
      ? [{ path: '/approvals', icon: CheckSquare, label: 'Approvals' }]
      : []),
    { path: '/projects', icon: FolderKanban, label: 'Projects' },
    { path: '/reports', icon: BarChart3, label: 'Reports' },
    ...(isAdmin()
      ? [{ path: '/users', icon: Users, label: 'User Provisioning' }]
      : []),
  ];

  const handleLogout = () => {
    logout();
    navigate('/');
  };

  const getInitials = (name) => {
    return name
      ?.split(' ')
      .map((n) => n[0])
      .join('')
      .toUpperCase()
      .slice(0, 2) || 'U';
  };

  const getRoleBadgeClass = (role) => {
    switch (role) {
      case 'Admin': return 'role-badge admin';
      case 'Manager': return 'role-badge manager';
      default: return 'role-badge member';
    }
  };

  return (
    <>
      <div className="app-container">
        <aside
          className={`sidebar ${mobileOpen ? 'open' : ''}`}
          style={{ width: collapsed ? '80px' : '260px', transition: 'width 0.3s ease', position: 'relative' }}
        >
          <div className="sidebar-logo" style={{ padding: '20px', textAlign: 'center', position: 'relative' }}>
            <img
              src="/tickmarks-logo.png"
              alt="Tickmarks Logo"
              style={{
                height: collapsed ? '24px' : '40px',
                maxWidth: '100%',
                transition: 'height 0.3s ease'
              }}
            />
            {!collapsed && (
              <div style={{ color: 'white', fontWeight: 'bold', marginTop: '8px', fontSize: '18px' }}>
                Timesheet
              </div>
            )}

            {collapsed && (
              <div style={{ color: 'white', fontWeight: 'bold', marginTop: '8px', fontSize: '12px' }}>
                TM
              </div>
            )}
          </div>

          <nav className="sidebar-nav">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = location.pathname === item.path;
              return (
                <div
                  key={item.path}
                  className={`nav-item ${isActive ? 'active' : ''}`}
                  onClick={() => {
                    navigate(item.path);
                    setMobileOpen(false);
                  }}
                  title={collapsed ? item.label : ''}
                >
                  <Icon size={collapsed ? 18 : 20} />
                  {!collapsed && <span>{item.label}</span>}
                </div>
              );
            })}
          </nav>

          <div className="sidebar-footer">
            <div className="user-info" style={{ flexDirection: collapsed ? 'column' : 'row', alignItems: 'center' }}>
              <div className="user-avatar">{getInitials(user?.name)}</div>
              {!collapsed && (
                <div className="user-details">
                  <div className="user-name">{user?.name}</div>
                  <div className="user-role">
                    {user?.roles?.map((r) => (
                      <span key={r.id || r.value} className={getRoleBadgeClass(r.value)}>
                        {r.value}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
            {!collapsed && (
              <button
                className="btn btn-secondary"
                style={{
                  width: '100%',
                  marginTop: '16px',
                  background: 'rgba(255,255,255,0.1)',
                  color: 'white',
                  borderColor: 'rgba(255,255,255,0.2)'
                }}
                onClick={handleLogout}
              >
                <LogOut size={18} />
                Sign Out
              </button>
            )}
          </div>

          <button
            className="btn-icon"
            style={{
              position: 'absolute',
              right: 0,
              top: '50%',
              transform: 'translateY(-50%)',
              background: 'white',
              boxShadow: '0 2px 8px rgba(0,0,0,0.15)',
              borderRadius: '50%',
              width: '36px',
              height: '36px',
              padding: 0,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              zIndex: 100,
              border: '1px solid #e2e8f0',
              cursor: 'pointer',
              transition: 'background 0.2s',
            }}
            onClick={() => setCollapsed(!collapsed)}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? <ChevronRight size={22} /> : <ChevronLeft size={22} />}
          </button>
          {/* Collapse/Expand button attached to sidebar's right edge */}
          <button
            className="btn-icon"
            style={{
              position: 'absolute',
              right: '-18px',
              top: '50%',
              transform: 'translateY(-50%)',
              background: 'white',
              boxShadow: '0 2px 8px rgba(0,0,0,0.15)',
              borderRadius: '50%',
              width: '36px',
              height: '36px',
              padding: 0,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              zIndex: 100,
              border: '1px solid #e2e8f0',
              cursor: 'pointer',
              transition: 'background 0.2s',
            }}
            onClick={() => setCollapsed(!collapsed)}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? <ChevronRight size={22} /> : <ChevronLeft size={22} />}
          </button>
        </aside>

        {mobileOpen && (
          <div 
            className="sidebar-overlay" 
            onClick={() => setMobileOpen(false)}
          />
        )}

        <main className="main-content">
          <header className="top-bar">
            <button 
              className="btn-icon mobile-menu-btn" 
              onClick={() => setMobileOpen(true)}
            >
              <Menu size={20} />
            </button>
            <div className="top-bar-spacer"></div>
            <div className="top-bar-actions">
              <ErrorBoundary fallback={<div className="error-text">!</div>}>
                <div className="notification-wrapper">
                  <div 
                    className="notification-bell-container"
                    onClick={() => {
                      if (!showNotifications && unreadCount > 0) {
                        markAllAsRead();
                      }
                      setShowNotifications(!showNotifications);
                    }}
                    title="Notifications"
                  >
                    <Bell size={20} />
                    {unreadCount > 0 && (
                      <span className="notification-badge">{unreadCount}</span>
                    )}
                  </div>

                  {showNotifications && (
                    <div className="notifications-dropdown top-right">
                      <div className="notifications-header">
                        <h3>Notifications</h3>
                        {unreadCount > 0 && (
                          <button onClick={markAllAsRead}>Mark all read</button>
                        )}
                      </div>
                      <div className="notifications-list">
                        {notifications.length > 0 ? (
                          notifications.map(n => (
                            <div 
                              key={n.id} 
                              className={`notification-item ${!n.is_read ? 'unread' : ''}`}
                              onClick={() => {
                                if (!n.is_read) markAsRead(n.id);
                                if (n.link) navigate(n.link);
                                setShowNotifications(false);
                              }}
                            >
                              <div className="notification-title">{n.title}</div>
                              <div className="notification-message">{n.message}</div>
                              <div className="notification-time">
                                {new Date(n.created_at).toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })}
                              </div>
                            </div>
                          ))
                        ) : (
                          <div className="notification-empty">No notifications</div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              </ErrorBoundary>
            </div>
          </header>
          <div className="content-inner">
            {children}
          </div>
        </main>
      </div>
      {/* Only render FloatingSupport once, outside the main app container */}
      <FloatingSupport />
    </>
  );
};

export default Layout;