import React from "react";

const Dashboard = ({ user, setActivePage }) => {
    const isAdmin = user?.role === 'Admin';
    const isManager = user?.role === 'Manager';
    const isEmployee =user?.role === "Employee";

    return (
        <div className="main-content">
            <header className="page-header">
                <h2>Dashboard</h2>
                <p className="subtitle">
                    Overview of system activity and performance
                </p>
            </header>   

            <div className="stats-grid">
                <div className="stat-card">
                    <div className="card-val">{isAdmin ? "450" : "24.5"}</div>
                    <div className="card-label">{isAdmin ? "Total Org Hours" : isManager ? "Team Hours" : "My Hours"}</div>
                </div>
                
                <div className="stat-card" onClick ={() => {
                    if (!isEmployee) {
                        setActivePage('approvals')
                    }
                }}
                >
                    <div className="card-val">12</div>
                    <div className="card-label">Pending Approvals</div>
                </div>

                <div className="stat-card">
                    <div className="card-val">8</div>
                    <div className="card-label">Active Projects</div>
                </div>
            </div>

             
            {(isAdmin || isManager) && (
                <div className="quick-actions-section">
                    <h3>Quick Actions</h3>
                    <div className="action-buttons">
                        {isAdmin && (
                            <button className ="btn-action-teal"onClick={() => setActivePage('provisioning')}>
                                Manage Users
                            </button>
                        )}
                        <button className="btn-action-teal" onClick={() => setActivePage('approvals')}>
                             Review Approvals
                        </button>
                        <button className="btn-action-white" onClick={() => setActivePage('projects')}>
                             Manage Projects
                        </button>
                    </div>
                </div>
            )}
        </div>
    );
};

export default Dashboard;