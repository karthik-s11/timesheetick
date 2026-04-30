import { useNavigate } from "react-router-dom";
import React, { useEffect, useState } from 'react';
import ChevronLeftIcon from '@mui/icons-material/ChevronLeft';
import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import SettingsIcon  from '@mui/icons-material/Settings';
import NotificationsIcon from '@mui/icons-material/Notifications';
import AccountCircleIcon from '@mui/icons-material/AccountCircle';
import LogoutIcon from '@mui/icons-material/Logout';
import DashboardIcon  from '@mui/icons-material/Dashboard';
import AccessTimeIcon  from '@mui/icons-material/AccessTime';
import GroupAddIcon from '@mui/icons-material/GroupAdd';
import FolderIcon from '@mui/icons-material/Folder';
import AssignmentTurnedInIcon from '@mui/icons-material/AssignmentTurnedIn';
import BarChartIcon from '@mui/icons-material/BarChart';
import ToggleOnIcon from '@mui/icons-material/ToggleOn';
import ToggleOffIcon from '@mui/icons-material/ToggleOff';
import LockIcon from '@mui/icons-material/Lock';
import RadioButtonCheckedIcon from '@mui/icons-material/RadioButtonChecked';
import RadioButtonUncheckedIcon from '@mui/icons-material/RadioButtonUnchecked';


