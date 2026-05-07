import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { reportsAPI } from '../services/api';
import useAuthStore from '../stores/authStore';
import {
  BarChart3,
  PieChart,
  TrendingUp,
  Calendar,
  Download,
  Users,
  List,
} from 'lucide-react';

const Reports = () => {
  const navigate = useNavigate();
  const { isAdmin, isManager } = useAuthStore();
  const [reportData, setReportData] = useState([]);
  const [areaData, setAreaData] = useState([]);
  const [teamEntries, setTeamEntries] = useState([]); // Initialized as empty array to prevent .map crashes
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
        reportsAPI.getDaily(dateRange) // Always fetch daily for all roles (backend filters data)
      ];

      const results = await Promise.all(requests);
      setReportData(results[0]?.data?.data || null);
      setAreaData(results[1]?.data?.data || null);

      if (results[2]) {
        let allEntries = [];
        const dailySummary = results[2]?.data?.data?.daily_summary || [];
        dailySummary.forEach(day => {
          if (day.entries) {
            const entriesWithDate = day.entries.map(e => ({ ...e, work_date: day.date }));
            allEntries = [...allEntries, ...entriesWithDate];
          }
        });
        
        // Sort by id descending (proxy for newest first)
        allEntries.sort((a, b) => b.id - a.id);
        setTeamEntries(allEntries);
      }
    } catch (error) {
      console.error('Error fetching reports:', error);
      setTeamEntries([]);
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
    <div className="page-wrapper">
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

      <div className="page-content">

      <div className="tab-group">
        <button
          onClick={() => setActiveTab('summary')}
          className={`tab-item ${activeTab === 'summary' ? 'active' : ''}`}
        >
          <TrendingUp size={16} />
          Summary Analytics
        </button>
        <button
          onClick={() => setActiveTab('team')}
          className={`tab-item ${activeTab === 'team' ? 'active' : ''}`}
        >
          <List size={16} />
          {isAdmin() || isManager() ? 'Detailed Team Activity' : 'My Detailed Activity'}
        </button>
      </div>

      <div className="page-content">
        {activeTab === 'summary' && (
          <div className="reports-tab-content">
            <div className="stats-grid">
              <div className="stat-card">
                <div className="stat-icon-wrapper primary">
                  <TrendingUp size={24} />
                </div>
                <div className="stat-info">
                  <span className="stat-label">Total Hours Logged</span>
                  <h3 className="stat-value">{reportData?.total_hours || 0}h</h3>
                </div>
              </div>
              <div className="stat-card">
                <div className="stat-icon-wrapper secondary">
                  <BarChart3 size={24} />
                </div>
                <div className="stat-info">
                  <span className="stat-label">Active Projects</span>
                  <h3 className="stat-value">{reportData?.total_projects || 0}</h3>
                </div>
              </div>
              <div className="stat-card">
                <div className="stat-icon-wrapper info">
                  <PieChart size={24} />
                </div>
                <div className="stat-info">
                  <span className="stat-label">Reporting Areas</span>
                  <h3 className="stat-value">{areaData?.length || 0}</h3>
                </div>
              </div>
            </div>

            <div className="card report-section">
              <div className="card-header">
                <h3 className="card-title">Project Participation</h3>
              </div>
              <div className="table-container">
                <table className="table">
                  <thead>
                    <tr>
                      <th>Project</th>
                      <th>Client</th>
                      <th>Total Hours</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(reportData?.project_summary || []).map((project) => (
                      <tr key={project.project_id}>
                        <td><b>{project.project_name}</b></td>
                        <td>{project.client}</td>
                        <td><span className="font-bold">{project.total_hours}h</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {activeTab === 'team' && (
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">
                {isAdmin() || isManager() ? 'Detailed Team Activity' : 'My Detailed Activity'}
              </h3>
            </div>
            <div className="table-container">
              <table className="table">
                <thead>
                  <tr>
                    {(isAdmin() || isManager()) && <th>Employee</th>}
                    <th>Project</th>
                    <th>Date</th>
                    <th>Status</th>
                    <th>Actioned By</th>
                    <th>Notes</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {teamEntries.length > 0 ? (
                    teamEntries.map((entry) => (
                      <tr key={entry.id}>
                        {(isAdmin || isManager) && <td>{entry.user_name}</td>}
                        <td>{entry.project_name}</td>
                        <td>{new Date(entry.work_date).toLocaleDateString()}</td>
                        <td><span className="font-medium">{entry.hours}h</span></td>
                        <td>
                          <span className={`status-label ${entry.status.toLowerCase()}`}>
                            {entry.status}
                          </span>
                        </td>
                        <td>
                          {entry.approved_by_name ? (
                            <span className="text-xs font-medium px-2 py-1 bg-slate-100 rounded border border-slate-200">
                              {entry.approved_by_name}
                            </span>
                          ) : (
                            <span className="text-xs text-secondary italic">Pending</span>
                          )}
                        </td>
                        <td style={{ maxWidth: '200px' }}>
                          <div className="text-xs text-secondary italic" style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={entry.notes}>
                            {entry.notes || '-'}
                          </div>
                          {entry.status === 'REJECTED' && entry.rejection_reason && (
                            <div style={{ marginTop: '4px', padding: '4px 8px', background: '#fff5f5', borderLeft: '2px solid #feb2b2', borderRadius: '2px' }}>
                              <p style={{ fontSize: '10px', color: '#c53030', margin: 0, fontWeight: 600 }}>Reason:</p>
                              <p style={{ fontSize: '11px', color: '#742a2a', margin: 0 }}>{entry.rejection_reason}</p>
                            </div>
                          )}
                        </td>
                        <td>
                          {entry.status === 'REJECTED' && (
                            <button 
                              className="btn btn-sm btn-primary"
                              onClick={() => navigate(`/timesheets?date=${entry.work_date}`)}
                              style={{ fontSize: '11px', padding: '4px 8px' }}
                            >
                              Fix Entry
                            </button>
                          )}
                        </td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td colSpan={(isAdmin() || isManager()) ? 8 : 7} className="text-center py-8 text-secondary">
                        No activity found for this period.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
    </div>
  );
};

const Clock = ({ size }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <circle cx="12" cy="12" r="10" />
    <polyline points="12 6 12 12 16 14" />
  </svg>
);

export default Reports;
