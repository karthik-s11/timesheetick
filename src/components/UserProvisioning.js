
import React, {useEffect, useState} from 'react';
import {getUsers, createUser, getManagers, deleteUser, updateUser, updateUserRoles } from "../service/api/users";
import UploadFileIcon from '@mui/icons-material/UploadFile';
import DeleteIcon from '@mui/icons-material/Delete';
import EditIcon from '@mui/icons-material/Edit';



const UserProvisioning = ({user}) => {
    console.log("USER PROP:", user);
    const rolesFromArray = user?.roles?.map(r => r.value) || [];
    const rolesFromSingle = user?.role ? [user.role] : [];
    const roles = [...rolesFromArray, ...rolesFromSingle];
    const isAdmin = roles.includes("Admin");
    const isManager = roles.includes("Manager");

    const [users, setUsers] =useState ([]);
    const [managers, setManagers] = useState([]);
    const [fileName, setFileName] = useState("");
    const [successMsg, setSuccessMsg] = useState("");
    const [editUser, setEditUser] = useState(null);
    
    const [formData, setFormData] = useState({
        name:"",
        email: ""
    });


    useEffect(() => {
        if (user) {
            fetchUsers();
            fetchManagers();
        }       
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [user]);

    const fetchUsers =  async() =>{
        try {
            const response = await getUsers();
            const apiUsers = response?.data?.users || [];

            console.log("Final users lis:", response);

            const formattedUsers = apiUsers
            .filter(u => u.status === true)
            .map(u => ({
                ...u,
                role: Array.isArray(u.roles)
                    ? u.roles.map(r => r.value)
                    : []
            }));

            const filteredUsers = isAdmin
               ? formattedUsers
               : formattedUsers.filter(u => 
                u.parent_id === user?.id ||
                u.manager_name === user?.name 
            );

               setUsers(filteredUsers);

    } catch (err) {
        console.error(err);
        setUsers([]);
    }         
    };

    const fetchManagers = async() => {
        try {
            const managerList = await getManagers();
            console.log("Managers:", managerList);
            const managersData = managerList?.data || managerList || [];
           setManagers(Array.isArray(managersData) ? managersData : []);
        } catch (err) {
            console.error(err);
            setManagers([]);
        }        
    };



    const handleChange =(e) =>{
        const {name, value} = e.target;
        setFormData(prev =>({
            ...prev,
            [name]: value,
        }));
    };

// create user
    const handleCreateUser = async () =>{
        if (!formData.name || !formData.email || !formData.role) {
            alert("Please fill in the required fields");
            return;
        }

        try {
            const payload ={
                name: formData.name,
                email: formData.email,
                roles: [formData.role],
                manager_id: formData.manager ? Number(formData.manager) : null
            };

            const data = await createUser(payload);
            
            if (data.status === "success") {
                setSuccessMsg("User created successfully");

                await fetchUsers();

                 setFormData({
                    name:"",
                    email:"",
                    role:"",
                    manager:""
                });

            } else {
                alert(data.message);
            }

        }catch (err) {
            console.error(err);
        }     
    };

    // Delete user
    const handleDeleteUser = async (id) => {
        if (!window.confirm("Delete this user?")) return;

        const data = await deleteUser(id);
        if (data?.status === "success") {
            setSuccessMsg("User deleted");
            setUsers(prev => prev.filter(u => u.id !== id));
        }
     };

     // Edit user
     const handleEditUser = (u) => {
        setEditUser({
            id: u.id,
            name: u.name,
            email: u.email,
            role: u.role[0] || "",
            manager: u.parent_id || ""
        });
     };

     const canEditUser = (targetUser) => {
        if (isAdmin) return true;

        if (isManager) {
            return targetUser &&
            (targetUser.parent_id === user?.id ||
            targetUser.manager_name === user?.name);
        }
        return false;
       };


     //Update user role
     const handleUpdateUser = async () => {
        try {
            if (!canEditUser(editUser)) {
                alert("Not allowed");
                return;
            }
        await updateUser(editUser.id,{
            name: editUser.name,
            email: editUser.email,
            manager: isAdmin ? editUser.manager : null
        });

        if (isAdmin || isManager) {
            await updateUserRoles(editUser.id,[editUser.role]);
        }
 
        setEditUser(null);
        setSuccessMsg("User updated")

        await fetchUsers();
     }catch (err) {
        console.error(err);
     }
    };

    // file upload
    const handleFileUpload =(e) =>{
        const file = e.target.files[0];
        if (!file) return;

        setFileName(file.name);

        const reader = new FileReader();
        reader.onload =(event) =>{
            const text =event.target.result;

            const [header, ...rows] = text.split(/\r?\n/);
            const keys = header.split(",").map(k => k.trim().toLowerCase());

            const data =rows
            .filter(row => row.trim() !== "")
            .map(row => {
                const values = row.split(",");

                return keys.reduce((obj,key,index) =>{
                    obj[key] =
                    values[index]?.trim ().replace("\r", "")  ||
                    (key === "status" ? "Active" : "");
                return obj;    
                }, {});
            });
          
            //mock api
            setUsers(prev => [...prev, ...data]);

            setSuccessMsg("Users imported successfully!");
        };
            reader.readAsText(file);

    }

    return (
    <div className="main-content">
        <header className="page-header">
            <div className="header-row">
                <h2>User Provisioning</h2>
                
                <div className="header-action">
                {isAdmin && (
                    <>
                    <input type="file"
                    accept=".csv"
                    id="bulkUpload"
                    hidden
                    onChange={handleFileUpload}
                   />
                   <label htmlFor="bulkUpload" className="btn-primary upload-btn">
                    <UploadFileIcon/>
                    Import Users
                   </label>                    
                    </>
                )}   

            </div>
            
                
    </div>

            <p className ="subtitle">Manage system access and roles</p>

            {fileName && (<p className = "file-name">{fileName}</p>)}
            {successMsg &&(<p className ="success-msg">{successMsg}</p>)}
        </header>
       

        {isAdmin &&(
            <div className="form-container add-user-form">
                <h3>Add New User</h3>
                <div className="provision-form">

                <input
                 type="text"
                 name="name" 
                 placeholder="Full Name" 
                 className="form-control" 
                 value={formData.name}
                 onChange={handleChange}
               />
                <input
                 type="email" 
                 name="email"
                 placeholder="Email Address" 
                 className="form-control"
                 value={formData.email}
                 onChange={handleChange}
                />
                
                <select
                   name="role"
                   className="form-control select"
                   value={formData.role}
                   onChange={handleChange} 
                >
                
                    <option value="">Select Role</option>
                    <option value="Admin">Admin</option>
                    <option value="Manager">Manager</option>
                    <option value="Member">Member</option>
                </select>

                <select
                    name="manager"
                    className="form-control select"
                    value={formData.manager}
                    onChange={handleChange}
                >

                    <option value="">Assign Manager</option>
                    {Array.isArray(managers) && managers.length > 0 ? (
                        managers.map(m => (
                        <option key={m.id} value={m.id}>
                            {m.name}
                        </option>
                    ))
                ) : (
                <option disabled>No managers available</option>
              )}
              </select>

                <button className="btn-primary" onClick={handleCreateUser}>
                    Create User
                </button>
            </div>
        </div>
        )}

        <div className="form-container">
            <h3>Existing Users</h3>
            <table className="enterprise-table">
                <thead>
                    <tr>
                        <th>Name</th>
                        <th>Email</th>
                        <th>Role</th>
                        <th>Manager</th>
                        <th>Status</th>
                        <th>Actions</th>
                    </tr>
                </thead>
                <tbody>
                    {users.map((u, index) => (
                        <tr key={u.id}>
                            <td>{u.name}</td>
                            <td>{u.email}</td>
                            <td>{Array.isArray(u.role)
                                 ?u.role?.join(", ")
                                 :u.role || "-"}</td>
                            <td>{u.manager_name || "-"}</td>
                            <td><span className="status-pill">
                                {u.status? "Active": "Inactive"}
                            </span></td>

                            <td className="action-cell">
                                {canEditUser(u) && (
                                    <>
                                <button className="icon-only-btn btn-edit-standard"
                                onClick={() => handleEditUser(u)}
                                >
                                    <EditIcon />
                                </button>
                                
                                <button className="icon-only-btn btn-delete-standard"
                                onClick={() => handleDeleteUser(u.id)}
                                >
                                    <DeleteIcon />
                                </button>
                                </>
                                )}
                            </td>
                            
                        </tr>
                    ))}
                    
                </tbody>
            </table>

            {editUser && (
                <div className="modal">
                    <div className="modal-content">
                    <h3>Edit user</h3>

                    <input className="form-control"
                    value={editUser.name}
                    onChange={(e) =>
                        setEditUser({...editUser, name: e.target.value})
                    }
                    />

                    <input className="form-control"
                    value={editUser.email}
                    onChange={(e) =>
                        setEditUser({...editUser,email:e.target.value})
                    }
                    />

                    {(isAdmin || isManager) &&(
                    <>
                    <select className="form-control"
                    value={editUser.role}
                    onChange={(e) =>
                        setEditUser({...editUser,role:e.target.value})
                    }
                    >
                        <option value="">Select role</option>
                        <option value="Admin">Admin</option>
                        <option value="Manager">Manager</option>
                        <option value="Member">Member</option>
                    </select>   

                    <select className="form-control"
                    value={editUser.manager}
                    onChange={(e) =>
                        setEditUser({...editUser,manager: Number(e.target.value)})
                    }
                    >
                        <option value="">Assign manager</option>
                        {managers.map(m => (
                            <option key={m.id} value={m.id}>
                                {m.name}
                            </option>
                        ))}
                    </select>
                    </>
                )}

                    <div className="modal-actions">

                    <button className="btn-save-standard" onClick={handleUpdateUser}>Save</button>
                    <button className="btn-cancel-standard" onClick={() => setEditUser(null)}>Cancel</button>    
                </div>
            </div>
        </div>

      )}
        </div>
    </div>
);
}
export default UserProvisioning;