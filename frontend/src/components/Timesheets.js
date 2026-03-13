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
      // Added defensive check for data structure
      setProjects(response?.data?.data?.projects || []);
    } catch (error) {
      console.error('Error fetching projects:', error);
      setProjects([]);
    }
  };

  const fetchEntries = async () => {
    setLoading(true);
    try {
      const startOfMonth = new Date(currentDate.getFullYear(), currentDate.getMonth(), 1);
      const endOfMonth = new Date(currentDate.getFullYear(), currentDate.getMonth() + 1, 0);

      const response = await timeEntriesAPI.list({
        start_date: startOfMonth.toISOString().split('T')[0],
        end_date: endOfMonth.toISOString().split('T')[0]
      });
      // Ensure entries is always an array to prevent .map crashes
      setEntries(response?.data?.data?.entries || []);
    } catch (error) {
      console.error('Error fetching entries:', error);
      setEntries([]);
    } finally {
      setLoading(false);
    }
  };

  const handlePrevMonth = () => {
    setCurrentDate(new Date(currentDate.getFullYear(), currentDate.getMonth() - 1, 1));
  };

  const handleNextMonth = () => {
    setCurrentDate(new Date(currentDate.getFullYear(), currentDate.getMonth() + 1, 1));
  };

  const handleDateClick = (dateString) => {
    setSelectedDate(dateString);
    setShowModal(true);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (parseFloat(formData.hours) > 24) {
      alert("Hours cannot exceed 24 in a single day.");
      return;
    }

    try {
      const payload = {
        ...formData,
        work_date: selectedDate,
      };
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

  const getStatusIcon = (status) => {
    switch (status) {
      case 'APPROVED': return <CheckCircle2 size={14} className="text-success" />;
      case 'REJECTED': return <XCircle size={14} className="text-danger" />;
      default: return <Clock size={14} className="text-warning" />;
    }
  };

  return (
    <div className="page-container">
      <div className="page-header">
        <div>
          <h1 className="page-title">Timesheets</h1>
          <p className="page-subtitle">Track your project hours and activities</p>
        </div>
        <div className="flex gap-2">
          <div className="btn-group">
            <button
              className={`btn ${viewMode === 'calendar' ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => setViewMode('calendar')}
            >
              <CalendarIcon size={18} />
            </button>
            <button
              className={`btn ${viewMode === 'list' ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => setViewMode('list')}
            >
              <List size={18} />
            </button>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header flex justify-between items-center">
          <div className="flex items-center gap-4">
            <h3 className="card-title">
              {currentDate.toLocaleString('default', { month: 'long', year: 'numeric' })}
            </h3>
            <div className="flex gap-1">
              <button className="btn-icon" onClick={handlePrevMonth}><ChevronLeft size={20} /></button>
              <button className="btn-icon" onClick={handleNextMonth}><ChevronRight size={20} /></button>
            </div>
          </div>
        </div>

        <div className="card-body p-0">
          {viewMode === 'calendar' ? (
            <div className="calendar-grid">
              {['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].map(day => (
                <div key={day} className="calendar-weekday">{day}</div>
              ))}
              {getDaysInMonth().map((day, index) => {
                if (!day) return <div key={`empty-${index}`} className="calendar-day empty"></div>;

                const dateStr = day.toISOString().split('T')[0];
                const dayEntries = entries.filter(e => e.work_date === dateStr);
                const totalHours = dayEntries.reduce((sum, e) => sum + parseFloat(e.hours), 0);

                return (
                  <div key={dateStr} className="calendar-day" onClick={() => handleDateClick(dateStr)}>
                    <span className="day-number">{day.getDate()}</span>
                    {dayEntries.length > 0 && (
                      <div className="day-content">
                        <div className="day-hours">{totalHours}h total</div>
                        {dayEntries.map(entry => (
                          <div key={entry.id} className={`entry-badge status-${entry.status.toLowerCase()}`}>
                            {getStatusIcon(entry.status)}
                            <span className="truncate">{entry.project_name}</span>
                          </div>
                        ))}
                      </div>
                    )}
                    <button className="add-entry-btn"><Plus size={14} /></button>
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="table-container">
              <table className="table">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Project</th>
                    <th>Hours</th>
                    <th>Status</th>
                    <th>Notes</th>
                  </tr>
                </thead>
                <tbody>
                  {entries.map(entry => (
                    <tr key={entry.id}>
                      <td>{entry.work_date}</td>
                      <td>{entry.project_name}</td>
                      <td>{entry.hours}h</td>
                      <td>
                        <span className={`badge badge-${entry.status.toLowerCase()}`}>
                          {entry.status}
                        </span>
                      </td>
                      <td>{entry.notes || '-'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      {showModal && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div className="modal-header">
              <h3 className="modal-title">Add Time Entry - {selectedDate}</h3>
              <button className="btn-icon" onClick={() => setShowModal(false)}><X size={20} /></button>
            </div>
            <form onSubmit={handleSubmit}>
              <div className="modal-body">
                <div className="form-group">
                  <label className="form-label">Project</label>
                  <select
                    className="form-input"
                    value={formData.project_id}
                    onChange={(e) => setFormData({ ...formData, project_id: e.target.value })}
                    required
                  >
                    <option value="">Select a project</option>
                    {projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label">Hours</label>
                  <input
                    type="number"
                    step="0.5"
                    className="form-input"
                    value={formData.hours}
                    onChange={(e) => setFormData({ ...formData, hours: e.target.value })}
                    placeholder="e.g. 7.5"
                    required
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">Notes</label>
                  <textarea
                    className="form-input"
                    value={formData.notes}
                    onChange={(e) => setFormData({ ...formData, notes: e.target.value })}
                    rows="3"
                  />
                </div>
              </div>
              <div className="modal-footer">
                <button type="button" className="btn btn-secondary" onClick={() => setShowModal(false)}>Cancel</button>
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