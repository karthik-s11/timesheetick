import React, { useState, useEffect } from 'react';
import { timeEntriesAPI, projectsAPI, usersAPI } from '../services/api';
import { ChevronLeft, ChevronRight, Plus, Calendar as CalendarIcon, List, AlertCircle, Edit2, X } from 'lucide-react';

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

      {showModal && (
        <div className="modal-overlay" onClick={() => { setShowModal(false); setEditingEntry(null); }}>
          <div className="modal timesheet-modal" onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <h3 className="modal-title">
                {editingEntry ? `Edit Entry: ${editingEntry.project_name}` : `Log Time - ${new Date(selectedDate).toLocaleDateString()}`}
              </h3>
              <button className="btn btn-icon" onClick={() => { setShowModal(false); setEditingEntry(null); }}><X size={20}/></button>
            </div>
            
            <form onSubmit={handleSubmit}>
              <div className="modal-body">
                {/* Summary section */}
                <div className="daily-summary-card">
                   <div className="summary-left">
                      <span className="label">Daily Total</span>
                      <span className="value">{getDailyTotal(selectedDate).toFixed(1)}h</span>
                   </div>
                   <div className="summary-divider"></div>
                   <div className="summary-right">
                      <span className="label">Remaining</span>
                      <span className={`value ${getDailyTotal(selectedDate) >= 8 ? 'success' : 'warning'}`}>
                        {Math.max(0, 8 - getDailyTotal(selectedDate)).toFixed(1)}h
                      </span>
                   </div>
                </div>

                {/* Rejected Warning */}
                {getRejectedEntriesForDate(selectedDate).length > 0 && !editingEntry && (
                  <div className="rejected-alert">
                    <AlertCircle size={18} />
                    <span>You have rejected entries to fix for this day.</span>
                    <div className="rejected-list">
                       {getRejectedEntriesForDate(selectedDate).map(re => (
                         <div key={re.id} className="rejected-item">
                            <span className="pname">{re.project_name}</span>
                            <button type="button" className="btn-link" onClick={() => handleEditRejectedEntry(re)}>Fix →</button>
                         </div>
                       ))}
                    </div>
                  </div>
                )}

                {editingEntry && (
                  <div className="rejection-reason-box">
                    <div className="label">Rejection Reason:</div>
                    <div className="reason">{editingEntry.rejection_reason || 'No details provided'}</div>
                  </div>
                )}

                <div className="form-sections">
                  {isAdmin && !editingEntry && (
                    <div className="form-group">
                      <label className="form-label">User Assignment</label>
                      <select className="form-select" value={formData.user_id} onChange={e => setFormData({ ...formData, user_id: e.target.value })}>
                        <option value="">Myself</option>
                        {users.map(u => <option key={u.id} value={u.id}>{u.name}</option>)}
                      </select>
                    </div>
                  )}
                  
                  <div className="form-row">
                    <div className="form-group flex-2">
                       <label className="form-label">Project</label>
                       <select className="form-select" value={formData.project_id} onChange={e => setFormData({ ...formData, project_id: e.target.value })} disabled={editingEntry} required>
                         <option value="">Select Project</option>
                         {projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
                       </select>
                    </div>
                    <div className="form-group flex-1">
                       <label className="form-label">Hours</label>
                       <input type="number" step="0.5" className="form-input" placeholder="0.0" value={formData.hours} onChange={e => setFormData({ ...formData, hours: e.target.value })} required />
                    </div>
                  </div>

                  <div className="form-group">
                    <label className="form-label">Notes</label>
                    <textarea 
                      className="form-input" 
                      placeholder={editingEntry ? "Describe your corrections..." : "What did you work on?"} 
                      rows="4" 
                      value={formData.notes} 
                      onChange={e => setFormData({ ...formData, notes: e.target.value })} 
                    />
                  </div>
                </div>

                {/* Show other entries */}
                {!editingEntry && getProjectsForDate(selectedDate).filter(e => e.status !== 'REJECTED').length > 0 && (
                  <div className="existing-entries-summary">
                    <label>Other entries for today:</label>
                    <div className="entry-pills">
                      {getProjectsForDate(selectedDate).filter(e => e.status !== 'REJECTED').map(e => (
                        <div key={e.id} className="entry-pill">
                          {e.project_name}: <b>{e.hours}h</b>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              <div className="modal-footer">
                <button type="button" onClick={() => { setShowModal(false); setEditingEntry(null); }} className="btn btn-secondary">
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  {editingEntry ? 'Resubmit' : 'Save Entry'}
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