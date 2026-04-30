import { useNavigate } from "react-router-dom";
import React, { useEffect, useState } from "react";

import { getTimeEntries, getPendingEntries } from "../service/api/timeEntry";
import { getProjects } from "../service/api/project";

const Dashboard = ({ user }) => {

    const navigate = useNavigate();

    const isAdmin = user?.role === 'Admin';
    const isManager = user?.role === 'Manager';
    const isEmployee = user?.role === "Employee";

    const [totalHours, setTotalHours] = useState(0);
    const [pendingCount, setPendingCount] = useState(0);
    const [projectCount, setProjectCount] = useState(0);

    useEffect(() => {
        fetchDashboardData();
    }, []);

    const fetchDashboardData = async () => {
        try {

            
            const entries = await getTimeEntries();

            let hours = 0;

            if (isAdmin) {
                hours = entries.reduce((sum, e) => sum + e.hours, 0);
            } else if (isManager) {
               
                hours = entries.reduce((sum, e) => sum + e.hours, 0);
            } else {
                
                hours = entries
                    .filter(e => e.user_id === user.id)
                    .reduce((sum, e) => sum + e.hours, 0);
            }

            setTotalHours(hours);

            
            if (!isEmployee) {
                const pending = await getPendingEntries();
                setPendingCount(pending.length);
            }

            const projects = await getProjects();
            setProjectCount(projects.length);

        } catch (err) {
            console.error("Dashboard error:", err);
        }
    };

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
                    <div className="card-val">{totalHours}</div>
                    <div className="card-label">
                        {isAdmin
                            ? "Total Org Hours"
                            : isManager
                                ? "Team Hours"
                                : "My Hours"}
                    </div>
                </div>

               
                <div
                    className="stat-card"
                    onClick={() => {
                        if (!isEmployee) navigate('approvals');
                    }}
                >
                    <div className="card-val">{pendingCount}</div>
                    <div className="card-label">Pending Approvals</div>
                </div>

               
                <div className="stat-card">
                    <div className="card-val">{projectCount}</div>
                    <div className="card-label">Active Projects</div>
                </div>

            </div>

            {(isAdmin || isManager) && (
                <div className="quick-actions-section">
                    <h3>Quick Actions</h3>

                    <div className="action-buttons">

                        {isAdmin && (
                            <button
                                className="btn-action-teal"
                                onClick={() => navigate('provisioning')}
                            >
                                Manage Users
                            </button>
                        )}

                        <button
                            className="btn-action-teal"
                            onClick={() => navigate('approvals')}
                        >
                            Review Approvals
                        </button>

                        <button
                            className="btn-action-white"
                            onClick={() => navigate('projects')}
                        >
                            Manage Projects
                        </button>

                    </div>
                </div>
            )}

        </div>
    );
};

export default Dashboard;