
import React, {useState} from 'react';
import UploadFileIcon from '@mui/icons-material/UploadFile';

const UserProvisioning = ({user}) => {
    
    const [users, setUsers] =useState ([
        {name: "john Doe", email: "john@tickmarks.com", role: "Employee", manager: "Jane Smith", status: "Active"}
    ]);

    const [fileName, setFileName] = useState("");
    const [successMsg, setSuccessMsg] = useState("");

    const [assignData, setAssignData] = useState({
        user: "",
        project: ""
    });
    const [assignedProjects, setAssignedProjects] = useState([]);

    
    const [formData, setFormData] = useState({
        name:"",
        email: "",
        role: "",
        manager: "",
    });

    const handleChange =(e) =>{
        const {name, value} = e.target;
        setFormData(prev =>({
            ...prev,
            [name]: value,
        }));
    };

    const handleCreateUser =() =>{
        if (!formData.name || !formData.email || !formData.role) {
            alert("Please fill in the required fields");
            return;
        }

    const exits = users.some(u => u.email === formData.email);
    if (exits) {
        alert("User already");
    }
    
        setUsers(prev => [...prev, 
            {formData, status:"Active"}]);
        setSuccessMsg("User created successfully");
        setFormData({
            name:"",
            email:"",
            role:"",
            manager:""
        });

    };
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

     const handleAssignChange = (e) => {
        const { name, value } = e.target;
        setAssignData(prev => ({
            ...prev,
            [name]: value
        }));
    };

    const handleAssignProject = () => {
        if (!assignData.user || !assignData.project) {
            alert("Please select user and enter project");
            return;
        }

        const newAssignment = {
            user: assignData.user,
            project: assignData.project
        };

        setAssignedProjects(prev => [...prev, newAssignment]);

        setSuccessMsg(`Assigned ${assignData.user} to ${assignData.project}`);

        setAssignData({
            user: "",
            project: ""
        });
    };


    return (
    <div className="main-content">
        <header className="page-header">
            <div className="header-row">
                <h2>User Provisioning</h2>
                
                <div className="header-action">
                {user.role === "Admin" && (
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
       

        {user.role === "Admin" &&(
            <div className="form-container">
                <h3>Add New User</h3>
                <div className="provision-form">
                <input
                 type="text"
                 name="name" 
                 placeholder="Full Name" 
                 className="standard-input" 
                 value={formData.name}
                 onChange={handleChange}
               />
                <input
                 type="email" 
                 name="email"
                 placeholder="Email Address" 
                 className="standard-input"
                 value={formData.email}
                 onChange={handleChange}
                />
                
                <select
                   name="role"
                   className="standard-select"
                   value={formData.role}
                   onChange={handleChange} 
                >
                
                    <option value="">Select Role</option>
                    <option value="Admin">Admin</option>
                    <option value="Manager">Manager</option>
                    <option value="Employee">Employee</option>
                </select>

                <select
                    name="manager"
                    className="standard-select"
                    value={formData.manager}
                    onChange={handleChange}
                >

                    <option value="">Assign Manager</option>
                    {users.filter(u => u.role === 'Manager').map (m => (
                        <option key = {m.email} value={m.name}>{m.name}</option>
                    ))}
                </select>

                <button className="btn-primary" onClick={handleCreateUser}>
                    Create User
                </button>
            </div>
        </div>
        )}

        {user.role === "Manager" &&(
            <div className="form-container">
                <h3>Assign Users to Project</h3>
                {successMsg && (
                    <p className="success-msg">{successMsg}</p>
                )}

                <div className="provision-form">
                    <select name="user"
                    className="standard-select"
                    value={assignData.user}
                    onChange={handleAssignChange}
                    >

                        <option>Select Users</option>
                        {users.map(u => (
                            <option key = {u.email} value={u.name}>{u.name}</option>
                        ))}
                    </select>

                    <input type ="text"
                    name="project"
                    placeholder="Project Name"
                    className="standard-input"
                    value={assignData.project}
                    onChange={handleAssignChange}
                    />
                    <button className="btn-primary" onClick={handleAssignProject}>
                        Assign to Project
                    </button> 
                </div>
            </div>
        )}

        {assignedProjects.length > 0 && (
            <div className="form-container">
                <h3>Assigned Projects</h3>

                <table className="enterprise-table">
                    <thead>
                        <tr>
                            <th>User</th>
                            <th>Project</th>
                        </tr>
                    </thead>
                    <tbody>
                        {assignedProjects.map((item, index) => (
                            <tr key={index}>
                                <td>{item.user}</td>
                                <td>{item.project}</td>
                            </tr>
                        ))}
                    </tbody>
                </table>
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
                    </tr>
                </thead>
                <tbody>
                    {users.map((user, index) => (
                        <tr key={index}>
                            <td>{user.name}</td>
                            <td>{user.email}</td>
                            <td>{user.role}</td>
                            <td>{user.manager}</td>
                            <td><span className="status-pill">{user.status}</span></td>
                        </tr>
                    ))}
                    
                </tbody>
            </table>
        </div>
    </div>
);
}
export default UserProvisioning;