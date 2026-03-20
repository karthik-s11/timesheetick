import React, { useState, useEffect } from 'react';
import { reportsAPI } from '../services/api';
import useAuthStore from '../stores/authStore';
import {
  BarChart3,
  PieChart,
  TrendingUp,
  Calendar,
  Download,
  Users,
} from 'lucide-react';

const Reports = () => { 
  const entries = Array.isArray(teamEntries) ? teamEntries : (teamEntries?.data || []);
  const { isAdmin, isManager } = useAuthStore();
  const [reportData, setReportData] = useState(null);
  const [areaData, setAreaData] = useState(null);
  const [teamEntries, setTeamEntries] = useState(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('summary');
  const [dateRange, setDateRange] = useState({
    start_date: new Date(new Date().getFullYear(), new Date().getMonth(), 1).toISOString().split('T')[0],
    end_date: new Date().toISOString().split('T')[0],
  });

  useEffect(() => {
    fetchReports();
  }, [dateRange]);

  const fetchReports = async () => {
    setLoading(true);
    try {
      const requests = [
        reportsAPI.getSummary(dateRange),
        reportsAPI.getByReportingArea(dateRange),
      ];
      
      // Managers can also see daily entries for their team
      if (isManager) {
        requests.push(reportsAPI.getDaily(dateRange));
      }
      
      const results = await Promise.all(requests);
      setReportData(results[0].data.data);
      setAreaData(results[1].data.data);
      if (isManager && results[2]) {
        setTeamEntries(results[2].data.data);
      }
    } catch (error) {
      console.error('Error fetching reports:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleDateChange = (field, value) => {
    setDateRange({ ...dateRange, [field]: value });
  };

  const exportToCSV = () => {
    if (!reportData) return;
    
    let csv = 'Project,Client,Reporting Area,Total Hours\n';
    reportData.project_summary.forEach(project => {
      csv += `"${project.project_name}","${project.client}","${project.reporting_area || 'N/A'}",${project.total_hours}\n`;
    });
    
    const blob = new Blob([csv], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `time-report-${dateRange.start_date}-to-${dateRange.end_date}.csv`;
    a.click();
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
          <h2>Reports</h2>
          <p>View time tracking analytics and summaries</p>
        </div>
        <div className="header-actions">
          <div className="flex gap-2">
            <input
              type="date"
              className="form-input"
              style={{ width: 'auto' }}
              value={dateRange.start_date}
              onChange={(e) => handleDateChange('start_date', e.target.value)}
            />
            <span className="text-secondary" style={{ alignSelf: 'center' }}>to</span>
            <input
              type="date"
              className="form-input"
              style={{ width: 'auto' }}
              value={dateRange.end_date}
              onChange={(e) => handleDateChange('end_date', e.target.value)}
            />
          </div>
          <button className="btn btn-secondary" onClick={exportToCSV}>
            <Download size={18} />
            Export CSV
          </button>
        </div>
      </header>

      {/* Tabs for Managers */}
      {isManager && (
        <div style={{ borderBottom: '1px solid var(--border)', marginBottom: '24px' }}>
          <div className="page-content" style={{ display: 'flex', gap: '24px', borderBottom: 'none', paddingBottom: '0' }}>
            <button
              onClick={() => setActiveTab('summary')}
              style={{
                padding: '12px 0',
                border: 'none',
                background: 'none',
                cursor: 'pointer',
                borderBottom: activeTab === 'summary' ? '2px solid var(--primary)' : 'none',
                color: activeTab === 'summary' ? 'var(--primary)' : 'var(--text-secondary)',
                fontWeight: activeTab === 'summary' ? '600' : '500',
                fontSize: '14px',
              }}
            >
              Analytics
            </button>
            <button
              onClick={() => setActiveTab('team')}
              style={{
                padding: '12px 0',
                border: 'none',
                background: 'none',
                cursor: 'pointer',
                borderBottom: activeTab === 'team' ? '2px solid var(--primary)' : 'none',
                color: activeTab === 'team' ? 'var(--primary)' : 'var(--text-secondary)',
                fontWeight: activeTab === 'team' ? '600' : '500',
                fontSize: '14px',
              }}
            >
              <Users size={16} style={{ display: 'inline', marginRight: '6px', verticalAlign: 'middle' }} />
              Team Time Entries
            </button>
          </div>
        </div>
      )}

      <div className="page-content">
        {/* Summary Tab */}
        {activeTab === 'summary' && (
        <>
        {/* Summary Cards */}
        <div className="stats-grid">
          <div className="stat-card">
            <div className="stat-card-header">
              <div className="stat-icon teal">
                <Clock size={24} />
              </div>
            </div>
            <div className="stat-value">{reportData?.total_hours?.toFixed(1) || 0}h</div>
            <div className="stat-label">Total Hours</div>
          </div>
          <div className="stat-card">
            <div className="stat-card-header">
              <div className="stat-icon blue">
                <PieChart size={24} />
              </div>
            </div>
            <div className="stat-value">{reportData?.total_projects || 0}</div>
            <div className="stat-label">Projects Tracked</div>
          </div>
          <div className="stat-card">
            <div className="stat-card-header">
              <div className="stat-icon green">
                <TrendingUp size={24} />
              </div>
            </div>
            <div className="stat-value">
              {reportData?.project_summary?.length > 0
                ? (reportData.total_hours / reportData.total_projects).toFixed(1)
                : 0}h
            </div>
            <div className="stat-label">Avg Hours/Project</div>
          </div>
        </div>

        {/* By Reporting Area */}
        {areaData && areaData.length > 0 && (
          <div className="card" style={{ marginBottom: '24px' }}>
            <div className="card-header">
              <h3 className="card-title">Hours by Reporting Area</h3>
            </div>
            <div className="card-body">
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '16px' }}>
                {areaData.map((area, index) => {
                  const colors = ['var(--primary)', 'var(--secondary)', 'var(--success)', 'var(--warning)', 'var(--error)'];
                  const color = colors[index % colors.length];
                  const percentage = reportData?.total_hours
                    ? ((area.total_hours / reportData.total_hours) * 100).toFixed(1)
                    : 0;
                  
                  return (
                    <div
                      key={area.reporting_area}
                      style={{
                        padding: '20px',
                        borderRadius: '12px',
                        background: `${color}10`,
                        borderLeft: `4px solid ${color}`,
                      }}
                    >
                      <div className="text-sm text-secondary mb-1">{area.reporting_area}</div>
                      <div className="font-bold" style={{ fontSize: '24px', color }}>
                        {area.total_hours.toFixed(1)}h
                      </div>
                      <div className="text-xs text-muted">{percentage}% of total</div>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        )}

        {/* Project Summary Table */}
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Project Summary</h3>
          </div>
          <div className="table-container">
            <table className="table">
              <thead>
                <tr>
                  <th>Project</th>
                  <th>Client</th>
                  <th>Reporting Area</th>
                  <th>Total Hours</th>
                  <th>Team Members</th>
                </tr>
              </thead>
              <tbody>
                {reportData?.project_summary?.map((project) => (
                  <tr key={project.project_id}>
                    <td className="font-medium">{project.project_name}</td>
                    <td>{project.client}</td>
                    <td>{project.reporting_area || '-'}</td>
                    <td>
                      <span style={{ fontWeight: 600, color: 'var(--primary)' }}>
                        {project.total_hours.toFixed(1)}h
                      </span>
                    </td>
                    <td>
                      <div className="flex items-center gap-1">
                        {(isAdmin || isManager) ? (
                          // Show names for admin and managers
                          <>
                            {project.user_hours?.slice(0, 3).map((user, i) => (
                              <div
                                key={i}
                                className="avatar avatar-sm"
                                style={{
                                  marginLeft: i > 0 ? '-8px' : '0',
                                  border: '2px solid white',
                                  fontSize: '10px',
                                }}
                                title={user.user_name}
                              >
                                {user.user_name.split(' ').map(n => n[0]).join('')}
                              </div>
                            ))}
                            {project.user_hours?.length > 3 && (
                              <span className="text-xs text-muted">
                                +{project.user_hours.length - 3} more
                              </span>
                            )}
                          </>
                        ) : (
                          // Show only count for employees
                          <span className="text-sm text-muted">
                            {project.user_hours?.length || 0} member{project.user_hours?.length !== 1 ? 's' : ''}
                          </span>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        </>
        )}

        {/* Team Time Entries Tab */}
        {activeTab === 'team' && isManager && teamEntries && (
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Team Time Entries</h3>
            <p className="text-xs text-secondary">{teamEntries.length} entries recorded</p>
          </div>
          <div className="table-container">
            <table className="table">
              <thead>
                <tr>
                  <th>Employee</th>
                  <th>Project</th>
                  <th>Date</th>
                  <th>Hours</th>
                  <th>Reporting Area</th>
                  <th>Notes</th>
                </tr>
              </thead>
              <tbody>
                {(teamEntries || []).map((entry) => (
                  <tr key={entry.id}>
                    <td className="font-medium">{entry.user_name}</td>
                    <td>{entry.project_name}</td>
                    <td>{new Date(entry.entry_date).toLocaleDateString()}</td>
                    <td><span style={{ fontWeight: 600, color: 'var(--primary)' }}>{entry.hours}h</span></td>
                    <td className="text-secondary">{entry.reporting_area || '-'}</td>
                    <td className="text-secondary text-xs">{entry.notes || '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        )}
      </div>
    </div>
  );
};

// Add Clock import at the top
const Clock = ({ size }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <circle cx="12" cy="12" r="10" />
    <polyline points="12 6 12 12 16 14" />
  </svg>
);

export default Reports;








