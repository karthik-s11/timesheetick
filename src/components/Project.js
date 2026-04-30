import React, { useEffect, useState } from 'react';
import DeleteIcon from '@mui/icons-material/Delete';
import EditIcon from '@mui/icons-material/Edit';
import {
    getProjects,
    createProject,
    updateProject,
    deleteProject,
    addProjectMember,
    getProjectMembers
} from "../service/api/project";
import { getManagers, getUsers } from "../service/api/users";

const Projects = ({ user }) => {

    const rolesFromArray = user?.roles?.map(r => r.value) || [];
    const rolesFromSingle = user?.role ? [user.role] : [];
    const roles = [...rolesFromArray, ...rolesFromSingle];
    const isAdmin = roles.includes("Admin");
    const isManager = roles.includes("Manager");

     console.log("USER:", user);
     console.log("ROLES:", roles); 
     console.log("isAdmin:", isAdmin);

    const [projectData, setProjectData] = useState([]);
    const [clients, setClients] = useState([]);
    const [employees, setEmployees] = useState([]);
    const [managers, setManagers] = useState([]);

    const [showAssignModal, setShowAssignModal] = useState(false);
    const [selectedClient, setSelectedClient] = useState('');
    const [selectedProject, setSelectedProject] = useState(null);
    const [teamMembers, setTeamMembers] = useState([]);
    const [selectedManager, setSelectedManager] = useState("");

    const [newClientName, setNewClientName] = useState('');
    const [newProjectName, setNewProjectName] = useState('');
    const [allProjects, setAllProjects] = useState([]);
    const [selectedProjectName, setSelectedProjectName] = useState(""); 

    const [existingIds, setExistingIds] = useState([]);
    const [existingMembers, setExistingMembers] = useState([]);

    const [toast, setToast] = useState({ show: false, message: '' });

    const showNotification = (msg, type = 'success') => {
        setToast({ show: true, message: msg, type });
        setTimeout(() => setToast({ show: false, message: '', type: 'success' }), 3000);
    };

    //FETCH DATA
    const fetchProjects = async () => {
        const response = await getProjects();
        const res = response?.data?.projects || response || [];
        console.log("PROJECT API:", res);

        setAllProjects(res);

        const formatted = res.map(p => ({
            id: p.id,
            name: p.name,
            client: p.client,
            manager: p.managers?.map(m => m.name).join(", "),
            manager_ids: p.manager_ids,
            team: p.members?.map(m => m.user_name).join(", ") || "Not Assigned",
            status: p.status ? 'Active' : 'Inactive'
        }));

            const visibleProjects = isAdmin
            ? formatted
            : formatted.filter(p => 
                
            Array.isArray(p.manager_ids) &&
            user?.id &&
            p.manager_ids.includes(Number(user?.id || user?.user_id))
        );
        
    setProjectData(visibleProjects);


        const uniqueClients = [...new Map(
            res.map(p => [p.client, { id: p.client, name: p.client }]))
            .values()];
            
            setClients(uniqueClients);
    };

    const fetchManagers = async () => {
        const res = await getManagers();
        const data = res?.data || res || [];
        setManagers(Array.isArray(data) ? data : []);
    };

    const fetchUsers = async () => {
        const res = await getUsers();
        const employeesData = res?.data?.users || res || [];
        setEmployees(employeesData);
    };

    useEffect(() => { 
        fetchProjects();
        fetchManagers();
        fetchUsers();

    }, []);

    useEffect(() => {
    console.log("Managers:", managers);
}, [managers]);

    //EDIT
    const handleEditClick = (proj) => {
        setSelectedProject(proj);
        setSelectedClient(proj.client);          
        setSelectedProjectName(proj.name); 
        setNewClientName(proj.client);
        setNewProjectName(proj.name);
        setSelectedManager(proj.manager_id);
        setShowAssignModal(true);
    };

    // ADMIN SAVE
    const handleSaveAction = async () => {
        if (!newClientName || !newProjectName || !selectedManager) {
            alert("Please fill all admin fields");
            return;
        }

        const payload = {
            name: newProjectName,
            client: newClientName,
            manager_ids: selectedManager ? [Number(selectedManager)] : [],
            reporting_area: "",
        };
         console.log("PAYLOAD:", payload); 

        try {
            let res;
            if (selectedProject) {
                res = await updateProject(selectedProject.id, payload);

            } else {
                res = await createProject(payload);    
            }
            showNotification(res.message);

            fetchProjects();
            closeAndReset();

        } catch (err) {
            console.error(err);
            alert("Failed to save project");

        }
    };

    const closeAndReset = () => {
        setNewClientName('');
        setNewProjectName('');
        setSelectedManager("");
        setSelectedProject(null);
        setShowAssignModal(false);
    };

    const handleSave = async () => {
         console.log("Saving...", {
            isAdmin,
            isManager,

            selectedProject,
            newClientName,
            newProjectName,
            selectedManager
        });

        console.log("Selected Project:", selectedProject);
        console.log("Manager IDs:", selectedProject?.manager_ids);
        console.log("User ID:", user.id);

    try {
        if (isAdmin) {
            await handleSaveAction();
        } else {
            if (!selectedProject) {
                alert("Please select a project");
                return;
            }

            if (teamMembers.length === 0) {
                alert("Please select team members");
                return;
            }

            const res = await getProjectMembers(selectedProject.id);
            const existingMembers = res?.data || [];
            const existingIds = existingMembers.map(m => m.user_id);
            for (let userId of teamMembers) {
                if (!existingIds.includes(userId)) {
                    await addProjectMember(selectedProject.id, {
                        user_id: userId
                    });
                }
            }

            showNotification("Team assigned successfully");
            await fetchProjects();
            closeAndReset();   
        }
    } catch (err) {
        console.error(err);
        alert("Something went wrong");
    }
};

const filteredEmployees = employees?.filter(
  emp => emp.parent_id === user?.id
) || [];

    return (
        <div className="main-content">

            {toast.show && (
                <div className={`toast-notification ${toast.type === 'error' ? 'toast-error' : 'toast-success'}`}>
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
                        {isAdmin &&(
                            <button className="btn-primary" onClick={() => {
                                setSelectedProject(null);
                                setNewClientName('');
                                setNewProjectName('');
                                setSelectedManager("");
                                setShowAssignModal(true)
                                }}
                            >
                                Create & Assign
                            </button>
                        )}
                        {isManager &&  (
                            <button className="btn-primary" onClick={() => {
                                closeAndReset();
                                setSelectedClient('');
                                setTeamMembers([]); 
                                setShowAssignModal(true)
                                }}
                            >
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
                            <th>Client</th>
                            <th>Manager</th>
                            {isManager && <th>Team Allocation</th>}
                            <th>Status</th>
                            <th>Actions</th>
                        </tr>
                    </thead>

                    <tbody>
                        {projectData.map(proj => (
                            <tr key={proj.id}>
                                <td>{proj.name}</td>
                                <td>{proj.client}</td>
                                <td>{proj.manager}</td>
                                {isManager && <td>{proj.team}</td>}
                                <td>{proj.status}</td>

                                <td className="action-cell">
                                    <button className="icon-only-btn btn-edit-standard" onClick={() => handleEditClick(proj)}>
                                        <EditIcon />
                                    </button>

                                    <button className="icon-only-btn btn-delete-standard" onClick={async () => {
                                        if (window.confirm(`Are you sure you want to deactivate ${proj.name}?`)) {
                                            await deleteProject(proj.id);
                                            fetchProjects();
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

                        {isAdmin && (
                            <>
                                <label>Client Name</label>
                                <input
                                    className="form-control"
                                    value={newClientName}
                                    onChange={(e) => setNewClientName(e.target.value)}
                                />

                                <label>Project Name</label>
                                <input
                                    className="form-control"
                                    value={newProjectName}
                                    onChange={(e) => setNewProjectName(e.target.value)}
                                />

                                <label>Assign Manager</label>
                                <select
                                    className="form-control select"
                                    value={selectedManager}
                                    onChange={(e) => setSelectedManager(Number(e.target.value))}
                                >
                                    <option value="">-- Select Manager --</option>
                                    {managers.map(m => (
                                        <option key={m.id} value={m.id}>{m.name}</option>
                                    ))}
                                </select>
                            </>
                        )}

                        {isManager && (
                            <>
                                <label>Select Client:</label>
                                <select
                                    className="form-control select"
                                    value={selectedClient}
                                    onChange={(e) => setSelectedClient(e.target.value)}
                                >
                                    <option value="">-- Select --</option>
                                    {clients.map(c => (
                                        <option key={c.id} value={c.id}>{c.name}</option>
                                    ))}
                                </select>

                                <label>Select Project:</label>
                                
                                <select
                                    className="form-control select"
                                    value={selectedProject?.id || ""}
                                    onChange={ (e) => {
                                         const proj = allProjects.find(p => p.id === Number(e.target.value));
                                         setSelectedProject(proj);
                                         setSelectedProjectName(proj?.name || "");   
                                        }}
                                >
                                    <option value="">-- Select Project --</option>
                                    {allProjects.filter(p => p.client === selectedClient).map(p => (
                                        <option key={p.id} value={p.id}>{p.name}</option>
                                    ))}
                                </select>

                                <label>Assign Team Members:</label>
                                <select
                                    className="form-control select"
                                    multiple
                                    onChange={(e) =>
                                        setTeamMembers(
                                            Array.from(e.target.selectedOptions, o => Number(o.value))
                                        )
                                    }
                                >
                                    {filteredEmployees.map(emp => (
                                        <option key={emp.id} value={emp.id}disabled={existingIds.includes(emp.id)}
                                        >
                                            {emp.name} {existingIds.includes(emp.id) ? "(Already Assigned)" : ""}
                                        </option>
                                    ))}
                                </select>
                            </>
                        )}

                        <div className="modal-actions">
                            <button className="btn-save-standard"
                            
                            onClick={handleSave}
                            
                            >
                                Save
                            </button>

                            <button className="btn-cancel-standard" onClick={closeAndReset}>
                                Cancel
                            </button>
                        </div>

                    </div>
                </div>
            )}
        </div>
    );
};

export default Projects;