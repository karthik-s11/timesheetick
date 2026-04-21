import React, { useState, useEffect } from 'react';
import { usersAPI } from '../services/api';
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

const UserProvisioning = () => {
  const { isAdmin } = useAuthStore();
  const [users, setUsers] = useState([]);
  const [managers, setManagers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [selectedUser, setSelectedUser] = useState(null);
    const [searchTerm, setSearchTerm] = useState('');
    const [showBulkModal, setShowBulkModal] = useState(false);
    const [formData, setFormData] = useState({
        name: '',
        email: '',
        password: '',
        parent_id: '',
        roles: ['Member'],
    });

    useEffect(() => {
        fetchUsers();
        fetchManagers();
    }, []);

    const fetchUsers = async () => {
        setLoading(true);
        try {
            const response = await usersAPI.list();
            setUsers(response.data.data.users || []);
        } catch (error) {
            console.error('Error fetching users:', error);
        } finally {
            setLoading(false);
        }
    };

    const fetchManagers = async () => {
        try {
            const response = await usersAPI.getManagers();
            setManagers(response.data.data || []);
        } catch (error) {
            console.error('Error fetching managers:', error);
        }
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        try {
            if (selectedUser) {
                await usersAPI.update(selectedUser.id, {
                    name: formData.name,
                    email: formData.email,
                    parent_id: formData.parent_id === '' ? null : parseInt(formData.parent_id),
                });
                await usersAPI.updateRoles(selectedUser.id, formData.roles);
            } else {
                const payload = {
                    ...formData,
                    parent_id: formData.parent_id === '' ? null : parseInt(formData.parent_id)
                };
                await usersAPI.create(payload);
            }
            setShowModal(false);
            setSelectedUser(null);
            setFormData({ name: '', email: '', password: '', parent_id: '', roles: ['Member'] });
            fetchUsers();
        } catch (error) {
            console.error('Error saving user:', error);
            alert('Failed to save user. Email may already be registered.');
        }
    };

    const handleEdit = (user) => {
        setSelectedUser(user);
        setFormData({
            name: user.name,
            email: user.email,
            password: '',
            parent_id: user.parent_id || '',
            roles: user.roles.map(r => r.value),
        });
        setShowModal(true);
    };

    const handleDelete = async (userId) => {
        if (window.confirm('Are you sure you want to deactivate this user?')) {
            try {
                await usersAPI.delete(userId);
                fetchUsers();
            } catch (error) {
                console.error('Error deactivating user:', error);
            }
        }
    };

    const handleFileChange = async (e) => {
        const file = e.target.files[0];
        e.target.value = ''; 
        if (!file) return;

        // Size limit: 2MB
        if (file.size > 2 * 1024 * 1024) {
            alert("File size exceeds 2MB limit. Please upload a smaller CSV.");
            return;
        }
        
        setLoading(true);
        setShowBulkModal(false);
        
        import('papaparse').then((Papa) => {
            Papa.parse(file, {
                header: true,
                skipEmptyLines: true,
                complete: async function(results) {
                    const data = results.data;
                    let successCount = 0;
                    let errorCount = 0;

                    if (!data || data.length === 0) {
                        alert("CSV is empty or invalid format.");
                        setLoading(false);
                        return;
                    }

                    // Validate headers
                    const headers = Object.keys(data[0]).map(k => k.trim().toLowerCase());
                    if (!headers.includes('name') || !headers.includes('email')) {
                        alert("CSV must contain columns: name, email, parent_id, roles");
                        setLoading(false);
                        return;
                    }

                    for (const row of data) {
                        try {
                            const payload = {
                                name: (row.name || row.Name || "").trim(),
                                email: (row.email || row.Email || "").trim(),
                                password: "", // Force default Tickmarks@123 in backend
                                parent_id: row.parent_id || row.ManagerID ? parseInt(row.parent_id || row.ManagerID) : null,
                                roles: row.roles ? row.roles.split(',').map(r => r.trim()) : ['Member']
                            };
                            if (!payload.name || !payload.email) continue;
                            await usersAPI.create(payload);
                            successCount++;
                        } catch (err) {
                            console.error('Failed to create user:', row.email, err);
                            errorCount++;
                        }
                    }

                    alert(`Bulk Import Complete!\nSuccessfully created: ${successCount}\nFailed: ${errorCount}`);
                    setLoading(false);
                    fetchUsers();
                },
                error: function(err) {
                    alert("Error parsing CSV: " + err.message);
                    setLoading(false);
                }
            });
        });
    };

    const handleRoleChange = (role) => {
        const currentRoles = [...formData.roles];
        const index = currentRoles.indexOf(role);
        if (index > -1) {
            currentRoles.splice(index, 1);
        } else {
            currentRoles.push(role);
        }
        setFormData({ ...formData, roles: currentRoles });
    };

    const filteredUsers = users.filter(user =>
        user.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
        user.email.toLowerCase().includes(searchTerm.toLowerCase())
    );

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

    if (loading) {
        return (
            <div className="loading-container">
                <div className="spinner"></div>
            </div>
        );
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
                    <button
                        className="btn btn-secondary"
                        onClick={() => setShowBulkModal(true)}
                    >
                        <Plus size={18} />
                        Bulk Import (CSV)
                    </button>
                    <button
                        className="btn btn-primary"
                        onClick={() => {
                            setSelectedUser(null);
                            setFormData({ name: '', email: '', password: '', parent_id: '', roles: ['Member'] });
                            setShowModal(true);
                        }}
                    >
                        <UserPlus size={18} />
                        Add User
                    </button>
                </div>
            </header>


      <div className="page-content">
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">All Users ({filteredUsers.length})</h3>
          </div>
          <div className="table-container">
            <table className="table">
              <thead>
                <tr>
                  <th>User</th>
                  <th>Email</th>
                  <th>Roles</th>
                  <th>Manager</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredUsers.map((user) => (
                  <tr key={user.id}>
                    <td>
                      <div className="flex items-center gap-3">
                        <div className="avatar">
                          {user.name.split(' ').map(n => n[0]).join('').slice(0, 2)}
                        </div>
                        <div>
                          <div className="font-medium">{user.name}</div>
                          <div className="text-xs text-muted">ID: {user.id}</div>
                        </div>
                      </div>
                    </td>
                    <td>{user.email}</td>
                    <td>
                      <div className="flex gap-1 flex-wrap">
                        {user.roles.map((role) => (
                          <span key={role.id} className={getRoleBadgeClass(role.value)}>
                            {role.value}
                          </span>
                        ))}
                      </div>
                    </td>
                    <td>{user.manager_name || '-'}</td>
                    <td>
                      <span className={`badge badge-${user.status ? 'active' : 'inactive'}`}>
                        {user.status ? 'Active' : 'Inactive'}
                      </span>
                    </td>
                    <td>
                      <div className="flex gap-2">
                        <button
                          className="btn btn-icon"
                          onClick={() => handleEdit(user)}
                          title="Edit"
                        >
                          <Edit2 size={16} />
                        </button>
                        <button
                          className="btn btn-icon"
                          onClick={() => handleDelete(user.id)}
                          title="Deactivate"
                        >
                          <Trash2 size={16} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Stats */}
        <div className="stats-grid" style={{ marginTop: '24px' }}>
          <div className="stat-card">
            <div className="stat-card-header">
              <div className="stat-icon teal">
                <Shield size={24} />
              </div>
            </div>
            <div className="stat-value">{users.filter(u => u.roles.some(r => r.value === 'Admin')).length}</div>
            <div className="stat-label">Admins</div>
          </div>
          <div className="stat-card">
            <div className="stat-card-header">
              <div className="stat-icon blue">
                <UserPlus size={24} />
              </div>
            </div>
            <div className="stat-value">{users.filter(u => u.roles.some(r => r.value === 'Manager')).length}</div>
            <div className="stat-label">Managers</div>
          </div>
          <div className="stat-card">
            <div className="stat-card-header">
              <div className="stat-icon green">
                <Shield size={24} />
              </div>
            </div>
            <div className="stat-value">{users.filter(u => u.roles.some(r => r.value === 'Member')).length}</div>
            <div className="stat-label">Members</div>
          </div>
        </div>
      </div>

      {/* Add/Edit User Drawer */}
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
                  <input
                    type="text"
                    className="form-input"
                    placeholder="e.g. John Doe"
                    value={formData.name}
                    onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                    required
                  />
                </div>

                <div className="form-group">
                  <label className="form-label">Email Address</label>
                  <input
                    type="email"
                    className="form-input"
                    placeholder="john@example.com"
                    value={formData.email}
                    onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                    required
                  />
                </div>

                <div className="form-group">
                  <label className="form-label">Username <span style={{ color: 'var(--text-secondary)', fontWeight: 400, fontSize: '12px' }}>(auto-generated if blank)</span></label>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="e.g. GTH-001 or john.doe"
                    value={formData.username || ''}
                    onChange={(e) => setFormData({ ...formData, username: e.target.value })}
                  />
                </div>

                {!selectedUser && (
                  <div className="form-group">
                    <label className="form-label">Initial Password</label>
                    <input
                      type="password"
                      className="form-input"
                      placeholder="Min. 8 characters"
                      value={formData.password}
                      onChange={(e) => setFormData({ ...formData, password: e.target.value })}
                      required={!selectedUser}
                    />
                  </div>
                )}

                <div className="form-group">
                  <label className="form-label">Reporting Manager</label>
                  <select
                    className="form-select"
                    value={formData.parent_id}
                    onChange={(e) => setFormData({ ...formData, parent_id: e.target.value })}
                  >
                    <option value="">Direct Report (No Manager)</option>
                    {managers.map((manager) => (
                      <option key={manager.id} value={manager.id}>
                        {manager.name} ({manager.email})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="form-group">
                  <label className="form-label" style={{ marginBottom: '16px' }}>Access Roles</label>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                    {['Admin', 'Manager', 'Member'].map((role) => (
                      <label key={role} className="checkbox-container" style={{ display: 'flex', alignItems: 'center', gap: '12px', cursor: 'pointer', padding: '12px', background: '#f8fafc', borderRadius: '10px', border: '1px solid var(--border)' }}>
                        <div
                          className={`checkbox ${formData.roles.includes(role) ? 'checked' : ''}`}
                          onClick={() => handleRoleChange(role)}
                          style={{ width: '20px', height: '20px', borderRadius: '6px', border: '2px solid var(--border)', display: 'flex', alignItems: 'center', justifyContent: 'center', transition: 'all 0.2s', background: formData.roles.includes(role) ? 'var(--primary)' : 'white' }}
                        >
                          {formData.roles.includes(role) && (
                            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="4">
                              <polyline points="20 6 9 17 4 12" />
                            </svg>
                          )}
                        </div>
                        <span style={{ fontWeight: 500, color: 'var(--text-primary)' }}>{role}</span>
                      </label>
                    ))}
                  </div>
                </div>
              </div>
              
              <div className="drawer-footer">
                <button type="button" className="btn btn-secondary" onClick={() => setShowModal(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  {selectedUser ? 'Save Changes' : 'Create Account'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Bulk Import Drawer */}
      {showBulkModal && (
        <div className="premium-drawer-overlay" onClick={() => setShowBulkModal(false)}>
          <div className="premium-drawer" onClick={(e) => e.stopPropagation()}>
            <div className="drawer-header">
              <h3>Bulk Import Users</h3>
              <button className="btn btn-icon" onClick={() => setShowBulkModal(false)}>
                <X size={24} />
              </button>
            </div>
            
            <div className="drawer-body">
              <div style={{ marginBottom: '24px', padding: '20px', backgroundColor: 'rgba(13, 148, 136, 0.05)', borderRadius: '12px', border: '1px solid rgba(13, 148, 136, 0.1)' }}>
                <p style={{ fontWeight: 700, marginBottom: '12px', color: 'var(--primary)', fontSize: '15px' }}>CSV Requirements</p>
                <ul style={{ fontSize: '13px', color: 'var(--text-secondary)', paddingLeft: '20px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
                  <li><b>name, email</b> columns are <b>mandatory</b></li>
                  <li>Use <b>parent_id</b> for reporting hierarchy (Optional)</li>
                  <li>Comma-separated <b>roles</b> (e.g., "Manager, Member")</li>
                  <li>Default password: <code>Tickmarks@123</code></li>
                </ul>
              </div>
              
              <div 
                style={{ 
                  display: 'flex', 
                  flexDirection: 'column', 
                  alignItems: 'center', 
                  padding: '40px 20px', 
                  border: '2px dashed var(--border)', 
                  borderRadius: '16px', 
                  textAlign: 'center',
                  background: '#f8fafc',
                  cursor: 'pointer',
                  transition: 'all 0.2s'
                }}
                onClick={() => document.getElementById('user-csv-import-hidden').click()}
                onMouseEnter={(e) => e.currentTarget.style.borderColor = 'var(--primary)'}
                onMouseLeave={(e) => e.currentTarget.style.borderColor = 'var(--border)'}
              >
                <div style={{ width: '64px', height: '64px', borderRadius: '50%', background: 'white', display: 'flex', alignItems: 'center', justifyContent: 'center', boxShadow: '0 4px 12px rgba(0,0,0,0.05)', marginBottom: '20px' }}>
                   <UserPlus size={32} style={{ color: 'var(--primary)' }} />
                </div>
                <h4 style={{ fontWeight: 700, marginBottom: '8px' }}>Upload CSV File</h4>
                <p style={{ fontSize: '13px', color: 'var(--text-secondary)', maxWidth: '240px' }}>
                  Click here or drag and drop your spreadsheet to onboard your team.
                </p>
                <input 
                  type="file" 
                  id="user-csv-import-hidden" 
                  hidden 
                  accept=".csv" 
                  onChange={handleFileChange} 
                />
              </div>
            </div>
            
            <div className="drawer-footer">
              <button className="btn btn-secondary" style={{ width: '100%' }} onClick={() => setShowBulkModal(false)}>
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default UserProvisioning;



