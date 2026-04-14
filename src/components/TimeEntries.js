import React, {useState} from 'react';
import ArrowBackIosNewIcon from '@mui/icons-material/ArrowBackIosNew';
import ArrowForwardIosIcon from '@mui/icons-material/ArrowForwardIos';
import { IconButton } from '@mui/material';
import CloseIcon from '@mui/icons-material/Close';


const TimeEntries = () => {
        const daysOfWeek = ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'];
        const [currentDate, setCurrentDate] = useState(new Date());

        const year = currentDate.getFullYear();
        const month = currentDate.getMonth();


        const firstDay = new Date(year, month,1).getDay();
        const totalDays = new Date(year, month +1,0).getDate();

        const calendarDays = [];
        for (let i = 0; i < firstDay; i++) {
            calendarDays.push(null);
        }
        

        const today = new Date();
        today.setHours(0,0,0,0);
        for (let i =1; i<=totalDays; i++){
            const cellDate = new Date(year,month, i);
            cellDate.setHours(0,0,0,0); 
            let status ='draft';

            if (cellDate <today){
                status='locked';
            }
            if (
                i === today.getDate() &&
                month === today.getMonth() &&
                year === today.getFullYear()
            ){
                status = 'today';
            }
            calendarDays.push({
                day: i,
                status:status
            })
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
       

        const openEntryModal =(item) => {
            if (item.status === 'locked') return;
            setSelectedDate(
                `${currentDate.toLocaleString('default', { month: 'long' })} ${item.day}, ${year}`
            );
            setShowModal(true);
        };

        const handlePrevMonth = () => {
            setCurrentDate(prev => new Date(prev.getFullYear(), prev.getMonth() - 1));
        };

        const handleNextMonth = () => {
            setCurrentDate(prev => new Date(prev.getFullYear(), prev.getMonth() + 1));
        };

        const handleCurrent = () => {
            setCurrentDate(new Date());
        };

        const handleSaveEntry = () => {
            if (totalHours < 8 || totalHours >24) {
                alert("Total hours must be between 8 and 24");
                return;
            }

            const entry = {
                date: selectedDate,
                project: selectedProject,
                projectHours: projectHours,
                categories: categoryHours,
                total: totalHours
            };

            const existing = JSON.parse(localStorage.getItem("entries")) || [];
            const updatedEntries =existing.filter(e => e.data !== selectedDate);
            updatedEntries.push(entry);
            localStorage.setItem("entries",JSON.stringify([...existing, entry]));

            alert("Entry Saved Successfully ✅");
             
          setShowModal(false);
          setCategoryHours({
            Bench: 0,
            Training: 0,
            "Holiday/Leave": 0,
            "Idle Time": 0
          });
          setSelectedProject("");
          setProjectHours(0);

          
    };

        return (
            <div className ="main-content">

                <div className="calendar-card-container">

                    <div className="calendar-nav-section">
                        <div className="month-info">
                            <h2 className="month-title">
                                {currentDate.toLocaleString('default', { month: 'long' })} {year}
                            </h2>
                            <p className="workspace-label">Workspace Calendar</p>
                        </div>

                        <div className="pill-nav-container">
                            <IconButton size="small" className="nav-icon-btn" onClick={handlePrevMonth}>
                                <ArrowBackIosNewIcon fontSize="small"/>
                            </IconButton>

                            <button className="btn-current" onClick={handleCurrent}>Current</button>

                            <IconButton size="small" className="nav-icon-btn" onClick={handleNextMonth}>
                                <ArrowForwardIosIcon fontSize="small"/>
                            </IconButton>
                        </div>

                    </div>

                    <div className="weekday-row">
                        {daysOfWeek.map(day=><div key={day} className="weekday-label">{day}</div>)}
                    </div>

                    <div className="days-grid">
                        {calendarDays.map((item, index) =>{
                            if (!item) {
                                return <div key={index} className="day-card empty"></div>;
                            } 
                        
                        
                        return(
                            <div
                            key={item.day}
                            className={`day-card ${item.status === 'locked' ? 'is-locked' : ''}`}
                            onClick={() => openEntryModal(item)}
                            >
                                <div className="day-card-header">
                                    <span className="day-number">{item.day}</span>
                                </div>
                                
                                {item.status === 'locked' && <div className="locked-label">LOCKED</div>}
                                {item.status !== 'locked' && <div className="add-hint">+ ENTRY</div>}
                    </div>
                        );
                      })}
                 
                
              </div>
            </div>

                    <div className="status-legend-bar">
                        <div className="legend-item"><span className="dot approved"></span> APPROVED</div>
                        <div className="legend-item"><span className="dot submitted"></span> SUBMITTED</div>
                        <div className="legend-item"><span className="dot draft"></span> DRAFT</div>
                        <div className="legend-item"><span className="dot rejected"></span> REJECTED</div>
                   </div>


                    {showModal && (
                        <div className ="modal-overlay">
                            <div className ="modal-card">
                                <div className= "modal-header">
                                    <h3>Time Capture</h3>
                                    <IconButton onClick={() => setShowModal(false)} className="close-btn">
                                        <CloseIcon/>
                                    </IconButton>
                                </div>

                                <div className="modal-body">
                                    <div className="modal-field">
                                        <label>Date</label>
                                        <input value={selectedDate} readOnly/>
                                    </div>

                                    <div className="section">
                                        <p className="section-title">Assigned Workstreams</p>
                                        <div className="project-row">
                                            <select
                                            className="project-dropdown"
                                            value={selectedProject}
                                            onChange={(e) => setSelectedProject(e.target.value)}
                                            >
                                                <option value="">Select Project</option>
                                                <option value="Project A">Project A</option>
                                                <option value="Project B">Project B</option>
                                                <option value="Project C">Project C</option>
                                            </select>

                                            <div className="hours-box">
                                                <input type="number"
                                                className="hours-input"
                                                value={projectHours}
                                                min="0"
                                                max="24"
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
                                                    <input type="number"
                                                    className="hours-input"
                                                    value={categoryHours[key]}
                                                    min="0"
                                                    max="24"
                                                    onChange={(e) => setCategoryHours({
                                                        ...categoryHours,
                                                        [key]: Number (e.target.value)
                                                    })}
                                                    />
                                                    <span>HRS</span>
                                                </div>

                                            </div>
                                            
                                        ))}
                                    </div>   

                                        <div className="aggregate-section">

                                            <div>
                                                <p className="agg-title">AGGREGATE DAILY CYCLE</p>
                                                <p className="agg-sub">
                                                     Must be between 8 and 24 hours
                                                </p>
                                            </div>

                                            <div className="agg-value">
                                                {totalHours} <span>UNITS</span>
                                            </div>
                                        </div>
                                        </div>


                                        <div className="modal-footer">
                                            <button className="btn-cancel-standard" onClick={() => setShowModal(false)}>Cancel</button>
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