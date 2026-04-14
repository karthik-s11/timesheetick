import React from 'react';

const Sidebar = ({ user, activePage, setActivePage, onLogout }) => {
    return (
        <aside className="sidebar">
            <div className="sidebar-brand">
                <h2>Tickmarks</h2>
            </div>
            
            <nav className="sidebar-nav">
                <button 
                    className={activePage === 'dashboard' ? 'active' : ''} 
                    onClick={() => setActivePage('dashboard')}
                >
                    Dashboard
                </button>

                {user.role !== 'Admin' &&(
                    <button 
                    className={activePage === 'entries' ? 'active' : ''} 
                    onClick={() => setActivePage('entries')}
                >
                    Timesheets
                </button>
                    
                )}
                
                {(user.role === 'Admin' || user.role === 'Manager') && (
                    <button 
                        className={activePage === 'approvals' ? 'active' : ''} 
                        onClick={() => setActivePage('approvals')}
                    >
                         Approvals
                    </button>
                )}

                {(user.role === 'Admin' || user.role === 'Manager') && (
                        <button 
                            className={activePage === 'projects' ? 'active' : ''} 
                            onClick={() => setActivePage('projects')}
                        >
                            Projects
                        </button>
                    )
                }

                {(user.role === 'Admin' || user.role === 'Manager') && (
                    <button
                       className ={activePage === 'reports'? 'active' : ''}
                       onClick={() => setActivePage('reports')} 
                    >
                        Reports
                    </button>

                )}

                {(user.role === 'Admin' || user.role === 'Manager') && (
                    <button 
                        className={activePage === 'provisioning' ? 'active' : ''} 
                        onClick={() => setActivePage('provisioning')}
                    >
                         User Provisioning
                    </button>
                )}
            </nav>

            
        </aside>
    );
};

export default Sidebar;