import React, { useState, useEffect } from 'react';
import { projectsAPI, usersAPI } from '../services/api';
import useAuthStore from '../stores/authStore';
import { Plus, Edit2, Trash2 } from 'lucide-react';

const Projects = () => {
  const { user, isAdmin, isManager } = useAuthStore();
  const [projects, setProjects] = useState([]);
  const [managers, setManagers] = useState([]);
  const [allUsers, setAllUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [selectedProject, setSelectedProject] = useState(null);
  const [formData, setFormData] = useState({ name: '', client: '', manager_id: '', reporting_area: '' });

  useEffect(() => {
    fetchProjects();
    fetchInitialData();
  }, []);

  const fetchProjects = async () => {
    setLoading(true);
    try {
      const response = await projectsAPI.list();
      setProjects(response?.data?.data?.projects || []);
    } catch (error) {
      console.error('Error fetching projects:', error);
    } finally {
      setLoading(false);
    }
  };

  const fetchInitialData = async () => {
    try {
      const [mgrRes, userRes] = await Promise.all([usersAPI.getManagers(), usersAPI.list()]);
      setManagers(mgrRes?.data?.data || []);
      setAllUsers(userRes?.data?.data || []);
    } catch (error) {
      console.error('Error fetching data:', error);
    }
  };

  const handleAddMember = async (projectId, userId) => {
    try {
      await projectsAPI.addMember(projectId, { user_id: parseInt(userId), bill_rate: 0 });
      fetchProjects();
    } catch (error) {
      alert('Failed to assign member');
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const finalData = { ...formData, manager_id: isAdmin() ? formData.manager_id : user?.id };
    try {
      if (selectedProject) { await projectsAPI.update(selectedProject.id, finalData); }
      else { await projectsAPI.create(finalData); }
      setShowModal(false);
      fetchProjects();
    } catch (error) {
      alert('Failed to save project');
    }
  };

  const handleDeleteProject = async (projectId) => {
    if (window.confirm('Are you sure you want to delete this project?')) {
      try {
        await projectsAPI.delete(projectId);
        fetchProjects();
      } catch (error) {
        alert('Failed to delete project');
      }
    }
  };

  return (
    <div className="page-container">
      <header className="header">
        <div className="header-title"><h2>Projects</h2></div>
        {(isAdmin || isManager) && (
          <button className="btn btn-primary" onClick={() => { setSelectedProject(null); setFormData({ name: '', client: '', manager_id: isAdmin ? '' : user?.id, reporting_area: '' }); setShowModal(true); }}>
            <Plus size={18} /> New Project
          </button>
        )}
      </header>

      <div className="page-content">
        {loading ? (
          <div className="text-center py-8">Loading projects...</div>
        ) : projects.length === 0 ? (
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
                {projects.map(p => {
                  const canManage = isAdmin || (isManager && p.manager_id === user?.id);
                  return (
                    <tr key={p.id}>
                      <td><div className="font-bold">{p.name}</div><div className="text-xs text-secondary">{p.client}</div></td>
                      <td>{p.manager_name}</td>
                      <td>
                        <div className="flex flex-wrap gap-2 items-center">
                          {(p.members || []).map(m => (
                            <span key={m.user_id} className="px-2 py-1 bg-slate-100 rounded text-xs border border-slate-200">{m.user_name}</span>
                          ))}
                          {canManage && (
                            <select className="form-select text-xs py-1" onChange={(e) => handleAddMember(p.id, e.target.value)} value="">
                              <option value="" disabled>+ Assign</option>
                              {allUsers.filter(u => !(p.members || []).some(m => m.user_id === u.id)).map(u => <option key={u.id} value={u.id}>{u.name}</option>)}
                            </select>
                          )}
                        </div>
                      </td>
                      <td className="flex gap-2">
                        {canManage && (
                          <button className="btn-icon" onClick={() => { setSelectedProject(p); setFormData(p); setShowModal(true); }} title="Edit"><Edit2 size={16} /></button>
                        )}
                        {isAdmin && (
                          <button className="btn-icon btn-danger" onClick={() => handleDeleteProject(p.id)} title="Delete"><Trash2 size={16} /></button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {showModal && (
        <div className="modal-overlay" onClick={() => setShowModal(false)}>
          <div className="modal" onClick={e => e.stopPropagation()}>
            <form onSubmit={handleSubmit}>
              <div className="modal-header"><h3>{selectedProject ? 'Edit' : 'Create'} Project</h3></div>
              <div className="modal-body">
                <input className="form-input mb-4" placeholder="Name" value={formData.name} onChange={e => setFormData({ ...formData, name: e.target.value })} required />
                <input className="form-input mb-4" placeholder="Client" value={formData.client} onChange={e => setFormData({ ...formData, client: e.target.value })} required />
                <select className="form-select" value={formData.manager_id || ''} onChange={e => setFormData({ ...formData, manager_id: e.target.value })} required disabled={!isAdmin}>
                  <option value="">Select Manager</option>
                  {managers.map(m => <option key={m.id} value={m.id}>{m.name}</option>)}
                </select>
              </div>
              <div className="modal-footer">
                <button type="button" className="btn btn-secondary" onClick={() => setShowModal(false)}>Cancel</button>
                <button type="submit" className="btn btn-primary">Save Project</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

export default Projects;