import React, { useState, useEffect, useRef, useCallback } from 'react';
import { usersAPI, importAPI } from '../services/api';
import useAuthStore from '../stores/authStore';
import {
  Plus,
  X,
  Edit2,
  Trash2,
  Shield,
  UserPlus,
  Search,
} from 'lucide-react';

const TIMEZONES = [
  { value: 'Asia/Kolkata', label: 'India (Kolkata)' },
  { value: 'America/New_York', label: 'US Eastern (New York)' },
  { value: 'America/Chicago', label: 'US Central (Chicago)' },
  { value: 'America/Denver', label: 'US Mountain (Denver)' },
  { value: 'America/Los_Angeles', label: 'US Pacific (Los Angeles)' },
  { value: 'Europe/London', label: 'UK (London)' },
  { value: 'Europe/Paris', label: 'Europe (Paris)' },
  { value: 'Asia/Dubai', label: 'UAE (Dubai)' },
  { value: 'Asia/Singapore', label: 'Singapore' },
  { value: 'Australia/Sydney', label: 'Australia (Sydney)' },
  { value: 'UTC', label: 'UTC' },
];

const EMPTY_FORM = {
  name: '',
  email: '',
  username: '',
  password: '',
  parent_id: '',
  roles: ['Member'],
  status: true,
  timezone: 'Asia/Kolkata',
};

