import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { projectsAPI, usersAPI } from '../services/api';
import useAuthStore from '../stores/authStore';
import { ArrowLeft, Edit2, Save, X, Trash2, Upload } from 'lucide-react';

const ProjectDetail = () => {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const { user, isAdmin, isManager } = useAuthStore();
  
  const [project, setProject] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [isEditing, setIsEditing] = useState(false);
  const [editData, setEditData] = useState({});
  const [managers, setManagers] = useState([]);
  const [projectMembers, setProjectMembers] = useState([]);
  const [allUsers, setAllUsers] = useState([]);
  const [showAddMember, setShowAddMember] = useState(false);
  const [selectedMemberToAdd, setSelectedMemberToAdd] = useState('');
  const [iconPreview, setIconPreview] = useState(null);

  useEffect(() => {
    fetchProjectData();
    fetchManagers();
    fetchAllUsers();
  }, [projectId]);

  const fetchProjectData = async () => {
    try {
      setLoading(true);
      const response = await projectsAPI.get(projectId);
      const projectData = response?.data?.data;
      setProject(projectData);
      setEditData(projectData);
      
      // Fetch project members
      const membersRes = await projectsAPI.getMembers(projectId);
      const membersList = Array.isArray(membersRes?.data?.data) ? membersRes.data.data : [];
      setProjectMembers(membersList);
    } catch (err) {
      console.error('Error fetching project:', err);
      setError('Failed to load project details');
    } finally {
      setLoading(false);
    }
  };

  const fetchManagers = async () => {
    try {
      const response = await usersAPI.getManagers();
      const managersList = Array.isArray(response?.data?.data) ? response.data.data : [];
      setManagers(managersList);
    } catch (err) {
      console.error('Error fetching managers:', err);
    }
  };

  const fetchAllUsers = async () => {
    try {
      const response = await usersAPI.list();
      let usersList = response?.data?.data?.users || response?.data?.data || [];
      
      if (usersList && typeof usersList === 'object' && !Array.isArray(usersList)) {
        if (usersList.users) {
          usersList = usersList.users;
        }
      }
      
      setAllUsers(Array.isArray(usersList) ? usersList : []);
    } catch (err) {
      console.error('Error fetching users:', err);
    }
  };

  const canEdit = isAdmin || (isManager && (project?.manager_ids || []).includes(user?.id));

  const handleSaveEdit = async () => {
    try {
      await projectsAPI.update(projectId, {
        name: editData.name,
        client: editData.client,
        manager_ids: Array.isArray(editData.manager_ids) ? editData.manager_ids : [],
        reporting_area: editData.reporting_area || '',
        description: editData.description || '',
        icon: editData.icon || null
      });
      await fetchProjectData();
      setIsEditing(false);
      setIconPreview(null);
      alert('Project updated successfully');
    } catch (err) {
      console.error('Error updating project:', err);
      alert('Failed to update project');
    }
  };

  const handleAddMember = async () => {
    if (!selectedMemberToAdd) return;
    
    try {
      await projectsAPI.addMember(projectId, { 
        user_id: parseInt(selectedMemberToAdd), 
        bill_rate: 0 
      });
      setSelectedMemberToAdd('');
      setShowAddMember(false);
      await fetchProjectData();
    } catch (err) {
      console.error('Error adding member:', err);
      alert('Failed to add member');
    }
  };

  const handleRemoveMember = async (userId) => {
    if (!window.confirm('Are you sure you want to remove this member from the project?')) return;
    
    try {
      await projectsAPI.removeMember(projectId, userId);
      await fetchProjectData();
    } catch (err) {
      console.error('Error removing member:', err);
      alert('Failed to remove member');
    }
  };

  const handleIconUpload = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    // Limit file size to 100KB
    if (file.size > 100 * 1024) {
      alert('File size must be less than 100KB');
      return;
    }

    const reader = new FileReader();
    reader.onload = (event) => {
      const base64 = event.target?.result;
      setEditData({ ...editData, icon: base64 });
      setIconPreview(base64);
    };
    reader.readAsDataURL(file);
  };

  const handleDeleteProject = async () => {
    if (!window.confirm('Are you sure you want to delete this project? This cannot be undone.')) return;
    
    try {
      await projectsAPI.delete(projectId);
      alert('Project deleted successfully');
      navigate('/projects');
    } catch (err) {
      console.error('Error deleting project:', err);
      alert('Failed to delete project');
    }
  };

  if (loading) {
    return (
      <div className="page-wrapper">
        <div className="loading-container">
          <div className="spinner"></div>
        </div>
      </div>
    );
  }

  if (error || !project) {
    return (
      <div className="page-wrapper">
        <header className="header">
          <button className="btn btn-icon" onClick={() => navigate('/projects')} title="Back">
            <ArrowLeft size={20} />
          </button>
        </header>
        <div className="page-content">
          <div className="card">
            <div style={{ textAlign: 'center', padding: '40px', color: '#ef4444' }}>
              {error || 'Project not found'}
            </div>
          </div>
        </div>
      </div>
    );
  }

  const availableMembers = allUsers.filter(u => !projectMembers.some(m => m.user_id === u.id));

  return (
    <div className="page-wrapper">
      <header className="header">
        <div className="header-title" style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
          <button className="btn btn-icon" onClick={() => navigate('/projects')} title="Back">
            <ArrowLeft size={20} />
          </button>
          {project.icon && (
            <img 
              src={project.icon} 
              alt="Project icon" 
              style={{ width: '40px', height: '40px', borderRadius: '8px', objectFit: 'cover' }}
            />
          )}
          <div>
            <h2>{project.name}</h2>
            <p style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>Client: {project.client}</p>
          </div>
        </div>
        <div className="header-actions">
          {canEdit && !isEditing && (
            <>
              <button className="btn btn-secondary" onClick={() => setIsEditing(true)}>
                <Edit2 size={18} /> Edit Project
              </button>
              {isAdmin && (
                <button className="btn btn-danger" onClick={handleDeleteProject}>
                  <Trash2 size={18} /> Delete
                </button>
              )}
            </>
          )}
          {isEditing && (
            <>
              <button className="btn btn-secondary" onClick={() => { setIsEditing(false); setEditData(project); }}>
                <X size={18} /> Cancel
              </button>
              <button className="btn btn-primary" onClick={handleSaveEdit}>
                <Save size={18} /> Save Changes
              </button>
            </>
          )}
        </div>
      </header>

      <div className="page-content">
        <div className="card" style={{ marginBottom: '24px' }}>
          <div className="card-header">
            <h3 className="card-title">Project Details</h3>
          </div>
          <div className="card-body">
            {!isEditing ? (
              <div>
                <div style={{ marginBottom: '20px' }}>
                  <label style={{ fontSize: '12px', fontWeight: '600', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>Name</label>
                  <p style={{ fontSize: '16px', fontWeight: '500', marginTop: '4px' }}>{project.name}</p>
                </div>
                <div style={{ marginBottom: '20px' }}>
                  <label style={{ fontSize: '12px', fontWeight: '600', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>Client</label>
                  <p style={{ fontSize: '16px', fontWeight: '500', marginTop: '4px' }}>{project.client}</p>
                </div>
                <div style={{ marginBottom: '20px' }}>
                  <label style={{ fontSize: '12px', fontWeight: '600', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>Managers</label>
                  <p style={{ fontSize: '16px', fontWeight: '500', marginTop: '4px' }}>{(project.managers || []).map(m => m.name).join(', ') || 'Not assigned'}</p>
                </div>
                <div style={{ marginBottom: '20px' }}>
                  <label style={{ fontSize: '12px', fontWeight: '600', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>Reporting Area</label>
                  <p style={{ fontSize: '16px', fontWeight: '500', marginTop: '4px' }}>{project.reporting_area || '-'}</p>
                </div>
                <div>
                  <label style={{ fontSize: '12px', fontWeight: '600', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>Description</label>
                  <p style={{ fontSize: '16px', fontWeight: '500', marginTop: '4px', whiteSpace: 'pre-wrap' }}>
                    {project.description || 'No description provided'}
                  </p>
                </div>
              </div>
            ) : (
              <div>
                <div style={{ marginBottom: '20px' }}>
                  <label className="form-label">Project Name</label>
                  <input 
                    type="text" 
                    className="form-input" 
                    value={editData.name} 
                    onChange={(e) => setEditData({ ...editData, name: e.target.value })}
                  />
                </div>
                <div style={{ marginBottom: '20px' }}>
                  <label className="form-label">Client</label>
                  <input 
                    type="text" 
                    className="form-input" 
                    value={editData.client} 
                    onChange={(e) => setEditData({ ...editData, client: e.target.value })}
                  />
                </div>
                {isAdmin && (
                  <div style={{ marginBottom: '20px' }}>
                    <label className="form-label">Project Managers</label>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', maxHeight: '180px', overflowY: 'auto', padding: '10px', border: '1px solid var(--border)', borderRadius: '8px' }}>
                      {managers.map(m => (
                        <label key={m.id} style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
                          <input
                            type="checkbox"
                            checked={(editData.manager_ids || []).includes(m.id)}
                            onChange={(e) => {
                              if (e.target.checked) {
                                setEditData({ ...editData, manager_ids: [...(editData.manager_ids || []), m.id] });
                              } else {
                                setEditData({ ...editData, manager_ids: (editData.manager_ids || []).filter(id => id !== m.id) });
                              }
                            }}
                            style={{ width: '16px', height: '16px', margin: 0, cursor: 'pointer' }}
                          />
                          <span style={{ fontSize: '14px', color: 'var(--text-primary)' }}>{m.name}</span>
                        </label>
                      ))}
                    </div>
                  </div>
                )}
                <div style={{ marginBottom: '20px' }}>
                  <label className="form-label">Reporting Area</label>
                  <input 
                    type="text" 
                    className="form-input" 
                    value={editData.reporting_area || ''} 
                    onChange={(e) => setEditData({ ...editData, reporting_area: e.target.value })}
                  />
                </div>
                <div style={{ marginBottom: '20px' }}>
                  <label className="form-label">Project Icon (Image)</label>
                  <div style={{ display: 'flex', gap: '12px', alignItems: 'flex-start' }}>
                    <div style={{ flex: 1 }}>
                      <input 
                        type="file" 
                        accept="image/*" 
                        onChange={handleIconUpload}
                        style={{ display: 'block', marginBottom: '8px' }}
                      />
                      <p style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>Max size: 100KB. Recommended: square images</p>
                    </div>
                    {(iconPreview || editData.icon) && (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', alignItems: 'center' }}>
                        <img 
                          src={iconPreview || editData.icon} 
                          alt="Icon preview" 
                          style={{ width: '80px', height: '80px', borderRadius: '8px', objectFit: 'cover', border: '1px solid var(--border)' }}
                        />
                        <button 
                          type="button" 
                          className="btn btn-secondary" 
                          style={{ fontSize: '12px', padding: '4px 8px' }}
                          onClick={() => { setEditData({ ...editData, icon: null }); setIconPreview(null); }}
                        >
                          Remove
                        </button>
                      </div>
                    )}
                  </div>
                </div>
                <div>
                  <label className="form-label">Description</label>
                  <textarea 
                    className="form-input" 
                    rows="5"
                    value={editData.description || ''} 
                    onChange={(e) => setEditData({ ...editData, description: e.target.value })}
                    placeholder="Enter project description..."
                  />
                </div>
              </div>
            )}
          </div>
        </div>

        <div className="card">
          <div className="card-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <h3 className="card-title">Team Members</h3>
            {canEdit && !showAddMember && (
              <button className="btn btn-secondary" style={{ fontSize: '12px' }} onClick={() => setShowAddMember(true)}>
                + Add Member
              </button>
            )}
          </div>
          <div className="card-body">
            {showAddMember && (
              <div style={{ marginBottom: '20px', padding: '16px', backgroundColor: '#f1f5f9', borderRadius: '8px', border: '1px solid var(--border)' }}>
                <div style={{ marginBottom: '12px', display: 'flex', gap: '8px' }}>
                  <select 
                    className="form-select" 
                    value={selectedMemberToAdd} 
                    onChange={(e) => setSelectedMemberToAdd(e.target.value)}
                    style={{ flex: 1 }}
                  >
                    <option value="">Select a member to add</option>
                    {availableMembers.map(u => <option key={u.id} value={u.id}>{u.name}</option>)}
                  </select>
                  <button className="btn btn-primary" onClick={handleAddMember} style={{ whiteSpace: 'nowrap' }}>
                    Add
                  </button>
                  <button className="btn btn-secondary" onClick={() => setShowAddMember(false)} style={{ whiteSpace: 'nowrap' }}>
                    Cancel
                  </button>
                </div>
              </div>
            )}
            {projectMembers.length > 0 ? (
              <div style={{ display: 'grid', gap: '12px' }}>
                {projectMembers.map(member => (
                  <div key={member.user_id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '12px', backgroundColor: '#f8fafc', borderRadius: '6px', border: '1px solid var(--border)' }}>
                    <div>
                      <p style={{ fontWeight: '500', marginBottom: '4px' }}>{member.user_name}</p>
                      {member.bill_rate !== undefined && (
                        <p style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>Bill Rate: ${member.bill_rate}</p>
                      )}
                    </div>
                    {canEdit && (
                      <button 
                        className="btn btn-icon" 
                        style={{ color: '#ef4444' }}
                        onClick={() => handleRemoveMember(member.user_id)}
                        title="Remove member"
                      >
                        <X size={18} />
                      </button>
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <p style={{ color: 'var(--text-secondary)', textAlign: 'center', padding: '20px' }}>
                No members assigned to this project
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default ProjectDetail;
