import React, { useState, useEffect } from 'react';
import { projectsAPI, usersAPI, importAPI } from '../services/api';
import useAuthStore from '../stores/authStore';
import { Plus, Edit2, Trash2, X, Search, FolderPlus } from 'lucide-react';

const Projects = () => {
  const { user, isAdmin, isManager } = useAuthStore();
  const [projects, setProjects] = useState([]);
  const [managers, setManagers] = useState([]);
  const [allUsers, setAllUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(true);
  const [sortBy, setSortBy] = useState('name');
  const [sortDir, setSortDir] = useState('asc');
  const [showBulkModal, setShowBulkModal] = useState(false);
  const [formData, setFormData] = useState({ name: '', client: '', client_id: '', manager_ids: [], reporting_area: '' });
  const [selectedProject, setSelectedProject] = useState(null);
  const [modalMembers, setModalMembers] = useState([]);
  const [error, setError] = useState(null);
  const [isSaving, setIsSaving] = useState(false);
  const [hoveredProject, setHoveredProject] = useState(null);
  const [blurbPos, setBlurbPos] = useState({ x: 0, y: 0 });

  useEffect(() => {
    fetchInitialData();
  }, []);

  // Debounce search term
  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(searchTerm), 500);
    return () => clearTimeout(timer);
  }, [searchTerm]);

  // Fetch when dependencies change
  useEffect(() => {
    setPage(1);
    setProjects([]);
    fetchProjects(1, debouncedSearch, sortBy, sortDir, true);
  }, [debouncedSearch, sortBy, sortDir]);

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
      const response = await importAPI.projects(file);
      const payload = response?.data?.data || {};
      const successCount = payload.success_count || 0;
      const failureCount = payload.failure_count || 0;
      const importErrors = response?.data?.errors || [];

      let message = `Bulk Import Complete!\nSuccessfully created: ${successCount}\nFailed: ${failureCount}`;
      if (importErrors.length > 0) {
        message += `\n\nSample errors:\n${importErrors.slice(0, 5).join('\n')}`;
      }

      alert(message);
      fetchProjects();
    } catch (error) {
      const errorMessage = error.response?.data?.message || error.message || 'Project import failed';
      alert(errorMessage);
    } finally {
      setLoading(false);
    }
  };

  const fetchProjects = async (pageNum = page, search = debouncedSearch, sort = sortBy, dir = sortDir, reset = false) => {
    if (pageNum === 1) setLoading(true);
    setError(null);
    try {
      const response = await projectsAPI.list({
          page: pageNum,
          size: 50,
          search: search || undefined,
          sort_by: sort,
          sort_dir: dir
      });
      const projectsList = response?.data?.data?.projects || response?.data?.data || response?.data || [];
      const projectsArray = Array.isArray(projectsList) ? projectsList : [];
      
      if (reset) {
          setProjects(projectsArray);
      } else {
          setProjects(prev => {
              const existingIds = new Set(prev.map(p => p.id));
              return [...prev, ...projectsArray.filter(p => !existingIds.has(p.id))];
          });
      }
      
      setHasMore(projectsArray.length === 50);
    } catch (error) {
      console.error('Error fetching projects:', error.message, error.response?.data);
      setError(`Failed to load projects: ${error.response?.data?.message || error.message}`);
    } finally {
      setLoading(false);
    }
  };

  const loadMore = () => {
    if (!loading && hasMore) {
        const nextPage = page + 1;
        setPage(nextPage);
        fetchProjects(nextPage, debouncedSearch, sortBy, sortDir, false);
    }
  };

  // Backend handles filtering and sorting
  const filteredProjects = projects;

  const fetchInitialData = async () => {
    try {
      const [mgrRes, userRes] = await Promise.all([usersAPI.getManagers(), usersAPI.list()]);
      
      let managersList = mgrRes?.data?.data || [];
      let usersList = userRes?.data?.data || [];
      
      // Handle nested response structure from backend
      if (usersList && typeof usersList === 'object' && !Array.isArray(usersList)) {
        // If data has "users" property, extract it
        if (usersList.users) {
          usersList = usersList.users;
        } else {
          // Otherwise try to find array in object values
          const values = Object.values(usersList);
          if (Array.isArray(values[0]) && values[0].length > 0 && values[0][0]?.id) {
            usersList = values[0];
          } else {
            usersList = values.filter(v => Array.isArray(v) && v[0]?.id);
            if (usersList.length > 0) {
              usersList = usersList[0];
            }
          }
        }
      }
      
      console.log('Processed managers:', managersList);
      console.log('Processed users:', usersList);
      
      setManagers(Array.isArray(managersList) ? managersList : []);
      setAllUsers(Array.isArray(usersList) ? usersList : []);
    } catch (error) {
      console.error('Error fetching data:', error.message, error.response?.data);
      setManagers([]);
      setAllUsers([]);
    }
  };

  const handleAddMember = async (projectId, userId) => {
    if (!userId) return;
    try {
      await projectsAPI.addMember(projectId, { user_id: parseInt(userId), bill_rate: 0 });
      await fetchProjects();
      // Reset the select by triggering a re-render
    } catch (error) {
      console.error('Error assigning member:', error);
      alert('Failed to assign member');
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (isSaving) return;
    
    setIsSaving(true);
    const finalData = { 
      ...formData, 
      manager_ids: isAdmin() ? (formData.manager_ids || []) : [user?.id] 
    };
    try {
      if (selectedProject) { await projectsAPI.update(selectedProject.id, finalData); }
      else { await projectsAPI.create(finalData); }
      
      if (selectedProject) {
        await handleSaveProjectMembers();
      }
      
      setShowModal(false);
      setModalMembers([]);
      fetchProjects();
    } catch (error) {
      console.error('Error saving project:', error);
      const isTimeout = error.code === 'ECONNABORTED' || error.message.includes('timeout');
      if (isTimeout) {
          alert('Request timed out, but the project might still be created. Please refresh the list in a moment.');
          setShowModal(false);
          fetchProjects();
      } else {
          alert('Failed to save project');
      }
    } finally {
      setIsSaving(false);
    }
  };

  const handleDeleteProject = async (projectId) => {
    if (window.confirm('Are you sure you want to delete this project?')) {
      if (isSaving) return;
      setIsSaving(true);
      try {
        await projectsAPI.delete(projectId);
        fetchProjects();
      } catch (error) {
        console.error('Error deleting project:', error);
        const isTimeout = error.code === 'ECONNABORTED' || error.message.includes('timeout');
        if (isTimeout) {
            // If it timed out, it might still have succeeded in the backend
            alert('Request timed out. Refreshing list to check status...');
            fetchProjects();
        } else {
            alert('Failed to delete project');
        }
      } finally {
        setIsSaving(false);
      }
    }
  };

  const handleAddMemberToModal = (userId) => {
    const user = allUsers.find(u => u.id === parseInt(userId));
    if (user && !modalMembers.some(m => m.user_id === user.id)) {
      console.log('Adding member:', user);
      setModalMembers([...modalMembers, { user_id: user.id, user_name: user.name }]);
    }
  };

  const handleRemoveMemberFromModal = (userId) => {
    setModalMembers(modalMembers.filter(m => m.user_id !== userId));
  };

  const handleSaveProjectMembers = async () => {
    try {
      // Get current members from the project
      const currentMembers = selectedProject?.members || [];
      const currentMemberIds = new Set(currentMembers.map(m => m.user_id));
      const newMemberIds = new Set(modalMembers.map(m => m.user_id));
      
      if (!selectedProject?.id) {
        console.error('Cannot save members: No project selected or project has no ID');
        return;
      }

      // Add new members
      for (const memberId of newMemberIds) {
        if (memberId && !currentMemberIds.has(memberId)) {
          await projectsAPI.addMember(selectedProject.id, { user_id: memberId, bill_rate: 0 });
        }
      }
      
      // Remove members not in the list
      for (const memberId of currentMemberIds) {
        if (memberId && !newMemberIds.has(memberId)) {
          await projectsAPI.removeMember(selectedProject.id, memberId);
        }
      }
      
      await fetchProjects();
    } catch (error) {
      console.error('Error saving members:', error);
      alert('Failed to save project members');
    }
  };

  return (
    <div className="page-wrapper">
      <header className="header">
        <div className="header-title">
          <h2>Projects</h2>
          <p>Manage project assignments and client reporting</p>
        </div>
        <div className="header-actions">
          <div className="search-container">
            <Search className="search-icon" size={18} />
            <input
              type="text"
              className="form-input search-input"
              placeholder="Search projects..."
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
          {(isAdmin() || isManager()) && (
            <>
              <button
                className="btn btn-secondary"
                onClick={() => setShowBulkModal(true)}
              >
                <Plus size={18} /> Bulk Import (CSV)
              </button>
              <button 
                className="btn btn-primary" 
                onClick={() => { 
                  setSelectedProject(null); 
                  setFormData({ name: '', client: '', manager_id: isAdmin() ? '' : user?.id, reporting_area: '' }); 
                  setModalMembers([]);
                  setShowModal(true); 
                }}
              >
                <Plus size={18} /> Add Project
              </button>
            </>
          )}
        </div>
      </header>

      <div className="page-content">
        {error && (
          <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded mb-4">
            {error}
          </div>
        )}
        {loading ? (
          <div className="text-center py-8">Loading projects...</div>
        ) : filteredProjects.length === 0 ? (
          <div className="text-center py-8 text-secondary">No projects found</div>
        ) : (
          <div className="table-container">
            <table className="table">
              <thead>
                <tr>
                  <th>Project / Client</th>
                  <th>Manager</th>
                  <th>Team Allocation</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredProjects.map(p => {
                  const canManage = isAdmin() || p.is_managed_by_me;
                  const projectMembers = Array.isArray(p?.members) ? p.members : [];
                  const availableUsers = (Array.isArray(allUsers) ? allUsers : []).filter(u => !projectMembers.some(m => m.user_id === u.id));
                  return (
                    <tr key={p.id}>
                      <td><div className="font-bold">{p.name}</div><div className="text-xs text-secondary">{p.client}</div></td>
                      <td>{(p.managers || []).map(m => m.name).join(', ')}</td>
                      <td 
                        onMouseEnter={(e) => {
                          if (projectMembers.length > 0) {
                            setHoveredProject(p.id);
                            setBlurbPos({ x: e.clientX, y: e.clientY });
                          }
                        }}
                        onMouseLeave={() => setHoveredProject(null)}
                        style={{ position: 'relative' }}
                      >
                        <div className="flex flex-wrap gap-2 items-center">
                          {/* Show member names if: admin, manager, or employee assigned to this project */}
                          {(() => {
                            const isEmployeeOnProject = projectMembers.some(m => m.user_id === user?.id);
                            const canViewMembers = isAdmin() || isManager() || isEmployeeOnProject;
                            
                            if (canViewMembers) {
                              return (
                                <>
                                  {projectMembers.slice(0, 2).map(m => (
                                    <span key={m.user_id} className="px-2 py-1 bg-slate-100 rounded text-xs border border-slate-200">{m.user_name}</span>
                                  ))}
                                  {projectMembers.length > 2 && (
                                    <span className="px-2 py-1 bg-slate-200 rounded text-xs border border-slate-300 font-semibold">+{projectMembers.length - 2}</span>
                                  )}
                                </>
                              );
                            } else {
                              // Employee not on this project - show count only
                              return (
                                <span className="text-sm text-muted">
                                  {projectMembers.length} member{projectMembers.length !== 1 ? 's' : ''}
                                </span>
                              );
                            }
                          })()}
                          {canManage && availableUsers.length > 0 && (
                            <select 
                              className="form-select text-xs py-1 px-2" 
                              onChange={(e) => {
                                if (e.target.value) {
                                  handleAddMember(p.id, e.target.value);
                                  e.target.value = '';
                                }
                              }} 
                              value=""
                              defaultValue=""
                            >
                              <option value="" disabled>+ Assign</option>
                              {availableUsers.map(u => <option key={u.id} value={u.id}>{u.name}</option>)}
                            </select>
                          )}
                        </div>
                        {hoveredProject === p.id && projectMembers.length > 0 && (
                          <div 
                            style={{ 
                              position: 'fixed', 
                              left: blurbPos.x + 10, 
                              top: blurbPos.y + 10, 
                              background: 'white', 
                              border: '1px solid var(--border)', 
                              borderRadius: '8px', 
                              boxShadow: 'var(--shadow-lg)', 
                              padding: '12px', 
                              zIndex: 9999, 
                              minWidth: '200px',
                              pointerEvents: 'none'
                            }}
                          >
                            <div style={{ fontSize: '11px', fontWeight: 700, color: 'var(--text-secondary)', marginBottom: '8px', textTransform: 'uppercase' }}>Full Team List</div>
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                              {projectMembers.map(m => (
                                <div key={m.user_id} style={{ fontSize: '13px', display: 'flex', alignItems: 'center', gap: '8px' }}>
                                  <div style={{ width: '6px', height: '6px', borderRadius: '50%', background: 'var(--primary)' }}></div>
                                  {m.user_name}
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                      </td>
                      <td>
                        <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
                          {canManage && (
                            <button className="btn-icon" onClick={() => { 
                              console.log('Opening edit modal. allUsers:', allUsers);
                              setSelectedProject(p); 
                              setFormData({ ...p, manager_ids: p.manager_ids || [] }); 
                              setModalMembers(Array.isArray(p.members) ? p.members : []); 
                              setShowModal(true); 
                            }} title="Edit"><Edit2 size={16} /></button>
                          )}
                          {isAdmin() && (
                            <button className="btn-icon btn-danger" onClick={() => handleDeleteProject(p.id)} title="Delete"><Trash2 size={16} /></button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            {hasMore && (
                <div className="flex justify-center p-4">
                    <button 
                        className="btn btn-secondary" 
                        onClick={loadMore}
                        disabled={loading}
                    >
                        {loading ? 'Loading...' : 'Load More Projects'}
                    </button>
                </div>
            )}
          </div>
        )}
      </div>

      {/* Add/Edit Project Drawer */}
      {showModal && (
        <div className="premium-drawer-overlay" onClick={() => { setShowModal(false); setModalMembers([]); }}>
          <div className="premium-drawer" onClick={e => e.stopPropagation()}>
            <div className="drawer-header">
              <h3>{selectedProject ? 'Edit' : 'Create'} Project</h3>
              <button className="btn btn-icon" onClick={() => { setShowModal(false); setModalMembers([]); }}>
                <X size={24} />
              </button>
            </div>
            
            <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', height: '100%', overflow: 'hidden' }}>
              <div className="drawer-body" style={{ flex: 1, overflowY: 'auto', padding: '24px' }}>
                <div className="form-group">
                  <label className="form-label">Project Name</label>
                  <input 
                    className="form-input" 
                    placeholder="e.g. Q4 Audit" 
                    value={formData.name} 
                    onChange={e => setFormData({ ...formData, name: e.target.value })} 
                    required 
                  />
                </div>

                <div className="form-group">
                  <label className="form-label">Client / Department</label>
                  <input 
                    className="form-input" 
                    placeholder="e.g. Internal" 
                    value={formData.client} 
                    onChange={e => setFormData({ ...formData, client: e.target.value })} 
                    required 
                  />
                </div>

                <div className="form-group">
                  <label className="form-label">Project Managers</label>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', maxHeight: '180px', overflowY: 'auto', padding: '10px', border: '1px solid var(--border)', borderRadius: '8px' }}>
                    {(Array.isArray(managers) ? managers : []).map(m => (
                      <label key={m.id} style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
                        <input
                          type="checkbox"
                          checked={(formData.manager_ids || []).includes(m.id)}
                          onChange={(e) => {
                            if (e.target.checked) {
                              setFormData({ ...formData, manager_ids: [...(formData.manager_ids || []), m.id] });
                            } else {
                              setFormData({ ...formData, manager_ids: (formData.manager_ids || []).filter(id => id !== m.id) });
                            }
                          }}
                          disabled={!isAdmin()}
                          style={{ width: '16px', height: '16px', margin: 0, cursor: 'pointer' }}
                        />
                        <span style={{ fontSize: '14px', color: 'var(--text-primary)' }}>{m.name}</span>
                      </label>
                    ))}
                  </div>
                </div>
                
                {selectedProject && (
                  <div style={{ marginTop: '32px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '16px' }}>
                      <label style={{ fontWeight: 700, fontSize: '15px', color: 'var(--text-primary)' }}>Team Members</label>
                      <span style={{ fontSize: '12px', background: 'rgba(13, 148, 136, 0.1)', color: 'var(--primary)', padding: '2px 8px', borderRadius: '12px', fontWeight: 600 }}>
                        {modalMembers.length} Assigned
                      </span>
                    </div>
                    
                    {/* Current Members */}
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', marginBottom: '20px' }}>
                      {modalMembers.map(m => (
                        <div key={m.user_id} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '10px 14px', background: '#f8fafc', borderRadius: '10px', border: '1px solid var(--border)' }}>
                          <span style={{ fontSize: '14px', fontWeight: 500 }}>{m.user_name}</span>
                          <button
                            type="button"
                            style={{ background: 'none', border: 'none', color: '#ef4444', cursor: 'pointer', padding: '4px' }}
                            onClick={() => handleRemoveMemberFromModal(m.user_id)}
                            title="Remove member"
                          >
                            <X size={16} />
                          </button>
                        </div>
                      ))}
                      {modalMembers.length === 0 && (
                        <div style={{ textAlign: 'center', padding: '20px', background: '#f8fafc', borderRadius: '10px', border: '1px dashed var(--border)', color: 'var(--text-secondary)', fontSize: '13px' }}>
                          No members assigned yet
                        </div>
                      )}
                    </div>
                    
                    {/* Add Members */}
                    <div className="form-group">
                      <select 
                        className="form-select" 
                        onChange={(e) => {
                          if (e.target.value) {
                            handleAddMemberToModal(e.target.value);
                            e.target.value = '';
                          }
                        }}
                        value=""
                        defaultValue=""
                      >
                        <option value="" disabled>+ Add Team Member</option>
                        {(allUsers || []).map(u => {
                          const isAssigned = modalMembers.some(m => m.user_id === u.id);
                          return (
                            <option key={u.id} value={u.id} disabled={isAssigned}>
                              {u.name} {isAssigned ? '(assigned)' : ''}
                            </option>
                          );
                        })}
                      </select>
                    </div>
                  </div>
                )}
              </div>
              
              <div className="drawer-footer">
                <button type="button" className="btn btn-secondary" onClick={() => { setShowModal(false); setModalMembers([]); }}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary" disabled={isSaving}>
                  {isSaving ? 'Saving...' : (selectedProject ? 'Save Changes' : 'Create Project')}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Bulk Import Project Drawer */}
      {showBulkModal && (
        <div className="premium-drawer-overlay" onClick={() => setShowBulkModal(false)}>
          <div className="premium-drawer" onClick={(e) => e.stopPropagation()}>
            <div className="drawer-header">
              <h3>Bulk Import Projects</h3>
              <button className="btn btn-icon" onClick={() => setShowBulkModal(false)}>
                <X size={24} />
              </button>
            </div>
            
            <div className="drawer-body">
              <div style={{ marginBottom: '24px', padding: '20px', backgroundColor: 'rgba(8, 145, 178, 0.05)', borderRadius: '12px', border: '1px solid rgba(8, 145, 178, 0.1)' }}>
                <p style={{ fontWeight: 700, marginBottom: '12px', color: 'var(--secondary)', fontSize: '15px' }}>CSV Requirements</p>
                <ul style={{ fontSize: '13px', color: 'var(--text-secondary)', paddingLeft: '20px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
                  <li><b>name</b> column is <b>mandatory</b></li>
                  <li>Optional: <b>client, reporting_area, manager_id, manager_email, manager_username, manager_name, status</b></li>
                  <li>Default values: <b>client = Internal</b>, <b>manager = Current User</b></li>
                  <li>File size limit: <b>2MB</b></li>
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
                onClick={() => document.getElementById('project-csv-import-hidden').click()}
                onMouseEnter={(e) => e.currentTarget.style.borderColor = 'var(--secondary)'}
                onMouseLeave={(e) => e.currentTarget.style.borderColor = 'var(--border)'}
              >
                <div style={{ width: '64px', height: '64px', borderRadius: '50%', background: 'white', display: 'flex', alignItems: 'center', justifyContent: 'center', boxShadow: '0 4px 12px rgba(0,0,0,0.05)', marginBottom: '20px' }}>
                   <FolderPlus size={32} style={{ color: 'var(--secondary)' }} />
                </div>
                <h4 style={{ fontWeight: 700, marginBottom: '8px' }}>Upload Project List</h4>
                <p style={{ fontSize: '13px', color: 'var(--text-secondary)', maxWidth: '240px' }}>
                  Choose a CSV file to create multiple projects at once.
                </p>
                <input 
                  type="file" 
                  id="project-csv-import-hidden" 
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

export default Projects;




