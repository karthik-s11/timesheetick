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
  const [employeeTotals, setEmployeeTotals] = useState([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('summary');
  const [teamSort, setTeamSort] = useState('recent');
  const [employeeSort, setEmployeeSort] = useState('active');
  const [dateRange, setDateRange] = useState({
    start_date: new Date(new Date().getFullYear(), new Date().getMonth(), 1).toISOString().split('T')[0],
    end_date: new Date().toISOString().split('T')[0],
  });
  const [hoveredNote, setHoveredNote] = useState(null);
  const [blurbPos, setBlurbPos] = useState({ x: 0, y: 0 });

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

        // Aggregate employee totals
        const empMap = {};
        allEntries.forEach(entry => {
          if (!empMap[entry.user_name]) {
            empMap[entry.user_name] = { name: entry.user_name, total: 0, projects: new Set() };
          }
          empMap[entry.user_name].total += entry.hours;
          empMap[entry.user_name].projects.add(entry.project_name);
        });
        setEmployeeTotals(Object.values(empMap).sort((a, b) => b.total - a.total));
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
        {(isAdmin() || isManager()) && (
          <button
            onClick={() => setActiveTab('employees')}
            className={`tab-item ${activeTab === 'employees' ? 'active' : ''}`}
          >
            <Users size={16} />
            Team Member Summary
          </button>
        )}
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
                        <td><span className="font-bold">{parseFloat(project.total_hours).toFixed(1)}h</span></td>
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
            <div className="card-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <h3 className="card-title">
                {isAdmin() || isManager() ? 'Detailed Team Activity' : 'My Detailed Activity'}
              </h3>
              <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
                <span className="text-xs text-secondary font-medium">Sort By:</span>
                <select 
                  className="form-input" 
                  style={{ padding: '4px 8px', fontSize: '13px', width: 'auto' }}
                  value={teamSort}
                  onChange={(e) => setTeamSort(e.target.value)}
                >
                  <option value="recent">Most Recent</option>
                  <option value="alphabetical">Alphabetical (A-Z)</option>
                  <option value="hours">Hours (High to Low)</option>
                </select>
              </div>
            </div>
            <div className="table-container">
              <table className="table">
                <thead>
                  <tr>
                    {(isAdmin() || isManager()) && <th>Employee</th>}
                    <th>Project / Activity</th>
                    <th>Date</th>
                    <th className="text-center">Hours</th>
                    <th>Status</th>
                    <th>Notes</th>
                    <th className="text-right">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {teamEntries.length > 0 ? (
                    [...teamEntries].sort((a, b) => {
                      if (teamSort === 'alphabetical') {
                        const nameA = a.user_name || '';
                        const nameB = b.user_name || '';
                        return nameA.localeCompare(nameB);
                      }
                      if (teamSort === 'hours') {
                        return b.hours - a.hours;
                      }
                      return b.id - a.id;
                    }).map((entry) => (
                      <tr key={entry.id}>
                        {(isAdmin() || isManager()) && (
                          <td className="font-medium text-slate-900">{entry.user_name}</td>
                        )}
                        <td>
                          <div className="font-medium">{entry.project_name}</div>
                          {entry.activity_type && (
                            <div className="text-[10px] text-slate-400 uppercase tracking-wider">{entry.activity_type.replace('_', ' ')}</div>
                          )}
                        </td>
                        <td className="whitespace-nowrap text-slate-600">
                          {new Date(entry.work_date).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })}
                        </td>
                        <td className="text-center font-bold text-slate-700">{parseFloat(entry.hours).toFixed(1)}h</td>
                        <td>
                          <div className="flex flex-col gap-1">
                            <span className={`status-label ${entry.status.toLowerCase()}`}>
                              {entry.status}
                            </span>
                            {entry.approved_by_name && (
                              <span className="text-[10px] text-slate-500 italic">
                                by {entry.approved_by_name}
                              </span>
                            )}
                          </div>
                        </td>
                        <td 
                          style={{ maxWidth: '300px', position: 'relative' }}
                          onMouseEnter={(e) => {
                            if (entry.notes) {
                              setHoveredNote(entry.id);
                              setBlurbPos({ x: e.clientX, y: e.clientY });
                            }
                          }}
                          onMouseLeave={() => setHoveredNote(null)}
                        >
                          <div className="text-sm text-slate-600 leading-relaxed truncate" style={{ maxWidth: '250px' }}>
                            {entry.notes || <span className="text-slate-300 italic">No notes</span>}
                          </div>
                          {hoveredNote === entry.id && entry.notes && (
                            <div 
                              style={{ 
                                position: 'fixed', 
                                left: blurbPos.x + 10, 
                                top: blurbPos.y + 10, 
                                background: 'white', 
                                border: '1px solid var(--border)', 
                                borderRadius: '8px', 
                                boxShadow: 'var(--shadow-lg)', 
                                padding: '12px', 
                                zIndex: 9999, 
                                maxWidth: '350px',
                                fontSize: '13px',
                                color: 'var(--text-primary)',
                                pointerEvents: 'none',
                                whiteSpace: 'pre-wrap',
                                wordBreak: 'break-word'
                              }}
                            >
                              <div style={{ fontSize: '10px', fontWeight: 700, color: 'var(--text-secondary)', marginBottom: '6px', textTransform: 'uppercase' }}>Full Activity Notes</div>
                              {entry.notes}
                            </div>
                          )}
                          {entry.status === 'REJECTED' && entry.rejection_reason && (
                            <div className="mt-2 p-2 bg-red-50 border-l-2 border-red-400 rounded-r shadow-sm">
                              <p className="text-[10px] text-red-600 font-bold uppercase tracking-tight">Rejection Reason:</p>
                              <p className="text-xs text-red-800">{entry.rejection_reason}</p>
                            </div>
                          )}
                        </td>
                        <td className="text-right">
                          {entry.status === 'REJECTED' && entry.user_id === useAuthStore.getState().user?.id && (
                            <button 
                              className="btn btn-sm btn-primary"
                              onClick={() => navigate(`/timesheets?date=${entry.work_date}`)}
                              style={{ fontSize: '11px', padding: '4px 10px' }}
                            >
                              Fix & Resubmit
                            </button>
                          )}
                        </td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td colSpan={(isAdmin() || isManager()) ? 7 : 6} className="text-center py-8 text-secondary">
                        No activity found for this period.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}
        {activeTab === 'employees' && (
          <div className="card report-section">
            <div className="card-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <h3 className="card-title">Team Member Performance Summary</h3>
              <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
                <span className="text-xs text-secondary font-medium">Sort By:</span>
                <select 
                  className="form-input" 
                  style={{ padding: '4px 8px', fontSize: '13px', width: 'auto' }}
                  value={employeeSort}
                  onChange={(e) => setEmployeeSort(e.target.value)}
                >
                  <option value="active">Most Active (Hours)</option>
                  <option value="alphabetical">Alphabetical (A-Z)</option>
                </select>
              </div>
            </div>
            <div className="table-container">
              <table className="table">
                <thead>
                  <tr>
                    <th>Employee</th>
                    <th>Projects Involved</th>
                    <th className="text-right">Total Hours</th>
                  </tr>
                </thead>
                <tbody>
                  {employeeTotals.length > 0 ? (
                    [...employeeTotals].sort((a, b) => {
                      if (employeeSort === 'alphabetical') return a.name.localeCompare(b.name);
                      return b.total - a.total;
                    }).map((emp, idx) => (
                      <tr key={idx}>
                        <td><b>{emp.name}</b></td>
                        <td>
                          <div className="flex flex-wrap gap-1">
                            {Array.from(emp.projects).map((p, pidx) => (
                              <span key={pidx} className="text-xs px-2 py-0.5 bg-slate-100 rounded-full border border-slate-200">
                                {p}
                              </span>
                            ))}
                          </div>
                        </td>
                        <td className="text-right font-bold text-lg text-primary">{emp.total.toFixed(1)}h</td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td colSpan="3" className="text-center py-8 text-secondary">
                        No team data found for this period.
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
