import React, { useState, useEffect } from 'react';
import { projectsAPI, usersAPI } from '../services/api';
import useAuthStore from '../stores/authStore';
import {
  Plus,
  X,
  Edit2,
  Trash2,
  Users,
} from 'lucide-react';

const Projects = () => {
  const { user, isAdmin, isManager } = useAuthStore();
  const [projects, setProjects] = useState([]);
  const [managers, setManagers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [showMembersModal, setShowMembersModal] = useState(false);
  const [selectedProject, setSelectedProject] = useState(null);
  const [projectMembers, setProjectMembers] = useState([]);
  const [formData, setFormData] = useState({
    name: '',
    client: '',
    manager_id: '',
    reporting_area: '',
  });

  useEffect(() => {
    fetchProjects();
    fetchManagers();
  }, [isAdmin]);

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

      if (isAdmin()) {
        // Admins can see and assign any manager
        setManagers(allManagers);
      } else {
        // Managers can only see themselves to ensure they are assigned to their own projects
        setManagers(allManagers.filter(m => m.id === user?.id));
      }
    } catch (error) {
      console.error('Error fetching managers:', error);
    }
  };

  const fetchProjectMembers = async (projectId) => {
    try {
      const response = await projectsAPI.getMembers(projectId);
      setProjectMembers(response?.data?.data || []);
    } catch (error) {
      console.error('Error fetching project members:', error);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    // Automatically force the manager_id to the current user if they are a Manager (not Admin)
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
      setSelectedProject(null);
      setFormData({ name: '', client: '', manager_id: '', reporting_area: '' });
      fetchProjects();
    } catch (error) {
      console.error('Error saving project:', error);
      alert('Failed to save project');
    }
  };

  const handleEdit = (project) => {
    setSelectedProject(project);
    setFormData({
      name: project.name,
      client: project.client,
      manager_id: project.manager_id,
      reporting_area: project.reporting_area || '',
    });
    setShowModal(true);
  };

  const handleDelete = async (projectId) => {
    if (window.confirm('Are you sure you want to deactivate this project?')) {
      try {
        await projectsAPI.delete(projectId);
        fetchProjects();
      } catch (error) {
        console.error('Error deleting project:', error);
      }
    }
  };

  const handleViewMembers = async (project) => {
    setSelectedProject(project);
    await fetchProjectMembers(project.id);
    setShowMembersModal(true);
  };

  if (loading) {
    return (
      <div className="loading-container">
        <div className="spinner"></div>
      </div>
    );
  }

  return (
    <div>
      <header className="header">
        <div className="header-title">
          <h2>Projects</h2>
          <p>Manage your projects and assignments</p>
        </div>
        {/* Only Admins and Managers can create new projects based on your workflow */}
        {(isAdmin() || isManager()) && (
          <div className="header-actions">
            <button
              className="btn btn-primary"
              onClick={() => {
                setSelectedProject(null);
                setFormData({
                  name: '',
                  client: '',
                  manager_id: isAdmin() ? '' : user?.id,
                  reporting_area: ''
                });
                setShowModal(true);
              }}
            >
              <Plus size={18} />
              New Project
            </button>
          </div>
        )}
      </header>

      <div className="page-content">
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">All Projects ({projects.length})</h3>
          </div>
          <div className="table-container">
            <table className="table">
              <thead>
                <tr>
                  <th>Project Name</th>
                  <th>Client</th>
                  <th>Manager</th>
                  <th>Reporting Area</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {projects.map((project) => (
                  <tr key={project.id}>
                    <td>
                      <div className="font-medium">{project.name}</div>
                    </td>
                    <td>{project.client}</td>
                    <td>{project.manager_name || '-'}</td>
                    <td>{project.reporting_area || '-'}</td>
                    <td>
                      <span className={`badge badge-${project.status ? 'active' : 'inactive'}`}>
                        {project.status ? 'Active' : 'Inactive'}
                      </span>
                    </td>
                    <td>
                      <div className="flex gap-2">
                        <button
                          className="btn btn-icon"
                          onClick={() => handleViewMembers(project)}
                          title="View Members"
                        >
                          <Users size={16} />
                        </button>
                        {isAdmin() && (
                          <>
                            <button
                              className="btn btn-icon"
                              onClick={() => handleEdit(project)}
                              title="Edit"
                            >
                              <Edit2 size={16} />
                            </button>
                            <button
                              className="btn btn-icon"
                              onClick={() => handleDelete(project.id)}
                              title="Deactivate"
                            >
                              <Trash2 size={16} />
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {showModal && (
        <div className="modal-overlay" onClick={() => setShowModal(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3 className="modal-title">
                {selectedProject ? 'Edit Project' : 'Create New Project'}
              </h3>
              <button className="btn btn-icon" onClick={() => setShowModal(false)}>
                <X size={20} />
              </button>
            </div>
            <form onSubmit={handleSubmit}>
              <div className="modal-body">
                <div className="form-group">
                  <label className="form-label">Project Name</label>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="Enter project name"
                    value={formData.name}
                    onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                    required
                  />
                </div>

                <div className="form-group">
                  <label className="form-label">Client</label>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="Enter client name"
                    value={formData.client}
                    onChange={(e) => setFormData({ ...formData, client: e.target.value })}
                    required
                  />
                </div>

                <div className="form-group">
                  <label className="form-label">Project Manager</label>
                  <select
                    className="form-select"
                    value={formData.manager_id}
                    onChange={(e) => setFormData({ ...formData, manager_id: e.target.value })}
                    required
                    disabled={!isAdmin()} // Disable for Managers so they can only be assigned to themselves
                  >
                    {!isAdmin() && managers.length === 0 && (
                      <option value={user?.id}>{user?.name}</option>
                    )}
                    <option value="">Select a manager</option>
                    {managers.map((manager) => (
                      <option key={manager.id} value={manager.id}>
                        {manager.name} ({manager.email})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="form-group">
                  <label className="form-label">Reporting Area</label>
                  <select
                    className="form-select"
                    value={formData.reporting_area}
                    onChange={(e) => setFormData({ ...formData, reporting_area: e.target.value })}
                  >
                    <option value="">Select reporting area</option>
                    <option value="Audit">Audit</option>
                    <option value="Tax">Tax</option>
                    <option value="Advisory">Advisory</option>
                    <option value="Consulting">Consulting</option>
                    <option value="Other">Other</option>
                  </select>
                </div>
              </div>
              <div className="modal-footer">
                <button type="button" className="btn btn-secondary" onClick={() => setShowModal(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  {selectedProject ? 'Update Project' : 'Create Project'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {showMembersModal && (
        <div className="modal-overlay" onClick={() => setShowMembersModal(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3 className="modal-title">Project Members - {selectedProject?.name}</h3>
              <button className="btn btn-icon" onClick={() => setShowMembersModal(false)}>
                <X size={20} />
              </button>
            </div>
            <div className="modal-body">
              {projectMembers.length === 0 ? (
                <div className="text-center text-secondary">
                  No members assigned to this project
                </div>
              ) : (
                <div className="table-container">
                  <table className="table">
                    <thead>
                      <tr>
                        <th>Member</th>
                        <th>Email</th>
                        <th>Bill Rate</th>
                      </tr>
                    </thead>
                    <tbody>
                      {projectMembers.map((member) => (
                        <tr key={member.user_id}>
                          <td>
                            <div className="flex items-center gap-2">
                              <div className="avatar avatar-sm">
                                {member.user_name.split(' ').map(n => n[0]).join('')}
                              </div>
                              <span>{member.user_name}</span>
                            </div>
                          </td>
                          <td>{member.user_email}</td>
                          <td>{member.bill_rate ? `$${member.bill_rate}/hr` : '-'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default Projects;