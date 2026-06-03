import React, { useState, useEffect, useRef, useCallback } from 'react';
import { usersAPI, importAPI, projectsAPI } from '../services/api';
import useAuthStore from '../stores/authStore';
import {
  Plus,
  X,
  Edit2,
  Trash2,
  Shield,
  UserPlus,
  Search,
  ChevronDown,
  Filter,
  Briefcase,
  FolderPlus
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
    const [hasMore, setHasMore] = useState(true);
    const [sortBy, setSortBy] = useState('name');
    const [sortDir, setSortDir] = useState('asc');
    const [showBulkModal, setShowBulkModal] = useState(false);
    const [hoveredUserId, setHoveredUserId] = useState(null);
    const [tooltipPos, setTooltipPos] = useState({ x: 0, y: 0 });
    const [allProjects, setAllProjects] = useState([]);
    const [projectsLoading, setProjectsLoading] = useState(false);
    // Track which user's "add to project" dropdown is open
    const [addProjectOpenFor, setAddProjectOpenFor] = useState(null);
    
    // Observer for infinite scrolling
    const observer = useRef();
    const lastElementRef = useCallback(node => {
        if (loading) return;
        if (observer.current) observer.current.disconnect();
        observer.current = new IntersectionObserver(entries => {
            if (entries[0].isIntersecting && hasMore) {
                const nextPage = page + 1;
                setPage(nextPage);
                fetchUsers(nextPage, debouncedSearch, sortBy, sortDir, false);
            }
        }, { rootMargin: '100px' });
        if (node) observer.current.observe(node);
    }, [loading, hasMore, page, debouncedSearch, sortBy, sortDir]);
    const [formData, setFormData] = useState({
        name: '',
        email: '',
        username: '',
        password: '',
        parent_id: '',
        roles: ['Member'],
        status: true,
        timezone: 'Asia/Kolkata',
    });

    // Debounce search term
    useEffect(() => {
        const timer = setTimeout(() => setDebouncedSearch(searchTerm), 500);
        return () => clearTimeout(timer);
    }, [searchTerm]);

    // Fetch when dependencies change
    useEffect(() => {
        setPage(1);
        setUsers([]);
        fetchUsers(1, debouncedSearch, sortBy, sortDir, true);
    }, [debouncedSearch, sortBy, sortDir]);

    // Fetch projects once on mount
    useEffect(() => {
        fetchAllProjects();
    }, []);

    const fetchUsers = async (pageNum = page, search = debouncedSearch, sort = sortBy, dir = sortDir, reset = false) => {
        if (pageNum === 1) setLoading(true);
        try {
            const response = await usersAPI.list({
                page: pageNum,
                size: 50,
                search: search || undefined,
                sort_by: sort,
                sort_dir: dir
            });
            const newUsers = response.data.data.users || [];
            
            if (reset) {
                setUsers(newUsers);
            } else {
                setUsers(prev => {
                    // Prevent duplicates in case of race condition
                    const existingIds = new Set(prev.map(u => u.id));
                    return [...prev, ...newUsers.filter(u => !existingIds.has(u.id))];
                });
            }
            
            setHasMore(newUsers.length === 50);
        } catch (error) {
            console.error('Error fetching users:', error);
        } finally {
            setLoading(false);
        }
    };

    const loadMore = () => {
        if (!loading && hasMore) {
            const nextPage = page + 1;
            setPage(nextPage);
            fetchUsers(nextPage, debouncedSearch, sortBy, sortDir, false);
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

    // Fetch ALL projects (paginated) so we can show membership
    const fetchAllProjects = async () => {
        setProjectsLoading(true);
        let pg = 1;
        const pageSize = 200;
        let collected = [];
        while (true) {
            try {
                const res = await projectsAPI.list({ page: pg, size: pageSize, sort_by: 'name', sort_dir: 'asc' });
                const raw = res?.data?.data?.projects || res?.data?.data || res?.data || [];
                const batch = Array.isArray(raw) ? raw : [];
                collected = [...collected, ...batch];
                if (batch.length < pageSize) break;
                pg++;
            } catch (e) {
                break;
            }
        }
        setAllProjects(collected);
        setProjectsLoading(false);
    };

    // Get projects a given userId is a member of
    const getUserProjects = (userId) =>
        allProjects.filter(p =>
            Array.isArray(p.members) && p.members.some(m => m.user_id === userId)
        );

    // Get projects a user is NOT yet a member of
    const getAvailableProjects = (userId) =>
        allProjects.filter(p =>
            !Array.isArray(p.members) || !p.members.some(m => m.user_id === userId)
        );

    const handleAddToProject = async (projectId, userId) => {
        try {
            await projectsAPI.addMember(projectId, { user_id: userId, bill_rate: 0 });
            await fetchAllProjects();
        } catch (e) {
            alert(e?.response?.data?.message || 'Failed to add user to project');
        }
    };

    const handleRemoveFromProject = async (projectId, userId) => {
        try {
            await projectsAPI.removeMember(projectId, userId);
            await fetchAllProjects();
        } catch (e) {
            alert(e?.response?.data?.message || 'Failed to remove user from project');
        }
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
                    parent_id: formData.parent_id === '' ? null : parseInt(formData.parent_id),
                    timezone: formData.timezone,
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
            setFormData({ name: '', email: '', username: '', password: '', parent_id: '', roles: ['Member'], status: true, timezone: 'Asia/Kolkata' });
            fetchUsers();
        } catch (error) {
            console.error('Error saving user:', error);
            alert('Failed to save user. Check for duplicate email or username.');
        }
    };

    const handleEdit = (user) => {
        setSelectedUser(user);
        setFormData({
            name: user.name,
            email: user.email,
            username: user.username || '',
            password: '',
            parent_id: user.parent_id || '',
            roles: user.roles.map(r => r.value),
            status: user.status,
            timezone: user.timezone || 'Asia/Kolkata',
        });
        setShowModal(true);
    };

    const handleDelete = async (userId, hardDelete = false) => {
        const msg = hardDelete 
            ? 'Are you sure you want to mark this user for PERMANENT deletion? All data will be purged in 30 days.'
            : 'Are you sure you want to deactivate this user?';
            
        if (window.confirm(msg)) {
            try {
                await usersAPI.delete(userId, { params: { hard_delete: hardDelete } });
                fetchUsers();
            } catch (error) {
                console.error('Error deleting user:', error);
                alert(error.response?.data?.detail || 'Action failed');
            }
        }
    };

    const handleToggleStatus = async (user) => {
        try {
            await usersAPI.update(user.id, { status: !user.status });
            fetchUsers();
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
            alert("File size exceeds 2MB limit.");
            return;
        }
        
        setLoading(true);
        setShowBulkModal(false);
        try {
            const response = await importAPI.users(file);
            const payload = response?.data?.data || {};
            alert(`Bulk Import Complete!\nSuccessfully created: ${payload.success_count}\nFailed: ${payload.failure_count}`);
            fetchUsers();
        } catch (error) {
            alert(error.response?.data?.message || 'User import failed');
        } finally {
            setLoading(false);
        }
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

    // Users are already filtered and sorted by backend
    const filteredUsers = users;

    const getRoleBadgeClass = (role) => {
        switch (role) {
            case 'Admin': return 'role-badge admin';
            case 'Manager': return 'role-badge manager';
            default: return 'role-badge member';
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
                    <button className="btn btn-secondary" onClick={() => setShowBulkModal(true)}><Plus size={18} /> Bulk Import (CSV)</button>
                    <button className="btn btn-primary" onClick={() => {
                        setSelectedUser(null);
                        setFormData({ name: '', email: '', username: '', password: '', parent_id: '', roles: ['Member'], status: true, timezone: 'Asia/Kolkata' });
                        setShowModal(true);
                    }}><UserPlus size={18} /> Add User</button>
                </div>
            </header>

            <div className="page-content">
                <div className="card" style={{ maxWidth: '100%', overflow: 'hidden' }}>
                    <div className="card-header"><h3 className="card-title">All Users ({filteredUsers.length})</h3></div>
                    <div className="table-container" style={{ overflowX: 'auto', width: '100%' }}>
                        <table className="table" style={{ width: '100%', minWidth: '900px', tableLayout: 'auto' }}>
                            <thead>
                                <tr>
                                    <th style={{ width: '20%' }}>User</th>
                                    <th style={{ width: '20%' }}>Email</th>
                                    <th style={{ width: '10%' }}>Roles</th>
                                    <th style={{ width: '12%' }}>Manager</th>
                                    <th style={{ width: '25%' }}>
                                        <span style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
                                            <Briefcase size={13} /> Projects
                                            {projectsLoading && <span style={{ fontSize: '10px', color: 'var(--text-secondary)', fontWeight: 400 }}>loading...</span>}
                                        </span>
                                    </th>
                                    <th style={{ width: '7%' }}>Status</th>
                                    <th style={{ width: '6%' }}>Actions</th>
                                </tr>
                            </thead>
                            <tbody>
                                {filteredUsers.map((user, index) => {
                                    const isLast = index === filteredUsers.length - 1;
                                    return (
                                    <tr key={user.id} ref={isLast ? lastElementRef : null}>
                                        <td>
                                            <div className="flex items-center gap-3">
                                                <div className="avatar">{user.name.split(' ').map(n => n[0]).join('').slice(0, 2)}</div>
                                                <div style={{ minWidth: 0, position: 'relative' }}>
                                                    <div
                                                        className="font-medium"
                                                        style={{ whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', maxWidth: '150px', cursor: 'default' }}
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
                                            {/* Username tooltip */}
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
                                        <td style={{ wordBreak: 'break-all', minWidth: '140px', fontSize: '13px' }}>{user.email}</td>
                                        <td>
                                            <div className="flex gap-1 flex-wrap">
                                                {user.roles.map((role) => <span key={role.id} className={getRoleBadgeClass(role.value)} style={{ fontSize: '11px', padding: '2px 6px' }}>{role.value}</span>)}
                                            </div>
                                        </td>
                                        <td style={{ whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', maxWidth: '110px', fontSize: '13px' }}>{user.manager_name || '-'}</td>

                                        {/* ── Projects column ── */}
                                        <td style={{ minWidth: '180px' }}>
                                            {(() => {
                                                const userProjects = getUserProjects(user.id);
                                                const available   = getAvailableProjects(user.id);
                                                const isOpen      = addProjectOpenFor === user.id;
                                                return (
                                                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '4px', alignItems: 'center' }}>
                                                        {/* Project chips */}
                                                        {userProjects.map(p => (
                                                            <span
                                                                key={p.id}
                                                                title={p.name}
                                                                style={{
                                                                    display: 'inline-flex', alignItems: 'center', gap: '3px',
                                                                    background: 'rgba(13,148,136,0.08)', color: 'var(--primary)',
                                                                    border: '1px solid rgba(13,148,136,0.25)', borderRadius: '6px',
                                                                    padding: '2px 6px', fontSize: '11px', fontWeight: 500,
                                                                    maxWidth: '120px',
                                                                }}
                                                            >
                                                                <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', maxWidth: '90px' }}>{p.name}</span>
                                                                {isAdmin() && (
                                                                    <button
                                                                        type="button"
                                                                        title={`Remove from ${p.name}`}
                                                                        onClick={() => handleRemoveFromProject(p.id, user.id)}
                                                                        style={{ background: 'none', border: 'none', cursor: 'pointer', padding: '0', lineHeight: 1, color: 'var(--primary)', opacity: 0.7, flexShrink: 0 }}
                                                                    >
                                                                        <X size={10} />
                                                                    </button>
                                                                )}
                                                            </span>
                                                        ))}

                                                        {/* No projects label */}
                                                        {userProjects.length === 0 && (
                                                            <span style={{ fontSize: '11px', color: 'var(--text-secondary)', fontStyle: 'italic' }}>None</span>
                                                        )}

                                                        {/* Add to project toggle */}
                                                        {(isAdmin() || true) && available.length > 0 && (
                                                            <div style={{ position: 'relative' }}>
                                                                <button
                                                                    type="button"
                                                                    title="Add to project"
                                                                    onClick={() => setAddProjectOpenFor(isOpen ? null : user.id)}
                                                                    style={{
                                                                        background: isOpen ? 'var(--primary)' : 'transparent',
                                                                        color: isOpen ? 'white' : 'var(--primary)',
                                                                        border: '1px dashed var(--primary)',
                                                                        borderRadius: '6px', padding: '2px 6px',
                                                                        cursor: 'pointer', fontSize: '11px',
                                                                        display: 'flex', alignItems: 'center', gap: '3px',
                                                                        fontWeight: 600, lineHeight: 1.4,
                                                                        transition: 'all 0.15s',
                                                                    }}
                                                                >
                                                                    <FolderPlus size={11} /> Add
                                                                </button>

                                                                {isOpen && (
                                                                    <div
                                                                        style={{
                                                                            position: 'absolute', top: 'calc(100% + 4px)', left: 0,
                                                                            background: 'var(--bg-card, white)',
                                                                            border: '1px solid var(--border)', borderRadius: '10px',
                                                                            boxShadow: '0 8px 24px rgba(0,0,0,0.13)',
                                                                            zIndex: 200, minWidth: '200px', maxHeight: '220px',
                                                                            overflowY: 'auto',
                                                                        }}
                                                                    >
                                                                        {/* search inside dropdown */}
                                                                        <div style={{ padding: '8px 10px', borderBottom: '1px solid var(--border)', position: 'sticky', top: 0, background: 'var(--bg-card, white)', zIndex: 1 }}>
                                                                            <input
                                                                                autoFocus
                                                                                type="text"
                                                                                placeholder="Search projects…"
                                                                                className="form-input"
                                                                                style={{ padding: '4px 8px', fontSize: '12px', height: 'auto' }}
                                                                                onClick={e => e.stopPropagation()}
                                                                                onChange={e => {
                                                                                    // filter handled inline via state-less filter
                                                                                    e.currentTarget.dataset.filter = e.target.value.toLowerCase();
                                                                                    // force re-render via dummy state trick
                                                                                    e.currentTarget.closest('[data-projdrop]')
                                                                                        ?.querySelectorAll('[data-proj-row]')
                                                                                        .forEach(row => {
                                                                                            row.style.display = row.dataset.name.includes(e.currentTarget.dataset.filter) ? '' : 'none';
                                                                                        });
                                                                                }}
                                                                            />
                                                                        </div>
                                                                        <div data-projdrop>
                                                                            {available.map((p, pi) => (
                                                                                <div
                                                                                    key={p.id}
                                                                                    data-proj-row
                                                                                    data-name={p.name.toLowerCase()}
                                                                                    onClick={() => {
                                                                                        handleAddToProject(p.id, user.id);
                                                                                        setAddProjectOpenFor(null);
                                                                                    }}
                                                                                    style={{
                                                                                        padding: '9px 12px', cursor: 'pointer',
                                                                                        fontSize: '12px', fontWeight: 500,
                                                                                        borderBottom: pi < available.length - 1 ? '1px solid var(--border)' : 'none',
                                                                                        display: 'flex', alignItems: 'center', gap: '8px',
                                                                                        color: 'var(--text-primary)',
                                                                                        transition: 'background 0.1s',
                                                                                    }}
                                                                                    onMouseEnter={e => e.currentTarget.style.background = 'rgba(13,148,136,0.07)'}
                                                                                    onMouseLeave={e => e.currentTarget.style.background = 'transparent'}
                                                                                >
                                                                                    <Briefcase size={12} style={{ color: 'var(--primary)', flexShrink: 0 }} />
                                                                                    <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{p.name}</span>
                                                                                    {p.client && <span style={{ marginLeft: 'auto', fontSize: '10px', color: 'var(--text-secondary)', flexShrink: 0 }}>{p.client}</span>}
                                                                                </div>
                                                                            ))}
                                                                        </div>
                                                                    </div>
                                                                )}
                                                            </div>
                                                        )}
                                                    </div>
                                                );
                                            })()}
                                        </td>

                                        <td>
                                            <span className={`badge badge-${user.status ? 'active' : 'inactive'}`}>
                                                {user.status ? 'Active' : 'Inactive'}
                                            </span>
                                        </td>
                                        <td>
                                            <div className="flex gap-1">
                                                <button className="btn btn-icon" style={{ padding: '4px', color: user.status ? 'var(--warning)' : 'var(--success)' }} onClick={() => handleToggleStatus(user)} title={user.status ? 'Deactivate' : 'Activate'}><Shield size={16} /></button>
                                                <button className="btn btn-icon" style={{ padding: '4px' }} onClick={() => handleEdit(user)} title="Edit"><Edit2 size={16} /></button>
                                                <button className="btn btn-icon" style={{ padding: '4px', color: '#ef4444' }} onClick={() => handleDelete(user.id, true)} title="Permanent Delete (30 Day Queue)"><Trash2 size={16} /></button>
                                            </div>
                                        </td>
                                    </tr>
                                )})}
                            </tbody>
                        </table>
                        {hasMore && (
                            <div className="flex justify-center p-4">
                                <button 
                                    className="btn btn-secondary" 
                                    onClick={loadMore}
                                    disabled={loading}
                                >
                                    {loading ? 'Loading...' : 'Load More Users'}
                                </button>
                            </div>
                        )}
                    </div>
                </div>
            </div>

            {showModal && (
                <div className="premium-drawer-overlay" onClick={() => setShowModal(false)}>
                    <div className="premium-drawer" onClick={(e) => e.stopPropagation()}>
                        <div className="drawer-header">
                            <h3>{selectedUser ? 'Edit User' : 'Create New User'}</h3>
                            <button className="btn btn-icon" onClick={() => setShowModal(false)}><X size={24} /></button>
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
                                        {managers.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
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
                        <div className="drawer-header"><h3>Bulk Import</h3><button className="btn btn-icon" onClick={() => setShowBulkModal(false)}><X size={24} /></button></div>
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
