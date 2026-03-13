import React, { useState, useEffect } from 'react';
import { timeEntriesAPI, projectsAPI } from '../services/api';
import { ChevronLeft, ChevronRight, Plus, Calendar as CalendarIcon, List } from 'lucide-react';

const Timesheets = () => {
  const [currentDate, setCurrentDate] = useState(new Date());
  const [entries, setEntries] = useState([]);
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [selectedDate, setSelectedDate] = useState(null);
  const [viewMode, setViewMode] = useState('calendar');
  const [formData, setFormData] = useState({ project_id: '', hours: '', notes: '' });

  useEffect(() => { fetchProjects(); }, []);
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
    const existingHours = entries
      .filter(e => e.work_date === selectedDate)
      .reduce((sum, entry) => sum + parseFloat(entry.hours), 0);

    if (existingHours + parseFloat(formData.hours) < 8) {
      alert("Total daily entries must equal at least 8 hours.");
      return;
    }

    try {
      await timeEntriesAPI.create({ ...formData, work_date: selectedDate });
      setShowModal(false);
      fetchEntries();
      setFormData({ project_id: '', hours: '', notes: '' });
    } catch (error) { alert("Save failed"); }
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

  return (
    <div className="page-container">
      <header className="header">
        <div className="header-title"><h2>Timesheets</h2><p>{currentDate.toLocaleString('default', { month: 'long', year: 'numeric' })}</p></div>
        <div className="flex gap-2">
          <button className="btn btn-secondary" onClick={() => setCurrentDate(new Date(currentDate.getFullYear(), currentDate.getMonth() - 1, 1))}><ChevronLeft /></button>
          <button className="btn btn-secondary" onClick={() => setCurrentDate(new Date(currentDate.getFullYear(), currentDate.getMonth() + 1, 1))}><ChevronRight /></button>
        </div>
      </header>

      <div className="page-content">
        <div className="calendar-grid">
          {getDaysInMonth().map((day, idx) => {
            const dateStr = day?.toISOString().split('T')[0];
            const active = isDateInCurrentWeek(day);
            return (
              <div
                key={idx}
                className={`calendar-day ${!day ? 'empty' : ''} ${!active && day ? 'day-disabled' : ''}`}
                onClick={() => active && (setSelectedDate(dateStr) || setShowModal(true))}
                style={!active && day ? { background: '#f8f9fa', opacity: 0.5, cursor: 'not-allowed' } : {}}
              >
                {day && <span className="day-number">{day.getDate()}</span>}
                <div className="day-entries">
                  {entries.filter(e => e.work_date === dateStr).map(e => <div key={e.id} className="text-xs">{e.hours}h</div>)}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {showModal && (
        <div className="modal-overlay" onClick={() => setShowModal(false)}>
          <div className="modal" onClick={e => e.stopPropagation()}>
            <form onSubmit={handleSubmit}>
              <div className="modal-header"><h3>Log Time: {selectedDate}</h3></div>
              <div className="modal-body">
                <select className="form-select mb-4" value={formData.project_id} onChange={e => setFormData({ ...formData, project_id: e.target.value })} required>
                  <option value="">Select Project</option>
                  {projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
                </select>
                <input type="number" step="0.5" className="form-input mb-4" placeholder="Hours" value={formData.hours} onChange={e => setFormData({ ...formData, hours: e.target.value })} required />
                <textarea className="form-input" placeholder="Notes (optional)" rows="4" value={formData.notes} onChange={e => setFormData({ ...formData, notes: e.target.value })} />
              </div>
              <div className="modal-footer">
                <button type="submit" className="btn btn-primary">Save Entry</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

export default Timesheets;