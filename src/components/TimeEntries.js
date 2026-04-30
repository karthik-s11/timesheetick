import React, {useState, useEffect} from 'react';
import ArrowBackIosNewIcon from '@mui/icons-material/ArrowBackIosNew';
import ArrowForwardIosIcon from '@mui/icons-material/ArrowForwardIos';
import { IconButton } from '@mui/material';
import CloseIcon from '@mui/icons-material/Close';

import { 
  createTimeEntry, 
  getTimeEntries, 
  updateTimeEntry,
  deleteTimeEntry 
} from '../service/api/timeEntry';

import { getProjects } from '../service/api/project';

const TimeEntries = () => {

    const daysOfWeek = ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'];
    const [currentDate, setCurrentDate] = useState(new Date());

    const [projects, setProjects] = useState([]);   
    const [entries, setEntries] = useState([]);     
    const [editEntryId, setEditEntryId] = useState(null);

    const year = currentDate.getFullYear();
    const month = currentDate.getMonth();

    const firstDay = new Date(year, month,1).getDay();
    const totalDays = new Date(year, month +1,0).getDate();

    const calendarDays = [];

    for (let i = 0; i < firstDay; i++) calendarDays.push(null);

    const today = new Date();
    today.setHours(0,0,0,0);

    for (let i =1; i<=totalDays; i++){
        const cellDate = new Date(year,month, i);
        cellDate.setHours(0,0,0,0); 
        let status ='draft';

        if (cellDate <today) status='locked';

        if (
            i === today.getDate() &&
            month === today.getMonth() &&
            year === today.getFullYear()
        ){
            status = 'today';
        }

        calendarDays.push({ day: i, status });
    }

    const [showModal, setShowModal] = useState(false);
    const [selectedDate, setSelectedDate]= useState(null);

    const [categoryHours, setCategoryHours] = useState({
        Bench: 0,
        Training: 0,
        "Holiday/Leave": 0,
        "Idle Time": 0
    });

    const [selectedProject, setSelectedProject] = useState("");
    const [projectHours, setProjectHours] = useState(0);

    const totalHours =
    Object.values(categoryHours).reduce((a,b) => a+ Number(b),0)+ Number(projectHours);

    useEffect(() => {
        fetchProjects();
        fetchEntries();
    }, []);

    const fetchProjects = async () => {
        const data = await getProjects();
        setProjects(data || []);
    };

    const fetchEntries = async () => {
        const data = await getTimeEntries();
        setEntries(data || []);
    };

    const getEntriesByDate = (day) => {
        const date = new Date(year, month, day).toISOString().split("T")[0];
        return entries.filter(e => e.work_date === date);
    };

    const openEntryModal =(item) => {
        if (item.status === 'locked') return;

        const formattedDate = new Date(year, month, item.day)
            .toISOString()
            .split("T")[0];

        const existing = entries.find(e => e.work_date === formattedDate);

        if (existing) {
            setEditEntryId(existing.id);
            setSelectedProject(existing.project_id);
            setProjectHours(existing.hours);
        } else {
            setEditEntryId(null);
            setSelectedProject("");
            setProjectHours(0);
        }

        setSelectedDate(formattedDate);
        setShowModal(true);
    };

    const handleSaveEntry = async () => {

        if (totalHours < 8 || totalHours >24) {
            alert("Total hours must be between 8 and 24");
            return;
        }

        const user = JSON.parse(localStorage.getItem("user"));

        const payload = {
            user_id: user?.id,
            project_id: Number(selectedProject),
            work_date: selectedDate,
            hours: totalHours,
            notes: ""
        };

        if (editEntryId) {
            await updateTimeEntry(editEntryId, payload);
            alert("Entry Updated");
        } else {
            await createTimeEntry(payload);
            alert("Entry Saved");
        }

        fetchEntries();
        setShowModal(false);
        setEditEntryId(null);

        setCategoryHours({
            Bench: 0,
            Training: 0,
            "Holiday/Leave": 0,
            "Idle Time": 0
        });
        setSelectedProject("");
        setProjectHours(0);
    };

    const handleDeleteEntry = async () => {
        if (!editEntryId) return;

        await deleteTimeEntry(editEntryId);
        alert("Entry Deleted");

        fetchEntries();
        setShowModal(false);
        setEditEntryId(null);
    };

    return (
        <div className ="main-content">

            <div className="calendar-card-container">

                {/* HEADER RESTORED */}
                <div className="calendar-nav-section">

                    <div className="month-info">
                        <h2 className="month-title">
                            {currentDate.toLocaleString('default', { month: 'long' })} {year}
                        </h2>
                        <p className="workspace-label">Workspace Calendar</p>
                    </div>

                    <div className="pill-nav-container">

                        <IconButton size="small" className="nav-icon-btn"
                            onClick={() => setCurrentDate(new Date(year, month - 1))}
                        >
                            <ArrowBackIosNewIcon fontSize="small"/>
                        </IconButton>

                        <button className="btn-current"
                            onClick={() => setCurrentDate(new Date())}
                        >
                            Current
                        </button>

                        <IconButton size="small" className="nav-icon-btn"
                            onClick={() => setCurrentDate(new Date(year, month + 1))}
                        >
                            <ArrowForwardIosIcon fontSize="small"/>
                        </IconButton>

                    </div>

                </div>

                <div className="weekday-row">
                    {daysOfWeek.map(day=><div key={day} className="weekday-label">{day}</div>)}
                </div>

                <div className="days-grid">
                    {calendarDays.map((item, index) =>{
                        if (!item) return <div key={index} className="day-card empty"></div>;

                        const dayEntries = getEntriesByDate(item.day);
                        const hasEntry = dayEntries.length > 0;
                        const total = dayEntries.reduce((sum, e) => sum + e.hours, 0);
                        const entry = dayEntries[0];

                        return(
                            <div
                            key={item.day}
                            className={`day-card 
                                ${item.status === 'locked' ? 'is-locked' : ''} 
                                ${entry?.status === 'APPROVED' ? 'approved' : ''}
                                ${entry?.status === 'PENDING' ? 'submitted' : ''}
                                ${entry?.status === 'REJECTED' ? 'rejected' : ''}
                            `}
                            onClick={() => openEntryModal(item)}
                            >
                                <div className="day-card-header">
                                    <span className="day-number">{item.day}</span>
                                </div>

                                {item.status === 'locked' && (
                                    <div className="locked-label">LOCKED</div>
                                )}

                                {item.status !== 'locked' && (
                                    hasEntry
                                        ? <div className="entry-hours">{total} Hrs</div>
                                        : <div className="add-hint">+ ENTRY</div>
                                )}
                            </div>
                        );
                    })}
                </div>
            </div>

            {showModal && (
                <div className="modal-overlay">
                    <div className="modal-card">

                        <div className="modal-header">
                            <h3>Time Capture</h3>
                            <IconButton onClick={() => setShowModal(false)}>
                                <CloseIcon/>
                            </IconButton>
                        </div>

                        {/* FULL BODY RESTORED */}
                        <div className="modal-body">

                            <div className="modal-field">
                                <label>Date</label>
                                <input className="form-control" value={selectedDate} readOnly />
                            </div>

                            <div className="section">
                                <p className="section-title">Assigned Workstreams</p>

                                <div className="project-row">
                                    <select
                                        className="form-control select"
                                        value={selectedProject}
                                        onChange={(e) => setSelectedProject(Number(e.target.value))}
                                    >
                                        <option value="">Select Project</option>
                                        {projects.map(p => (
                                            <option key={p.id} value={p.id}>{p.name}</option>
                                        ))}
                                    </select>

                                    <div className="hours-box">
                                        <input
                                            type="number"
                                            className="form-control"
                                            value={projectHours}
                                            onChange={(e) => setProjectHours(Number(e.target.value))}
                                        />
                                        <span>HRS</span>
                                    </div>
                                </div>
                            </div>

                            <div className="section">
                                <p className="section-title">General Categories</p>

                                {Object.keys(categoryHours).map((key) => (
                                    <div key={key} className="category-row">
                                        <span>{key}</span>

                                        <div className="hours-box">
                                            <input
                                                type="number"
                                                className="form-control"
                                                value={categoryHours[key]}
                                                onChange={(e) =>
                                                    setCategoryHours({
                                                        ...categoryHours,
                                                        [key]: Number(e.target.value)
                                                    })
                                                }
                                            />
                                            <span>HRS</span>
                                        </div>
                                    </div>
                                ))}
                            </div>

                            <div className="aggregate-section">
                                <div>
                                    <p className="agg-title">AGGREGATE DAILY CYCLE</p>
                                    <p className="agg-sub">Must be between 8 and 24 hours</p>
                                </div>

                                <div className="agg-value">
                                    {totalHours} <span>UNITS</span>
                                </div>
                            </div>

                        </div>

                        <div className="modal-footer">
                            <button className="btn-cancel-standard" onClick={() => setShowModal(false)}>Cancel</button>

                            {editEntryId && (
                                <button className="btn-cancel-standard" onClick={handleDeleteEntry}>
                                    Delete
                                </button>
                            )}

                            <button className="btn-save-standard" onClick={handleSaveEntry}>
                                Save Entry
                            </button>
                        </div>

                    </div>
                </div>
            )}

        </div>
    )
};

export default TimeEntries;