const Layout =({user, onLogout, children}) => {
    const navigate = useNavigate();

    console.log("ROLE FROM USER:", user.role);

    const [showProfileMenu, setShowProfileMenu] = useState(false);
    const [isCollapsed, setIsCollapsed] = useState(false);
    const [showSettings, setShowSettings] = useState(false);
    const [showNotifications, setShowNotifications] = useState(false);
    const [notificationsEnabled, setNotificationsEnabled] = useState(true);
    const [theme, setTheme] = useState('light');
    const [settingsView, setSettingsView] = useState('main');

    const [passwordData, setPasswordData] = useState({
        oldPassword: '',
        newPassword: '',
        confirmPassword: ''
    });

    const [notifications, setNotifications] = useState([
    { id: 1, text: "You were assigned to 'Project Alpha'", page: "projects", read: false },
    { id: 2, text: "Time entry for Monday was Rejected", page: "entries", read: false },
    { id: 3, text: "Time entry for Tuesday was Accepted", page: "entries", read: false } 
]);

    useEffect(() =>{
        if (!showSettings) setSettingsView('main');
    }, [showSettings]);


    useEffect(() => {
        document.body.className = theme === "dark" ? "dark-theme" : "light-theme";
    }, [theme]);

    const handlePasswordUpdate = (e) => {
        e.preventDefault();
        if (passwordData.newPassword !== passwordData.confirmPassword){
            alert ("New password do not match!");
            return;
        }
        
        alert("Password updated successfully!");
        setSettingsView('main');
        setPasswordData({oldPassword: '', newPassword:'', confirmPassword:''});
    };

    
    useEffect(() => {
        const handleClickOutside = (e) => {
            if (
                !e.target.closest(".nav-icon") &&
                !e.target.closest(".settings-dropdown") &&
                !e.target.closest(".notif-dropdown") &&
                !e.target.closest(".profile-trigger")
            ) {
                setShowSettings(false);
                setShowNotifications(false);
                setShowProfileMenu(false);
            }
        };

        document.addEventListener("click", handleClickOutside);
        return () => document.removeEventListener("click", handleClickOutside);
    }, []);

   


    return(
        <div className={`app-wrapper ${theme}`}>
            
            <nav className="top-navbar">
                <div className="left-navbar">
                    <span className="logo-text">Tickmarks</span>

                    <button 
                        className="toggle-btn" 
                        onClick={() => setIsCollapsed(!isCollapsed)}
                    >
                        {isCollapsed ? <ChevronRightIcon/> : <ChevronLeftIcon/>}
                    </button>
                </div>


                <div className="nav-controls">
                    <span 
                        className="nav-icon"
                        onClick={(e) => {
                            e.stopPropagation();
                            setShowSettings(!showSettings);
                            setShowNotifications(false);
                            setShowProfileMenu(false);
                        }}
                    >
                        <SettingsIcon/>
                    </span>

                    
                    {showSettings && (
                        <div className="settings-dropdown" onClick ={(e) =>e.stopPropagation()}>
                            {settingsView === 'main' &&(
                                <>
                                <div className="menu-item">
                                    <span>Notifications</span>
                                    <div onClick={(e) =>{ e.stopPropagation();
                                    setNotificationsEnabled(!notificationsEnabled);
                                    }}className="pointer">
                                        {notificationsEnabled ? <ToggleOnIcon color="primary"/> : <ToggleOffIcon color="action"/>}
                                    </div>
                                </div>
                                
                                <div className="menu-item pointer" onClick ={() => setSettingsView('theme')}>
                                    <span>Theme</span>
                                    <ChevronRightIcon fontSize="small"/>   
                                </div>
                                
                                <div className="menu-item pointer" onClick={() => setSettingsView('security')}>
                                    <span><LockIcon fontSize="small"/>Security</span>
                                    <ChevronRightIcon fontSize="small"/>
                                </div>
                                </>

                            )}

                            {settingsView === 'theme' && (
                            <div className="sub-menu-container">
                                <div className="menu-header" onClick={() => setSettingsView('main')}>
                                    <ChevronLeftIcon/> <span>Theme</span>
                                </div>

                                <div className= "menu-item pointer" onClick={() =>setTheme('light')}>
                                    <span>Light</span>
                                    {theme === 'light' ? <RadioButtonCheckedIcon color="primary" fontSize="small"/> 
                                    : <RadioButtonUncheckedIcon fontSize="small"/>}
                                </div>

                                <div className="menu-item pointer" onClick={() => setTheme('dark')}>
                                    <span>Dark</span>
                                     {theme === 'dark' ? <RadioButtonCheckedIcon color="primary" fontSize="small"/> 
                                    : <RadioButtonUncheckedIcon fontSize="small"/>}
                                    
                            </div>
                            </div>
                        )}

                                                  
                            {settingsView === 'security' && (
                                <div className="sub-menu-container">
                                    <div className="menu-header" onClick={() => setSettingsView('main')}>
                                        <ChevronLeftIcon/> <span>Security</span>
                                    </div>
                                    <form className="security-form" onSubmit={handlePasswordUpdate}>
                                        <div className="input-group">
                                            <input type ="password"
                                            className="form-control"
                                            placeholder="Old password"
                                            value={passwordData.oldPassword}
                                            onChange={(e) => 
                                                setPasswordData({...passwordData, oldPassword: e.target.value})
                                            }
                                       />
                                       </div>
                                       
                                      <div className="input-group">
                                           <input type ="password"
                                           className="form-control"
                                           placeholder="New password"
                                           value={passwordData.newPassword}
                                           onChange={(e) => 
                                            setPasswordData({...passwordData, newPassword:e.target.value})
                                        }
                                      />
                                      </div>

                                      <div className="input-group">
                                           <input type ="password"
                                           className="form-control"
                                           placeholder="Confirm password"
                                           value ={passwordData.confirmPassword}
                                           onChange={(e) => 
                                            setPasswordData({...passwordData,confirmPassword:e.target.value})
                                        }
                                     />
                                     </div>
                                     
                                    <button type ="submit" className="update-btn">Update password</button>
                                          
                                    
                                    
                                </form>
                                </div>
                                
                            )}
                            
                            </div>
                    )}

                    <span 
                        className="nav-icon"
                        onClick={(e) => {
                            e.stopPropagation();
                            setShowNotifications(prev => !prev);
                            setShowSettings(false);
                            setShowProfileMenu(false);
                        }}
                    >
                        <NotificationsIcon/>
                    </span>

                    
                    {showNotifications && (
                        <div className="notif-dropdown"onClick={(e)=> e.stopPropagation()}>
                            <div className="dropdown-header">

                                <span> Notifications</span>
                                {notifications.length> 0 && (
                                    <button className="clear-btn"
                                    onClick={() => setNotifications([])}
                                    >
                                        Clear All
                                    </button>

                                )}
                                
                            </div>

                            <div className="notif-list">
                                {notifications.length > 0 ? (
                                    notifications.map((n) => (
                                        <div key={n.id}
                                        className="notif-item pointer"
                                        onClick={() => {
                                            navigate(n.page);
                                            setShowNotifications(false);
                                        }}
                                        >
                                            <p>{n.text}</p>
                                            <ChevronRightIcon fontSize="small"/>
                                        </div>
                                    ))

                                ) : (

                                    <div className="empty-notif"> No new notifications</div>
                                )}
                            </div>
                            </div>
                    
                    )}

                    
                    <div 
                        className="profile-trigger"
                        onClick={(e) => {
                            e.stopPropagation();
                            setShowProfileMenu(prev => !prev);
                            setShowSettings(false);
                            setShowNotifications(false);
                        }}
                    >
                        <div className="avatar-circle">
                            <AccountCircleIcon/>
                        </div>

                        {showProfileMenu && (
                            <div className="Profile-dropdown">
                                <ul>
                                    <li>
                                        <AccountCircleIcon/>
                                        Profile
                                    </li>

                                    <li onClick={() => {
                                        onLogout();
                                        navigate("/login");
                                    }}
                                    className="logout-item">
                                        <LogoutIcon/>
                                        Logout
                                    </li>
                                </ul>
                            </div>
                        )}
                    </div>

                </div>
            </nav>

            
            <div className="app-body">

                <aside className={`sidebar-container ${isCollapsed ? 'collapsed' : ''}`}>
                    <ul className="menu-list">

                        <li 
                            className=""
                            onClick={() => navigate('/')}
                        >
                            <DashboardIcon/>
                            {!isCollapsed && <span>Dashboard</span>}
                        </li>

                        {(user.role === 'Member' || user.role === 'Manager') && (
                            <li onClick={() => navigate('/entries')}>
                                <AccessTimeIcon/>
                                {!isCollapsed && <span>Timesheet</span>}
                            </li>
                        )}
        

                        {(user.role === 'Admin' || user.role === 'Manager') && (
                            <>
                            {user.role === 'Admin' && (
                                <li onClick={() => navigate('/users')}>
                                    <GroupAddIcon/>
                                    {!isCollapsed && <span>User Provisioning</span>}
                                </li>
                                )}

                                <li onClick={() => navigate('/projects')}>
                                    <FolderIcon/>
                                    {!isCollapsed && <span>Projects</span>}
                                </li>

                                <li onClick={() => navigate('/approvals')}>
                                    <AssignmentTurnedInIcon/>
                                    {!isCollapsed && <span>Approvals</span>}
                                </li>

                                <li onClick={() => navigate('/reports')}>
                                    <BarChartIcon/>
                                    {!isCollapsed && <span>Reports</span>}
                                </li>
                            </>
                        )}

                    </ul>
                </aside>

                <main className="main-content">
                    {children}
                </main>

            </div>
        </div>
    );
};

export default Layout;