import React, { useState, useEffect } from 'react';
import { projectsAPI, usersAPI } from '../services/api';
import useAuthStore from '../stores/authStore';
import { Plus, X, Edit2, Trash2, Users } from 'lucide-react';

const Projects = () => {
  const { user, isAdmin, isManager } = useAuthStore();
  const [projects, setProjects] = useState([]);
  const [managers, setManagers] = useState([]);
  const [allUsers, setAllUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [selectedProject, setSelectedProject] = useState(null);
  const [formData, setFormData] = useState({
    name: '',
    client: '',
    manager_id: '',
    reporting_area: '',
  });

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
      const [mgrRes, userRes] = await Promise.all([
        usersAPI.getManagers(),
        usersAPI.list()
      ]);

      const allManagers = mgrRes?.data?.data || [];
      setAllUsers(userRes?.data?.data || []);

      if (isAdmin()) {
        setManagers(allManagers);
      } else {
        setManagers(allManagers.filter(m => m.id === user?.id));
      }
    } catch (error) {
      console.error('Error fetching users:', error);
    }
  };

  const handleAddMember = async (projectId, userId) => {
    try {
      // Logic mirrored from your reference: add user to stream
      await projectsAPI.addMember(projectId, {
        user_id: parseInt(userId),
        bill_rate: 0
      });
      fetchProjects(); // Refresh to show new team member
    } catch (error) {
      alert('Failed to assign member to project');
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const finalData = {
      ...formData,
      manager_id: isAdmin() ? formData.manager_id : user?.id
    };

    try {
      if (selectedProject) {
        await projectsAPI.update(selectedProject.id, finalData);
      } else {
        await projectsAPI.create(finalData);
      }
      setShowModal(false);
      fetchProjects();
    } catch (error) {
      alert('Failed to save project');
    }
  };

  return (
    <div>
      <header className="header">
        <div className="header-title">
          <h2>Projects</h2>
          <p>Manage and allocate resources</p>
        </div>
        {(isAdmin() || isManager()) && (
          <button className="btn btn-primary" onClick={() => {
            setSelectedProject(null);
            setFormData({ name: '', client: '', manager_id: isAdmin() ? '' : user?.id, reporting_area: '' });
            setShowModal(true);
          }}>
            <Plus size={18} /> New Project
          </button>
        )}
      </header>

      <div className="page-content">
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
                // Access control: Admin sees all, Manager sees their own
                const canManage = isAdmin() || (isManager() && p.manager_id === user?.id);

                return (
                  <tr key={p.id}>
                    <td>
                      <div className="font-bold">{p.name}</div>
                      <div className="text-xs text-secondary">{p.client}</div>
                    </td>
                    <td>{p.manager_name}</td>
                    <td>
                      <div className="flex flex-wrap gap-2 items-center">
                        {p.members?.map(m => (
                          <span key={m.user_id} className="px-2 py-1 bg-slate-100 rounded text-xs border border-slate-200">
                            {m.user_name}
                          </span>
                        ))}

                        {canManage && (
                          <div className="relative">
                            <select
                              className="form-select text-xs py-1 pr-6"
                              onChange={(e) => handleAddMember(p.id, e.target.value)}
                              value=""
                            >
                              <option value="" disabled>+ Assign</option>
                              {allUsers
                                .filter(u => !p.members?.some(m => m.user_id === u.id))
                                .map(u => <option key={u.id} value={u.id}>{u.name}</option>)}
                            </select>
                          </div>
                        )}
                      </div>
                    </td>
                    <td>
                      <div className="flex gap-2">
                        {isAdmin() && (
                          <>
                            <button className="btn-icon" onClick={() => { setSelectedProject(p); setFormData(p); setShowModal(true); }}>
                              <Edit2 size={16} />
                            </button>
                            <button className="btn-icon text-danger" onClick={() => {/* Delete logic */ }}>
                              <Trash2 size={16} />
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {showModal && (
        <div className="modal-overlay" onClick={() => setShowModal(false)}>
          <div className="modal" onClick={e => e.stopPropagation()}>
            <form onSubmit={handleSubmit}>
              <div className="modal-header"><h3>{selectedProject ? 'Configure' : 'Initialize'} Project</h3></div>
              <div className="modal-body">
                <div className="form-group mb-4">
                  <label className="text-xs font-bold uppercase mb-1 d-block">Project Name</label>
                  <input className="form-input" placeholder="Name" value={formData.name} onChange={e => setFormData({ ...formData, name: e.target.value })} required />
                </div>
                <div className="form-group mb-4">
                  <label className="text-xs font-bold uppercase mb-1 d-block">Client</label>
                  <input className="form-input" placeholder="Client" value={formData.client} onChange={e => setFormData({ ...formData, client: e.target.value })} required />
                </div>
                <div className="form-group mb-4">
                  <label className="text-xs font-bold uppercase mb-1 d-block">Project Manager</label>
                  <select
                    className="form-select"
                    value={formData.manager_id}
                    onChange={e => setFormData({ ...formData, manager_id: e.target.value })}
                    required
                    disabled={!isAdmin()}
                  >
                    <option value="">Select Manager</option>
                    {managers.map(m => <option key={m.id} value={m.id}>{m.name}</option>)}
                  </select>
                </div>
              </div>
              <div className="modal-footer">
                <button type="submit" className="btn btn-primary w-full">Save Changes</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

export default Projects;