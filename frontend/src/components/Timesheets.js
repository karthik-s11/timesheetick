import React, { useState, useEffect } from 'react';
import { timeEntriesAPI, projectsAPI, usersAPI } from '../services/api';
import { ChevronLeft, ChevronRight, Plus, Calendar as CalendarIcon, List, AlertCircle, Edit2, X, Clock, CheckCircle2, User } from 'lucide-react';

const Timesheets = () => {
  const [currentDate, setCurrentDate] = useState(new Date());
  const [entries, setEntries] = useState([]);
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [selectedDate, setSelectedDate] = useState(null);
  const [viewMode, setViewMode] = useState('calendar');
  const [editingEntry, setEditingEntry] = useState(null);
  const [formData, setFormData] = useState({ project_id: '', hours: '', notes: '', user_id: '' });
  const [isAdmin, setIsAdmin] = useState(false);
  const [users, setUsers] = useState([]);

  useEffect(() => { 
    fetchProjects(); 
    const setupAdmin = async () => {
      const userStr = localStorage.getItem('user');
      if (userStr) {
        try {
          const userObj = JSON.parse(userStr);
          const hasAdmin = userObj.roles?.some(r => r.name === 'Admin' || r.value === 'Admin');
          setIsAdmin(hasAdmin);
          if (hasAdmin) {
            const resp = await usersAPI.list({ page: 1, size: 100 });
            setUsers(resp?.data?.data?.users || resp.data?.users || []);
          }
        } catch (e) {
          console.error(e);
        }
      }
    };
    setupAdmin();
  }, []);
  useEffect(() => { fetchEntries(); }, [currentDate]);

  const fetchProjects = async () => {
    try {
      const response = await projectsAPI.list();
      setProjects(response?.data?.data?.projects || []);
    } catch (error) { console.error(error); }
  };

  const fetchEntries = async () => {
    setLoading(true);
    try {
      const year = currentDate.getFullYear();
      const month = currentDate.getMonth();
      const response = await timeEntriesAPI.list({
        start_date: new Date(year, month, 1).toISOString().split('T')[0],
        end_date: new Date(year, month + 1, 0).toISOString().split('T')[0]
      });
      setEntries(response?.data?.data?.entries || []);
    } catch (error) { console.error(error); }
    finally { setLoading(false); }
  };

  const isDateInCurrentWeek = (date) => {
    if (!date) return false;
    const now = new Date();
    const dayOfWeek = now.getDay(); // 0 is Sunday
    const diffToMonday = now.getDate() - dayOfWeek + (dayOfWeek === 0 ? -6 : 1);
    const monday = new Date(now.setDate(diffToMonday));
    monday.setHours(0, 0, 0, 0);

    const sunday = new Date(monday);
    sunday.setDate(monday.getDate() + 6);
    sunday.setHours(23, 59, 59, 999);

    const checkDate = new Date(date);
    return checkDate >= monday && checkDate <= sunday;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    
    if (editingEntry) {
      // Editing existing entry (new hours)
      try {
        // Validate hours
        const hoursValue = parseFloat(formData.hours);
        console.log('Hours validation - formData.hours:', formData.hours, 'parsed:', hoursValue);
        
        if (isNaN(hoursValue)) {
          alert('Please enter valid hours');
          return;
        }
        if (hoursValue < 0 || hoursValue > 24) {
          alert('Hours must be between 0 and 24');
          return;
        }

        const updateData = { 
          hours: hoursValue
        };
        
        // Only send notes if it has a value (not empty string)
        if (formData.notes && formData.notes.trim()) {
          updateData.notes = formData.notes.trim();
        }
        
        console.log('Project comparison - formData.project_id:', formData.project_id, 'type:', typeof formData.project_id, 
                   'editingEntry.project_id:', editingEntry.project_id, 'type:', typeof editingEntry.project_id);
        
        // Only include project_id if it's different from original
        if (formData.project_id && parseInt(formData.project_id) !== editingEntry.project_id) {
          updateData.project_id = parseInt(formData.project_id);
          console.log('Including project_id in update');
        }
        
        console.log('Final update payload:', JSON.stringify(updateData));
        console.log('Updating entry:', editingEntry.id, 'with data:', updateData);
        console.log('Entry details - ID:', editingEntry.id, 'Status:', editingEntry.status, 'User ID:', editingEntry.user_id);
        const response = await timeEntriesAPI.update(editingEntry.id, updateData);
        console.log('Update response:', response);
        setShowModal(false);
        setEditingEntry(null);
        fetchEntries();
        setFormData({ project_id: '', hours: '', notes: '' });
        alert('Entry resubmitted successfully!');
      } catch (error) {
        console.error('Update error full:', error);
        console.error('Error response:', error.response?.data);
        console.error('Error config:', error.config);
        const errorMsg = error.response?.data?.detail || error.response?.data?.message || error.message || "Save failed"; 
        alert(errorMsg);
      }
    } else {
      // Creating new entry
      const existingHours = entries
        .filter(e => e.work_date === selectedDate)
        .reduce((sum, entry) => sum + parseFloat(entry.hours), 0);

      const totalHours = existingHours + parseFloat(formData.hours);
      
      // Allow any entry to be saved; total hours requirement is checked at submission
      if (isNaN(totalHours) || totalHours <= 0) {
        alert("Please enter valid hours.");
        return;
      }

      try {
        const payload = { ...formData, work_date: selectedDate };
        if (!payload.user_id) delete payload.user_id;
        else payload.user_id = parseInt(payload.user_id, 10);
        
        await timeEntriesAPI.create(payload);
        setShowModal(false);
        fetchEntries();
        setFormData({ project_id: '', hours: '', notes: '', user_id: '' });
      } catch (error) { alert("Save failed"); }
    }
  };

  const getDaysInMonth = () => {
    const year = currentDate.getFullYear();
    const month = currentDate.getMonth();
    const firstDay = new Date(year, month, 1).getDay();
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const days = [];
    for (let i = 0; i < firstDay; i++) days.push(null);
    for (let i = 1; i <= daysInMonth; i++) days.push(new Date(year, month, i));
    return days;
  };

  const getDailyTotal = (date) => {
    return entries
      .filter(e => e.work_date === date)
      .reduce((sum, entry) => sum + parseFloat(entry.hours), 0);
  };

  const getProjectsForDate = (date) => {
    return entries.filter(e => e.work_date === date);
  };

  const getRejectedEntriesForDate = (date) => {
    return entries.filter(e => e.work_date === date && e.status === 'REJECTED');
  };

  const handleDateClick = (dateStr) => {
    setSelectedDate(dateStr);
    setEditingEntry(null);
    setFormData({ project_id: '', hours: '', notes: '' });
    setShowModal(true);
  };

  const handleEditRejectedEntry = (entry) => {
    console.log('Loading rejected entry for editing:', entry);
    setEditingEntry(entry);
    setFormData({
      project_id: entry.project_id ? entry.project_id.toString() : '',
      hours: entry.hours ? entry.hours.toString() : '',
      notes: entry.notes || '',
      user_id: ''
    });
    console.log('Form data set to:', {
      project_id: entry.project_id ? entry.project_id.toString() : '',
      hours: entry.hours ? entry.hours.toString() : '',
      notes: entry.notes || '',
      user_id: ''
    });
  };
  return (
    <div className="page-container">
      <header className="header">
        <div className="header-title">
          <h2>Timesheets</h2>
          <p>{currentDate.toLocaleString('default', { month: 'long', year: 'numeric' })}</p>
        </div>
        <div className="header-actions">
          <div className="flex gap-2">
            <button className="btn btn-secondary btn-icon" onClick={() => setCurrentDate(new Date(currentDate.getFullYear(), currentDate.getMonth() - 1, 1))}>
              <ChevronLeft size={20} />
            </button>
            <button className="btn btn-secondary btn-icon" onClick={() => setCurrentDate(new Date(currentDate.getFullYear(), currentDate.getMonth() + 1, 1))}>
              <ChevronRight size={20} />
            </button>
            <button className="btn btn-primary" onClick={() => setCurrentDate(new Date())}>Today</button>
          </div>
        </div>
      </header>

      <div className="page-content">
        <div className="calendar-card">
          <div className="calendar-week-days">
            {['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].map(d => <div key={d} className="week-day">{d}</div>)}
          </div>
          <div className="calendar-grid">
            {getDaysInMonth().map((day, idx) => {
              const dateStr = day?.toISOString().split('T')[0];
              const active = isDateInCurrentWeek(day);
              const dailyTotal = day ? getDailyTotal(dateStr) : 0;
              const hasRejected = day ? getRejectedEntriesForDate(dateStr).length > 0 : false;

              return (
                <div
                  key={idx}
                  className={`calendar-day ${!day ? 'empty' : ''} ${!active && day ? 'disabled' : ''} ${dailyTotal > 0 ? 'has-entries' : ''} ${hasRejected ? 'has-rejected' : ''}`}
                  onClick={() => active && handleDateClick(dateStr)}
                >
                  {day && (
                    <>
                      <div className="day-header">
                        <span className="day-number">{day.getDate()}</span>
                        {active && <Plus className="quick-add-icon" size={14} />}
                      </div>
                      <div className="day-content">
                        {dailyTotal > 0 && (
                          <div className={`total-pill ${dailyTotal >= 8 ? 'complete' : 'incomplete'}`}>
                            {dailyTotal.toFixed(1)}h
                          </div>
                        )}
                        {hasRejected && <div className="rejected-dot" title="Has rejected entries" />}
                      </div>
                    </>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Add Entry Drawer */}
      {showModal && (
        <div className="premium-drawer-overlay" onClick={() => { setShowModal(false); setEditingEntry(null); }}>
          <div className="premium-drawer" onClick={e => e.stopPropagation()}>
            <div className="drawer-header">
              <h3>{editingEntry ? 'Edit Entry' : 'Log Time'}</h3>
              <button 
                className="btn btn-icon" 
                onClick={() => { setShowModal(false); setEditingEntry(null); }}
              >
                <X size={24} />
              </button>
            </div>

            <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
              <div className="drawer-body">
                {/* Visual Summary Card */}
                <div style={{ display: 'flex', background: '#f8fafc', border: '1px solid var(--border)', borderRadius: '12px', padding: '16px', marginBottom: '24px', alignItems: 'center' }}>
                   <div style={{ flex: 1, display: 'flex', alignItems: 'center', gap: '12px' }}>
                      <div style={{ width: '32px', height: '32px', borderRadius: '8px', background: 'rgba(13, 148, 136, 0.1)', color: 'var(--primary)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                        <Clock size={18}/>
                      </div>
                      <div style={{ display: 'flex', flexDirection: 'column' }}>
                         <span style={{ fontSize: '11px', color: 'var(--text-secondary)', textTransform: 'uppercase', fontWeight: 600 }}>Daily Total</span>
                         <span style={{ fontSize: '16px', fontWeight: 700 }}>{getDailyTotal(selectedDate).toFixed(1)}h</span>
                      </div>
                   </div>
                   <div style={{ width: '1px', height: '30px', background: 'var(--border)', margin: '0 20px' }}></div>
                   <div style={{ flex: 1, display: 'flex', alignItems: 'center', gap: '12px' }}>
                      <div style={{ width: '32px', height: '32px', borderRadius: '8px', background: getDailyTotal(selectedDate) >= 8 ? 'rgba(16, 185, 129, 0.1)' : 'rgba(245, 158, 11, 0.1)', color: getDailyTotal(selectedDate) >= 8 ? 'var(--success)' : 'var(--warning)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                        <CheckCircle2 size={18} />
                      </div>
                      <div style={{ display: 'flex', flexDirection: 'column' }}>
                         <span style={{ fontSize: '11px', color: 'var(--text-secondary)', textTransform: 'uppercase', fontWeight: 600 }}>Goal (8h)</span>
                         <span style={{ fontSize: '16px', fontWeight: 700, color: getDailyTotal(selectedDate) >= 8 ? 'var(--success)' : 'var(--warning)' }}>
                           {(getDailyTotal(selectedDate) / 8 * 100).toFixed(0)}%
                         </span>
                      </div>
                   </div>
                </div>

                {/* Rejected Warning */}
                {getRejectedEntriesForDate(selectedDate).length > 0 && !editingEntry && (
                  <div style={{ background: '#fff5f5', border: '1px solid #feb2b2', borderRadius: '12px', padding: '16px', marginBottom: '24px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#c53030', marginBottom: '12px', fontWeight: 600 }}>
                       <AlertCircle size={18} />
                       <span>Action Required: Revisions Needed</span>
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                       {getRejectedEntriesForDate(selectedDate).map(re => (
                         <div key={re.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', background: 'white', padding: '8px 12px', borderRadius: '8px', border: '1px solid #feb2b2' }}>
                            <span style={{ fontSize: '13px', fontWeight: 500 }}>{re.project_name}</span>
                            <button type="button" className="btn btn-sm btn-primary" onClick={() => handleEditRejectedEntry(re)}>Fix Now</button>
                         </div>
                       ))}
                    </div>
                  </div>
                )}

                {editingEntry && (
                  <div style={{ background: 'rgba(14, 165, 233, 0.05)', borderLeft: '4px solid #0ea5e9', padding: '16px', borderRadius: '0 8px 8px 0', marginBottom: '24px' }}>
                    <div style={{ fontSize: '12px', fontWeight: 700, color: '#0369a1', textTransform: 'uppercase', marginBottom: '4px' }}>Rejection Reason:</div>
                    <div style={{ fontSize: '14px', fontStyle: 'italic', color: 'var(--text-primary)' }}>{editingEntry.rejection_reason || 'No specific details provided.'}</div>
                  </div>
                )}

                <div className="drawer-form-sections">
                  {isAdmin && !editingEntry && (
                    <div className="form-group">
                      <label className="form-label">On Behalf Of</label>
                      <select className="form-select" value={formData.user_id} onChange={e => setFormData({ ...formData, user_id: e.target.value })} style={{ background: '#f1f5f9' }}>
                        <option value="">Myself</option>
                        {users.map(u => <option key={u.id} value={u.id}>{u.name}</option>)}
                      </select>
                    </div>
                  )}
                  
                  <div style={{ display: 'flex', gap: '16px' }}>
                    <div className="form-group" style={{ flex: 2 }}>
                       <label className="form-label">Project</label>
                       <select className="form-select" value={formData.project_id} onChange={e => setFormData({ ...formData, project_id: e.target.value })} disabled={editingEntry} required>
                         <option value="">Choose project...</option>
                         {projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
                       </select>
                    </div>
                    <div className="form-group" style={{ flex: 1 }}>
                       <label className="form-label">Hours</label>
                       <input type="number" step="0.5" className="form-input" placeholder="0.0" value={formData.hours} onChange={e => setFormData({ ...formData, hours: e.target.value })} required />
                    </div>
                  </div>

                  <div className="form-group">
                    <label className="form-label">Activity Notes</label>
                    <textarea 
                      className="form-input" 
                      placeholder={editingEntry ? "Describe your corrections..." : "What did you work on today?"} 
                      rows="5" 
                      value={formData.notes} 
                      onChange={e => setFormData({ ...formData, notes: e.target.value })} 
                      required
                      style={{ resize: 'none' }}
                    />
                  </div>
                </div>

                {/* Sub-Summary: Other activities */}
                {!editingEntry && getProjectsForDate(selectedDate).filter(e => e.status !== 'REJECTED').length > 0 && (
                  <div style={{ marginTop: '32px' }}>
                    <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--text-secondary)', textTransform: 'uppercase', marginBottom: '12px' }}>Logged Today ({getDailyTotal(selectedDate).toFixed(1)}h total)</div>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
                      {getProjectsForDate(selectedDate).filter(e => e.status !== 'REJECTED').map(e => (
                        <div key={e.id} style={{ background: '#f1f5f9', padding: '6px 12px', borderRadius: '20px', fontSize: '12px', border: '1px solid var(--border)', display: 'flex', gap: '8px' }}>
                          <span style={{ fontWeight: 600 }}>{e.project_name}</span>
                          <span style={{ color: 'var(--primary)' }}>{e.hours}h</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              <div className="drawer-footer">
                <button type="button" onClick={() => { setShowModal(false); setEditingEntry(null); }} className="btn btn-secondary">
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  {editingEntry ? 'Update & Resubmit' : 'Save Entry'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

export default Timesheets;