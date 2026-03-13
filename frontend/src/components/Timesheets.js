import React, { useState, useEffect } from 'react';
import { timeEntriesAPI, projectsAPI } from '../services/api';
import {
  ChevronLeft,
  ChevronRight,
  Plus,
  X,
  Clock,
  Calendar as CalendarIcon,
  List,
  CheckCircle2,
  XCircle
} from 'lucide-react';

const Timesheets = () => {
  const [currentDate, setCurrentDate] = useState(new Date());
  const [entries, setEntries] = useState([]);
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [selectedDate, setSelectedDate] = useState(null);
  const [viewMode, setViewMode] = useState('calendar');
  const [formData, setFormData] = useState({
    project_id: '',
    hours: '',
    notes: '',
  });

  useEffect(() => {
    fetchProjects();
  }, []);

  useEffect(() => {
    fetchEntries();
  }, [currentDate]);

  const fetchProjects = async () => {
    try {
      const response = await projectsAPI.list();
      setProjects(response?.data?.data?.projects || []);
    } catch (error) {
      console.error('Error fetching projects:', error);
      setProjects([]);
    }
  };

  const fetchEntries = async () => {
    setLoading(true);
    try {
      const year = currentDate.getFullYear();
      const month = currentDate.getMonth();
      const startOfMonth = new Date(year, month, 1).toISOString().split('T')[0];
      const endOfMonth = new Date(year, month + 1, 0).toISOString().split('T')[0];

      const response = await timeEntriesAPI.list({
        start_date: startOfMonth,
        end_date: endOfMonth
      });
      setEntries(response?.data?.data?.entries || []);
    } catch (error) {
      console.error('Error fetching entries:', error);
      setEntries([]);
    } finally {
      setLoading(false);
    }
  };

  // Logic to determine if a date is in the past
  const isPastDate = (date) => {
    if (!date) return false;
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const compareDate = new Date(date);
    compareDate.setHours(0, 0, 0, 0);
    return compareDate < today;
  };

  const handlePrevMonth = () => {
    setCurrentDate(new Date(currentDate.getFullYear(), currentDate.getMonth() - 1, 1));
  };

  const handleNextMonth = () => {
    setCurrentDate(new Date(currentDate.getFullYear(), currentDate.getMonth() + 1, 1));
  };

  const handleDateClick = (dateString) => {
    // Prevent opening modal for past dates
    if (isPastDate(dateString)) return;

    setSelectedDate(dateString);
    setShowModal(true);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      const payload = { ...formData, work_date: selectedDate };
      await timeEntriesAPI.create(payload);
      setShowModal(false);
      fetchEntries();
      setFormData({ project_id: '', hours: '', notes: '' });
    } catch (error) {
      console.error('Error saving entry:', error);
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

  if (loading && entries.length === 0) {
    return <div className="loading-container"><div className="spinner"></div></div>;
  }

  return (
    <div className="page-container">
      <header className="header">
        <div className="header-title">
          <h2>Timesheets</h2>
          <p>{currentDate.toLocaleString('default', { month: 'long', year: 'numeric' })}</p>
        </div>
        <div className="flex gap-2">
          <button className="btn btn-secondary" onClick={handlePrevMonth}><ChevronLeft size={18} /></button>
          <button className="btn btn-secondary" onClick={handleNextMonth}><ChevronRight size={18} /></button>
          <div className="btn-group ml-4">
            <button className={`btn ${viewMode === 'calendar' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => setViewMode('calendar')}><CalendarIcon size={18} /></button>
            <button className={`btn ${viewMode === 'list' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => setViewMode('list')}><List size={18} /></button>
          </div>
        </div>
      </header>

      <div className="page-content">
        {viewMode === 'calendar' ? (
          <div className="calendar-grid">
            {getDaysInMonth().map((day, idx) => {
              const dateString = day ? day.toISOString().split('T')[0] : null;
              const isPast = isPastDate(day);

              return (
                <div
                  key={idx}
                  className={`calendar-day ${!day ? 'empty' : ''} ${isPast ? 'day-past' : ''}`}
                  onClick={() => day && handleDateClick(dateString)}
                  style={isPast ? { backgroundColor: '#f5f5f5', cursor: 'not-allowed', opacity: 0.7 } : {}}
                >
                  {day && (
                    <>
                      <span className={`day-number ${isPast ? 'text-muted' : ''}`}>{day.getDate()}</span>
                      <div className="day-entries">
                        {entries.filter(e => e.work_date === dateString).map(entry => (
                          <div key={entry.id} className="entry-line">
                            <span className="dot" /> {entry.hours}h
                          </div>
                        ))}
                      </div>
                    </>
                  )}
                </div>
              );
            })}
          </div>
        ) : (
          <div className="table-container">
            <table className="table">
              <thead>
                <tr><th>Date</th><th>Project</th><th>Hours</th><th>Status</th></tr>
              </thead>
              <tbody>
                {entries.map(entry => (
                  <tr key={entry.id}>
                    <td>{entry.work_date}</td>
                    <td>{entry.project_name}</td>
                    <td>{entry.hours}h</td>
                    <td><span className={`badge badge-${entry.status.toLowerCase()}`}>{entry.status}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {showModal && (
        <div className="modal-overlay" onClick={() => setShowModal(false)}>
          <div className="modal" onClick={e => e.stopPropagation()}>
            <form onSubmit={handleSubmit}>
              <div className="modal-header"><h3>Add Time: {selectedDate}</h3></div>
              <div className="modal-body">
                <div className="form-group">
                  <label>Project</label>
                  <select className="form-select" value={formData.project_id} onChange={e => setFormData({ ...formData, project_id: e.target.value })} required>
                    <option value="">Select Project</option>
                    {projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
                  </select>
                </div>
                <div className="form-group">
                  <label>Hours</label>
                  <input type="number" step="0.5" className="form-input" value={formData.hours} onChange={e => setFormData({ ...formData, hours: e.target.value })} required />
                </div>
              </div>
              <div className="modal-footer">
                <button type="button" className="btn btn-secondary" onClick={() => setShowModal(false)}>Cancel</button>
                <button type="submit" className="btn btn-primary">Save</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

export default Timesheets;