const UserProvisioning = () => {
  const { isAdmin } = useAuthStore();
  const [users, setUsers] = useState([]);
  const [managers, setManagers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [selectedUser, setSelectedUser] = useState(null);
  const [searchTerm, setSearchTerm] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [page, setPage] = useState(1);
  const [paginationInfo, setPaginationInfo] = useState({
    page: 1,
    size: 10,
    total_records: 0,
    total_pages: 1
  });
  const [sortBy, setSortBy] = useState('name');
  const [sortDir, setSortDir] = useState('asc');
  const [showBulkModal, setShowBulkModal] = useState(false);
  const [hoveredUserId, setHoveredUserId] = useState(null);
  const [tooltipPos, setTooltipPos] = useState({ x: 0, y: 0 });
  const [formData, setFormData] = useState(EMPTY_FORM);

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(searchTerm), 500);
    return () => clearTimeout(timer);
  }, [searchTerm]);

  useEffect(() => {
    setPage(1);
  }, [debouncedSearch, sortBy, sortDir]);

  useEffect(() => {
    fetchUsers(page, debouncedSearch, sortBy, sortDir);
  }, [page, debouncedSearch, sortBy, sortDir]);

  useEffect(() => {
    fetchManagers();
  }, []);

  const fetchUsers = async (pageNum = page, search = debouncedSearch, sort = sortBy, dir = sortDir) => {
    setLoading(true);
    try {
      const response = await usersAPI.list({
        page: pageNum,
        size: 10,
        search: search || undefined,
        sort_by: sort,
        sort_dir: dir,
      });
      const newUsers = response?.data?.data?.users || [];
      setUsers(newUsers);

      if (response?.data?.data) {
        setPaginationInfo({
          page: response.data.data.page,
          size: response.data.data.size,
          total_records: response.data.data.total,
          total_pages: response.data.data.total_pages
        });
      }
    } catch (error) {
      console.error('Error fetching users:', error);
    } finally {
      setLoading(false);
    }
  };

  const fetchManagers = async () => {
    try {
      const response = await usersAPI.getManagers();
      setManagers(Array.isArray(response?.data?.data) ? response.data.data : []);
    } catch (error) {
      console.error('Error fetching managers:', error);
      setManagers([]);
    }
  };

  const renderPagination = () => {
    const { page: currPage, size: currSize, total_records, total_pages } = paginationInfo;
    if (total_pages <= 1) return null;

    const startRecord = (currPage - 1) * currSize + 1;
    const endRecord = Math.min(currPage * currSize, total_records);

    // Generate page numbers to display
    const pageNumbers = [];
    const maxVisiblePages = 5;
    let startPage = Math.max(1, currPage - Math.floor(maxVisiblePages / 2));
    let endPage = Math.min(total_pages, startPage + maxVisiblePages - 1);

    if (endPage - startPage + 1 < maxVisiblePages) {
      startPage = Math.max(1, endPage - maxVisiblePages + 1);
    }

    for (let i = startPage; i <= endPage; i++) {
      pageNumbers.push(i);
    }

    return (
      <div className="premium-pagination">
        <div className="premium-pagination-info">
          Showing <span style={{ fontWeight: 600 }}>{startRecord}</span> to{' '}
          <span style={{ fontWeight: 600 }}>{endRecord}</span> of{' '}
          <span style={{ fontWeight: 600 }}>{total_records}</span> entries
        </div>
        <div className="premium-pagination-controls">
          <button
            className="premium-pagination-btn"
            onClick={() => setPage(1)}
            disabled={currPage === 1}
            title="First Page"
          >
            &lt;&lt;
          </button>
          <button
            className="premium-pagination-btn"
            onClick={() => setPage(prev => Math.max(prev - 1, 1))}
            disabled={currPage === 1}
            title="Previous Page"
          >
            &lt;
          </button>
          
          {startPage > 1 && (
            <>
              <button className="premium-pagination-btn" onClick={() => setPage(1)}>1</button>
              {startPage > 2 && <span style={{ padding: '0 4px', color: 'var(--text-secondary)' }}>...</span>}
            </>
          )}

          {pageNumbers.map(num => (
            <button
              key={num}
              className={`premium-pagination-btn ${currPage === num ? 'active' : ''}`}
              onClick={() => setPage(num)}
            >
              {num}
            </button>
          ))}

          {endPage < total_pages && (
            <>
              {endPage < total_pages - 1 && <span style={{ padding: '0 4px', color: 'var(--text-secondary)' }}>...</span>}
              <button className="premium-pagination-btn" onClick={() => setPage(total_pages)}>{total_pages}</button>
            </>
          )}

          <button
            className="premium-pagination-btn"
            onClick={() => setPage(prev => Math.min(prev + 1, total_pages))}
            disabled={currPage === total_pages}
            title="Next Page"
          >
            &gt;
          </button>
          <button
            className="premium-pagination-btn"
            onClick={() => setPage(total_pages)}
            disabled={currPage === total_pages}
            title="Last Page"
          >
            &gt;&gt;
          </button>
        </div>
      </div>
    );
  };

  const resetForm = () => {
    setSelectedUser(null);
    setFormData(EMPTY_FORM);
  };

  const openCreateModal = async () => {
    resetForm();
    await fetchManagers(); // Fetch managers before showing modal
    setShowModal(true);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      if (selectedUser) {
        await usersAPI.update(selectedUser.id, {
          name: formData.name,
          email: formData.email,
          username: formData.username,
          status: formData.status,
          parent_id: formData.parent_id === '' ? null : parseInt(formData.parent_id, 10),
          timezone: formData.timezone,
        });
        await usersAPI.updateRoles(selectedUser.id, formData.roles);
      } else {
        await usersAPI.create({
          ...formData,
          parent_id: formData.parent_id === '' ? null : parseInt(formData.parent_id, 10),
        });
      }
      setShowModal(false);
      resetForm();
      fetchUsers(1, debouncedSearch, sortBy, sortDir, true);
    } catch (error) {
      console.error('Error saving user:', error);
      alert(error?.response?.data?.message || 'Failed to save user. Check email, username, and manager details.');
    }
  };

  const handleEdit = async (user) => {
    setSelectedUser(user);
    setFormData({
      name: user.name,
      email: user.email,
      username: user.username || '',
      password: '',
      parent_id: user.parent_id || '',
      roles: user.roles.map((role) => role.value),
      status: user.status,
      timezone: user.timezone || 'Asia/Kolkata',
    });
    await fetchManagers(); // Fetch managers before showing modal
    setShowModal(true);
  };

  const handleDelete = async (userId, hardDelete = false) => {
    const msg = hardDelete
      ? 'Are you sure you want to mark this user for PERMANENT deletion? All data will be purged in 30 days.'
      : 'Are you sure you want to deactivate this user?';

    if (!window.confirm(msg)) return;

    try {
      await usersAPI.delete(userId, { params: { hard_delete: hardDelete } });
      fetchUsers(1, debouncedSearch, sortBy, sortDir, true);
    } catch (error) {
      console.error('Error deleting user:', error);
      alert(error?.response?.data?.detail || 'Action failed');
    }
  };

  const handleToggleStatus = async (user) => {
    try {
      await usersAPI.update(user.id, { status: !user.status });
      fetchUsers(1, debouncedSearch, sortBy, sortDir, true);
    } catch (error) {
      console.error('Error toggling status:', error);
      alert('Failed to update status');
    }
  };

  const handleFileChange = async (e) => {
    const file = e.target.files[0];
    e.target.value = '';
    if (!file) return;

    if (file.size > 2 * 1024 * 1024) {
      alert('File size exceeds 2MB limit.');
      return;
    }

    setLoading(true);
    setShowBulkModal(false);
    try {
      const response = await importAPI.users(file);
      const payload = response?.data?.data || {};
      alert(`Bulk Import Complete!\nSuccessfully created: ${payload.success_count}\nFailed: ${payload.failure_count}`);
      fetchUsers(1, debouncedSearch, sortBy, sortDir, true);
    } catch (error) {
      alert(error?.response?.data?.message || 'User import failed');
    } finally {
      setLoading(false);
    }
  };

  const handleRoleChange = (role) => {
    setFormData((prev) => ({
      ...prev,
      roles: prev.roles.includes(role)
        ? prev.roles.filter((item) => item !== role)
        : [...prev.roles, role],
    }));
  };

  const getRoleBadgeClass = (role) => {
    switch (role) {
      case 'Admin':
        return 'role-badge admin';
      case 'Manager':
        return 'role-badge manager';
      default:
        return 'role-badge member';
    }
  };

  if (loading && page === 1) {
    return <div className="loading-container"><div className="spinner"></div></div>;
  }

  return (
    <div className="page-wrapper">
      <header className="header">
        <div className="header-title">
          <h2>User Provisioning</h2>
          <p>Manage users and role assignments</p>
        </div>
        <div className="header-actions">
          <div className="search-container">
            <Search className="search-icon" size={18} />
            <input
              type="text"
              className="form-input search-input"
              placeholder="Search users..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
          </div>
          <div className="search-container" style={{ minWidth: '180px' }}>
            <select
              className="form-input"
              style={{ paddingLeft: '10px' }}
              value={`${sortBy}-${sortDir}`}
              onChange={(e) => {
                const [newSortBy, newSortDir] = e.target.value.split('-');
                setSortBy(newSortBy);
                setSortDir(newSortDir);
              }}
            >
              <option value="name-asc">Alphabetical (A-Z)</option>
              <option value="name-desc">Alphabetical (Z-A)</option>
              <option value="created_at-desc">Date Added (Newest)</option>
              <option value="created_at-asc">Date Added (Oldest)</option>
              <option value="active-desc">Most Active</option>
            </select>
          </div>
          <button className="btn btn-secondary" onClick={() => setShowBulkModal(true)}>
            <Plus size={18} /> Bulk Import (CSV)
          </button>
          <button className="btn btn-primary" onClick={openCreateModal}>
            <UserPlus size={18} /> Add User
          </button>
        </div>
      </header>

      <div className="page-content">
        <div className="card" style={{ maxWidth: '100%', overflow: 'visible' }}>
          <div className="card-header">
            <h3 className="card-title">All Users ({paginationInfo.total_records})</h3>
          </div>
          
          {renderPagination()}

          <div className="table-container" style={{ overflowX: 'auto', width: '100%' }}>
            <table className="table" style={{ width: '100%', minWidth: '900px' }}>
              <thead>
                <tr>
                  <th style={{ width: '25%' }}>User</th>
                  <th style={{ width: '30%' }}>Email</th>
                  <th style={{ width: '15%' }}>Roles</th>
                  <th style={{ width: '15%' }}>Manager</th>
                  <th style={{ width: '8%' }}>Status</th>
                  <th style={{ width: '7%' }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {users.map((user) => {
                  return (
                    <tr key={user.id}>
                      <td>
                        <div className="flex items-center gap-3">
                          <div className="avatar">{user.name.split(' ').map((n) => n[0]).join('').slice(0, 2)}</div>
                          <div style={{ minWidth: 0, position: 'relative', flex: 1 }}>
                            <div
                              className="font-medium"
                              style={{ whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', cursor: 'default' }}
                              onMouseEnter={(e) => {
                                if (user.username) {
                                  setHoveredUserId(user.id);
                                  setTooltipPos({ x: e.clientX, y: e.clientY });
                                }
                              }}
                              onMouseLeave={() => setHoveredUserId(null)}
                            >
                              {user.name}
                            </div>
                            <div className="text-xs text-muted">ID: {user.id}</div>
                          </div>
                        </div>
                        {hoveredUserId === user.id && user.username && (
                          <div
                            style={{
                              position: 'fixed',
                              left: tooltipPos.x + 12,
                              top: tooltipPos.y - 36,
                              background: 'var(--bg-card, #1e293b)',
                              color: 'var(--text-on-dark, #f1f5f9)',
                              padding: '5px 10px',
                              borderRadius: '6px',
                              fontSize: '12px',
                              fontWeight: 500,
                              pointerEvents: 'none',
                              zIndex: 9999,
                              whiteSpace: 'nowrap',
                              boxShadow: '0 4px 12px rgba(0,0,0,0.2)',
                            }}
                          >
                            @{user.username}
                          </div>
                        )}
                      </td>
                      <td style={{ fontSize: '13px', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                        <div style={{ whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }} title={user.email}>
                          {user.email}
                        </div>
                      </td>
                      <td>
                        <div className="flex gap-1 flex-wrap">
                          {user.roles.map((role) => (
                            <span key={role.id} className={getRoleBadgeClass(role.value)} style={{ fontSize: '11px', padding: '3px 8px', whiteSpace: 'nowrap' }}>
                              {role.value}
                            </span>
                          ))}
                        </div>
                      </td>
                      <td style={{ fontSize: '13px', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                        <div style={{ whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }} title={user.manager_name || '-'}>
                          {user.manager_name || '-'}
                        </div>
                      </td>
                      <td>
                        <span className={`badge badge-${user.status ? 'active' : 'inactive'}`}>
                          {user.status ? 'Active' : 'Inactive'}
                        </span>
                      </td>
                      <td>
                        <div className="flex gap-1">
                          <button
                            className="btn btn-icon"
                            style={{ padding: '4px', color: user.status ? 'var(--warning)' : 'var(--success)' }}
                            onClick={() => handleToggleStatus(user)}
                            title={user.status ? 'Deactivate' : 'Activate'}
                          >
                            <Shield size={16} />
                          </button>
                          <button className="btn btn-icon" style={{ padding: '4px' }} onClick={() => handleEdit(user)} title="Edit">
                            <Edit2 size={16} />
                          </button>
                          <button
                            className="btn btn-icon"
                            style={{ padding: '4px', color: '#ef4444' }}
                            onClick={() => handleDelete(user.id, true)}
                            title="Permanent Delete (30 Day Queue)"
                          >
                            <Trash2 size={16} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {renderPagination()}
        </div>
      </div>

      {showModal && (
        <div className="premium-drawer-overlay" onClick={() => setShowModal(false)}>
          <div className="premium-drawer" onClick={(e) => e.stopPropagation()}>
            <div className="drawer-header">
              <h3>{selectedUser ? 'Edit User' : 'Create New User'}</h3>
              <button className="btn btn-icon" onClick={() => setShowModal(false)}>
                <X size={24} />
              </button>
            </div>
            <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0, overflow: 'hidden' }}>
              <div className="drawer-body">
                <div className="form-group">
                  <label className="form-label">Full Name</label>
                  <input type="text" className="form-input" value={formData.name} onChange={(e) => setFormData({ ...formData, name: e.target.value })} required />
                </div>
                <div className="form-group">
                  <label className="form-label">Email Address</label>
                  <input type="email" className="form-input" value={formData.email} onChange={(e) => setFormData({ ...formData, email: e.target.value })} required />
                </div>
                <div className="form-group">
                  <label className="form-label">Username</label>
                  <input type="text" className="form-input" value={formData.username} onChange={(e) => setFormData({ ...formData, username: e.target.value })} />
                </div>

                <div className="form-group" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', background: '#f8fafc', padding: '12px', borderRadius: '8px', border: '1px solid var(--border)', marginBottom: '24px' }}>
                  <div>
                    <label className="form-label" style={{ marginBottom: '4px' }}>Account Status</label>
                    <span style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>{formData.status ? 'Active - Can Log In' : 'Deactivated'}</span>
                  </div>
                  <button type="button" onClick={() => setFormData({ ...formData, status: !formData.status })} style={{ width: '48px', height: '24px', borderRadius: '12px', background: formData.status ? 'var(--primary)' : '#cbd5e1', position: 'relative', border: 'none', cursor: 'pointer' }}>
                    <div style={{ width: '18px', height: '18px', borderRadius: '50%', background: 'white', position: 'absolute', top: '3px', left: formData.status ? '27px' : '3px', transition: 'all 0.2s' }} />
                  </button>
                </div>

                {!selectedUser && (
                  <div className="form-group">
                    <label className="form-label">Initial Password</label>
                    <input type="password" className="form-input" value={formData.password} onChange={(e) => setFormData({ ...formData, password: e.target.value })} required />
                  </div>
                )}
                <div className="form-group">
                  <label className="form-label">User's Timezone</label>
                  <select className="form-select" value={formData.timezone} onChange={(e) => setFormData({ ...formData, timezone: e.target.value })}>
                    {TIMEZONES.map((tz) => <option key={tz.value} value={tz.value}>{tz.label}</option>)}
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label">Reporting Manager</label>
                  <select className="form-select" value={formData.parent_id} onChange={(e) => setFormData({ ...formData, parent_id: e.target.value })}>
                    <option value="">No Manager</option>
                    {managers.map((manager) => <option key={manager.id} value={manager.id}>{manager.name}</option>)}
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label">Access Roles</label>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                    {['Admin', 'Manager', 'Member'].map((role) => (
                      <label key={role} style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
                        <input type="checkbox" checked={formData.roles.includes(role)} onChange={() => handleRoleChange(role)} />
                        <span>{role}</span>
                      </label>
                    ))}
                  </div>
                </div>
              </div>
              <div className="drawer-footer">
                <button type="button" className="btn btn-secondary" onClick={() => setShowModal(false)}>Cancel</button>
                <button type="submit" className="btn btn-primary">{selectedUser ? 'Save Changes' : 'Create Account'}</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {showBulkModal && (
        <div className="premium-drawer-overlay" onClick={() => setShowBulkModal(false)}>
          <div className="premium-drawer" onClick={(e) => e.stopPropagation()}>
            <div className="drawer-header">
              <h3>Bulk Import</h3>
              <button className="btn btn-icon" onClick={() => setShowBulkModal(false)}>
                <X size={24} />
              </button>
            </div>
            <div className="drawer-body">
              <input type="file" accept=".csv" onChange={handleFileChange} />
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default UserProvisioning;
