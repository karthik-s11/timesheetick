import React from 'react';
import FileDownloadIcon from '@mui/icons-material/FileDownload';

const Reports = ({ user }) => {
    
    const isLeadership = user?.role === 'Admin' || user?.role === 'Manager';

    
    const reportData = [
        { id: 1, project: 'Oracle Fusion Cloud', employee: 'Chandu', hours: 8, date: '2026-03-20', status: 'Completed' },
        { id: 2, project: 'NetSuite ERP Finance', employee: 'John Doe', hours: 10, date: '2026-03-18', status: 'Archived' },
        { id: 3, project: 'Infor ERP Modules', employee: 'vandana', hours: 8, date: '2026-03-15', status: 'Completed' },
        { id: 4, project: 'Workday HCM', employee: 'Jane Smith', hours: 12, date: '2026-03-10', status: 'Active' },
    ];

   
    const filteredData = isLeadership 
        ? reportData 
        : reportData.filter(item => item.employee === user?.name);

    const handleExportCSV = () => {
        const headers = isLeadership
            ? ["Project","Employee","Hours","Date","Status"]
            : ["Project","Hours","Date","Status"]; 
    
    const rows = filteredData.map(item => {
        return isLeadership
            ? [item.project,item.employee,item.hours,item.date,item.status]
            : [item.project, item.hours,item.date,item.status];
    });

    const csvContent =[
        headers.join(","),
        ...rows.map(row => row.join(","))
    ].join("\n");

    const blob = new Blob([csvContent],{type: 'text/csv;charset=utf-8;'});
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.setAttribute("href",url);
    link.setAttribute("download", `Tickmarks_Reports_${new Date().toISOString().split('T')[0]}.csv`);
    link.style.visibility='hidden';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
};


    return (
        <div className="main-content">
            <header className="page-header">
                <div className="header-row">
                    <div>
                    <h2>{isLeadership ? "Enterprise Intelligence" : "My Project History"}</h2>
                    <p className="subtitle">Standardized summary of completed project hours</p>
                   </div>
                   
                   <div className="header-action">
                    <button className="btn-primary" onClick={handleExportCSV}>
                        <FileDownloadIcon fontSize="small"/>
                        Export CSV
                    </button>
                    </div>

                </div>
            </header>

            {/* Quick Stats Grid */}
            <div className="stats-grid">
                <div className="stat-card">
                    <div className="card-val">
                        {filteredData.reduce((acc, curr) => acc + curr.hours, 0)}
                    </div>
                    <div className="card-label">Total Reported Hours</div>
                </div>
                
                <div className="stat-card">
                    <div className="card-val">{filteredData.length}</div>
                    <div className="card-label">Projects Logged</div>
                </div>
            </div>

            {/* Main Reports Table */}
            <div className="recent-activity">
                <table className="enterprise-table">
                    <thead>
                        <tr>
                            <th>Project Name</th>
                            {isLeadership && <th>Employee Name</th>}
                            <th>Hours Spent</th>
                            <th>Completion Date</th>
                            <th>Status</th>
                        </tr>
                    </thead>
                    <tbody>
                        {filteredData.map((item) => (
                            <tr key={item.id}>
                                <td><strong>{item.project}</strong></td>
                                {isLeadership && <td>{item.employee}</td>}
                                <td>{item.hours} hrs</td>
                                <td>{item.date}</td>
                                <td>
                                    <span className={
                                        item.status === 'Completed' ? 'badge-approved'
                                        : item.status === 'Active' ? 'badge-pending'
                                        : 'badge-inactive'
                                    }>
                                        {item.status}
                                    </span>
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
        </div>
    );
};


export default Reports;










