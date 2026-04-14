import React, { useState } from 'react';
import DeleteIcon from '@mui/icons-material/Delete';
import EditIcon from '@mui/icons-material/Edit';



const Projects = ({ user }) => {
    const role = user?.role;

    const [clients, setClients] = useState([ 
        { id: 'c101', name: 'Tickmarks Internal' },
        { id: 'c102', name: 'Enterprise Corp' },
        { id: 'c103', name: 'Global Inc' }
    ]);

    const employees = ['Alice', 'Bob', 'Charlie', 'David'];

    const [projectData, setProjectData] = useState([
        { id: 1, name: 'oracle fusion', clientId: 'c101', client: 'Tickmarks Internal', manager: 'John', team: '3 members', status: 'Active' },
        { id: 2, name: 'NetSuite ERP', clientId: 'c102', client: 'Enterprise Corp', manager: 'smith', team: '4 members', status: 'Inactive' },
        { id: 3, name: 'Workday hcm', clientId: 'c103', client: 'Global Inc', manager: 'jones', team: '5 members', status: 'Active' },
    ]);

    const [showAssignModal, setShowAssignModal] = useState(false);
    const [selectedClient, setSelectedClient] = useState('');
    const [selectedProject, setSelectedProject] = useState(null);
    const [teamMembers, setTeamMembers] = useState([]);
    const [selectedManager, setSelectedManager] = useState('');

    
    const [newClientId, setNewClientId] = useState('');
    const [newClientName, setNewClientName] = useState('');
    const [newProjectName, setNewProjectName] = useState('');

    const [toast, setToast] = useState({show: false, message: ''});

    const showNotification =(msg, type ='success') => {
        setToast({show: true, message: msg, type:type });
        setTimeout(() => setToast({show: false, message: '', type:'success'}),3000);
    };

    const handleEditClick = (proj) => {
        setSelectedProject(proj);
        setNewClientId(proj.clientId);
        setNewClientName(proj.client);
        setNewProjectName(proj.name);
        setSelectedManager(proj.manager);
        setShowAssignModal(true);
    };



    
    const handleSaveAction = () => {
        if (!newClientId || !newClientName || !newProjectName || !selectedManager) {
            alert("Please fill all admin fields");
            return;
        }

        // LOGIC FOR UPDATING EXISTING PROJECT
        if (selectedProject) {
            const updated =projectData.map(p =>
                p.id === selectedProject.id
                ? {...p, name: newProjectName, clientId: newClientId, client: newClientName, manager: selectedManager}
                :p
            );
            setProjectData(updated);
            showNotification("Project updated successfully");

        }else{// LOGIC FOR CREATING NEW
            const newEntry = {
            id: Date.now(), 
            name: newProjectName,
            clientId: newClientId,
            client: newClientName,
            manager: selectedManager,
            team: 'Not Assigned', 
            status: 'Active'
        };
        setProjectData([...projectData, newEntry]);
        showNotification("New project created successfully");
        }
        closeAndReset();

        };

        const closeAndReset =() => {
            setNewClientId('');
            setNewClientName('');
            setNewProjectName('');
            setSelectedManager('');
            setSelectedProject(null);
            setShowAssignModal(false);

        };

    return (
        <div className="main-content">
            {toast.show && (
                <div className = {`toast-notification ${toast.type === 'error' ? 'toast-error' : 'toast-success'}`}>
                    {toast.message}
                </div>
            )}
            <header className="page-header">
                <div className="header-row">
                    <div>
                        <h2>Project Management</h2>
                        <p className="subtitle">Overview of all active Enterprise projects</p>
                    </div>
                    <div className="header-action">
                        {role === 'Admin' && (
                            <button className="btn-primary" onClick={() => {  setShowAssignModal(true); }}>
        
                                 Create & Assign
                            </button>
                        )}
                        {role === 'Manager' && (
                            <button className="btn-primary" onClick={() => setShowAssignModal(true)}>
                                Assign Team
                            </button>
                        )}
                    </div>
                </div>
            </header>

            <div className="recent-activity">
                <table className="enterprise-table">
                    <thead>
                        <tr>
                            <th>Project Name</th>
                            <th>Client ID</th>
                            <th>Client</th>
                            <th>Manager</th>
                            {role === 'Manager' && <th>Team Allocation</th>}
                            <th>Status</th>
                            <th>Actions</th>
                        </tr>
                    </thead>
                    <tbody>
                        {projectData.map(proj => (
                            <tr key={proj.id}>
                                <td>{proj.name}</td>
                                <td>{proj.clientId}</td>
                                <td>{proj.client}</td>
                                <td>{proj.manager}</td>
                                {role === 'Manager' && <td>{proj.team}</td>}
                                <td>
                                    <span className={proj.status === 'Active' ? 'badge-approved'
                                        : proj.status === 'Inactive' ?'badge-inactive':'badge-pending'}>
                                        {proj.status}
                                    </span>
                                </td>
                                <td className ="action-cell">
                                    <button className="icon-only-btn btn-edit-standard" onClick={() => handleEditClick(proj)}>
                                        <EditIcon />
                                    </button>

                                    <button className="icon-only-btn btn-delete-standard" onClick={() => {
                                        if (window.confirm(`Are you sure you want to delete ${proj.name}?`)){
                                            setProjectData(projectData.filter(p => p.id !== proj.id));
                                            showNotification("Project deleted successfully", "error"); 
                                        }
                                    }}>
                                        <DeleteIcon />
                                    </button>
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>

            {showAssignModal && (
                <div className="modal">
                    <div className="modal-content">
                        <h3>{selectedProject ? `Edit: ${selectedProject.name}` : 'Create New Project'}</h3>

                        
                        {role === 'Admin' && (
                            <>
                                <label>Client ID</label>
                                <input 
                                    type="text" 
                                    placeholder="e.g. c104" 
                                    value={newClientId} 
                                    onChange={(e) => setNewClientId(e.target.value)}
                                    disabled={role === 'Manager'}
                                    className={role === 'Manager' ? 'input-readonly' :''} 
                                />

                                <label>Client Name</label>
                                <input 
                                    type="text" 
                                    placeholder="e.g. Oracle Corp" 
                                    value={newClientName} 
                                    onChange={(e) => setNewClientName(e.target.value)}
                                    disabled={role === 'Manager'} 
                                    className={role === 'Manager' ? 'input-readonly' : ''} 
                                />

                                <label>Project Name</label>
                                <input 
                                    type="text" 
                                    placeholder="e.g. Finance ERP" 
                                    value={newProjectName} 
                                    onChange={(e) => setNewProjectName(e.target.value)} 
                                />

                                <label>Assign Manager</label>
                                <select value={selectedManager} onChange={(e) => setSelectedManager(e.target.value)}>
                                    <option value="">-- Select Manager --</option>
                                    <option>John</option>
                                    <option>Smith</option>
                                </select>
                            </>
                        )}

                    
                        {role === 'Manager' && (
                            <>
                                <label>Select Client:</label>
                                <select value={selectedClient} onChange={(e) => setSelectedClient(e.target.value)}>
                                    <option value="">-- Select --</option>
                                    {clients.map(c => <option key={c.id} value={c.id}>{c.id} - {c.name}</option>)}
                                </select>

                                <label>Select Project:</label>
                                <select onChange={(e) => setSelectedProject(projectData.find(p => p.id === Number(e.target.value)))} disabled={!selectedClient}>
                                    <option value="">-- Select Project --</option>
                                    {projectData.filter(p => p.clientId === selectedClient).map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
                                </select>

                                <label>Assign Team Members:</label>
                                <select multiple onChange={(e) => setTeamMembers(Array.from(e.target.selectedOptions, o => o.value))}>
                                    {employees.map(emp => <option key={emp} value={emp}>{emp}</option>)}
                                </select>
                            </>
                        )}

                        <div className="modal-actions">
                            <button className="btn-save-standard" onClick={role === 'Admin' ? handleSaveAction : () => {
                                if (selectedProject) {
                                    setProjectData(projectData.map(p => p.id === selectedProject.id ? { ...p, team: `${teamMembers.length} members` } : p));
                                }
                                setShowAssignModal(false);
                            }}>
                                Save
                            </button>
                            <button className="btn-cancel-standard" onClick={() => setShowAssignModal(false)}>Cancel</button>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
};

export default Projects;