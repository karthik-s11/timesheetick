import React, { useState, useEffect } from 'react';
import { projectsAPI, usersAPI } from '../services/api';
import useAuthStore from '../stores/authStore';
import { Plus, X, Edit2, Trash2, Users } from 'lucide-react';

const Projects = () => {
  const { user, isAdmin } = useAuthStore();
  const [projects, setProjects] = useState([]);
  const [managers, setManagers] = useState([]);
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
    fetchManagers();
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

  const fetchManagers = async () => {
    try {
      const response = await usersAPI.getManagers();
      const allManagers = response?.data?.data || [];
      // Admins see everyone; Managers only see themselves for assignment
      if (isAdmin()) {
        setManagers(allManagers);
      } else {
        setManagers(allManagers.filter(m => m.id === user?.id));
      }
    } catch (error) {
      console.error('Error fetching managers:', error);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const finalData = {
      ...formData,
      // Force Manager ID if not Admin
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
        <div className="header-title"><h2>Projects</h2></div>
        <button className="btn btn-primary" onClick={() => {
          setSelectedProject(null);
          setFormData({ name: '', client: '', manager_id: isAdmin() ? '' : user?.id, reporting_area: '' });
          setShowModal(true);
        }}>
          <Plus size={18} /> New Project
        </button>
      </header>

      <div className="page-content">
        <div className="table-container">
          <table className="table">
            <thead>
              <tr><th>Project</th><th>Client</th><th>Manager</th><th>Actions</th></tr>
            </thead>
            <tbody>
              {projects.map(p => (
                <tr key={p.id}>
                  <td>{p.name}</td>
                  <td>{p.client}</td>
                  <td>{p.manager_name}</td>
                  <td>
                    {isAdmin() && (
                      <button className="btn-icon" onClick={() => { setSelectedProject(p); setFormData(p); setShowModal(true); }}><Edit2 size={16} /></button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {showModal && (
        <div className="modal-overlay" onClick={() => setShowModal(false)}>
          <div className="modal" onClick={e => e.stopPropagation()}>
            <form onSubmit={handleSubmit}>
              <div className="modal-header"><h3>{selectedProject ? 'Edit' : 'Create'} Project</h3></div>
              <div className="modal-body">
                <input className="form-input mb-4" placeholder="Name" value={formData.name} onChange={e => setFormData({ ...formData, name: e.target.value })} required />
                <input className="form-input mb-4" placeholder="Client" value={formData.client} onChange={e => setFormData({ ...formData, client: e.target.value })} required />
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
              <div className="modal-footer">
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