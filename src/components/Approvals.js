
import React, {useState} from 'react';
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutline';
import HighlightOffIcon from '@mui/icons-material/HighlightOff';


const Approvals = ({currentUserRole}) => {
    const [submissions , setSubmissions] = useState([
        {id: 1, employee: "Jane smith", role:"Employee", project: "Netsuite ERP", hours: 8, date: "2026-04-01"},
        {id: 2, employee: "John Doe",role:"Employee", project:"Oracel Fusion Cloud", hours: 7, date: "2026-04-05"},
        {id: 3, employee: "Alex", role:"Employee", project:"Infor Finance", hours:10, date: "2026-03-28"},

        {id: 4, employee: "Manager Sarah", role: "Manager", project:"Internal Operation", hours:12, date:"2026-04-08"},
        {id: 5, employee: "Manager Mike", role: "Manager", project:"Enterprise Strategy", hours: 8, date:"2026-04-09"}
    ]);

    const [rejectionId, setRejectionId] = useState(null);
    const [rejectionReason, setRejectionReason] = useState("");

    const filteredData = submissions.filter(item => {
        if (currentUserRole === 'Admin') return item.role === 'Manager';
        if (currentUserRole === 'Manager') return item.role === 'Employee';
        return false;
    });

    const getHourColor =(hrs) => {
        if (hrs >= 8 &&  hrs <= 9) return "status-green";
        if (hrs >9 ) return "status-yellow";
        return "status-red";
    };

    const handleApprove = (id) => {
        setSubmissions(submissions.filter(s => s.id !== id));
    };

    const submitRejection = () => {
        setSubmissions(submissions.filter(s => s.id !== rejectionId));
        setRejectionId(null);
        setRejectionReason("");
    };
    
    
    return (    
        
    <div className="main-content">
        <header className="page-header">

            <h2>{currentUserRole} Pending Approvals</h2>
            <p className="subtitle">
                {currentUserRole === 'Admin'
                ?"Reviewing Manager timesheets for final validation"
                :"Review team submissions for this week"}
            </p>
        </header>     

        <div className="recent-activity">
            <table className="enterprise-table">
                <thead>
                    <tr>
                        <th>{currentUserRole === 'Admin' ? 'Manager' : 'Employee'}</th>
                        <th>Project</th>
                        <th>Submitted On</th>
                        <th>Hours</th>
                        <th>Actions</th>
                    </tr>
                </thead>

                <tbody>
                    {filteredData.length > 0 ? (
                        filteredData.map((row) => (
                            <tr key = {row.id}>
                                <td>
                                    <strong>{row.employee}</strong>
                                </td>
                                <td>{row.project}</td>
                                <td>{row.date}</td>
                                <td>
                                    <span className ={ `hour-chip ${getHourColor(row.hours)}`}>
                                        {row.hours}h
                                    </span>
                                </td>
                                <td className ="action-cell">
                                    <button
                                     className="btn-approve-icon"
                                     title="Approve"
                                     onClick={() => handleApprove(row.id)}
                                     >
                                        <CheckCircleOutlineIcon/>
                                     </button>

                                     <button
                                     className="btn-reject-icon"
                                     title="Reject"
                                     onClick={() => setRejectionId(row.id)}
                                     >
                                        <HighlightOffIcon/>
                                     </button>
                                </td>
                            </tr>
                        ))
                    ) : (
                        <tr>
                            <td colSpan="5" className="empty-row">
                                All caught up! No pending approvals.
                            </td>
                        </tr>   
                    ) }
                    
                </tbody>
            </table>
        </div>

        {rejectionId && (
            <div className="modal-overlay">
                <div className="modal-content">
                    <div className="modal-header">
                        <h3>Reject Submission </h3> 
                    </div>    

                    <div className="modal-body">
                        <div className="feedback-container">
                            <label htmlFor="rejection-reason" className="standard-label">
                                Rejection Reason <span className="required-star">*</span>
                            </label>
                            
                            
                            <textarea 
                            id="rejection-reason"
                            className="form-control textarea"
                            value={rejectionReason}
                            onChange={(e) => setRejectionReason(e.target.value)}
                            placeholder="Please provide specific details for the correction..."
                            maxLength={500}
                            />
                            
                            <div className="field-footer">
                                <span className="char-count">
                                    {rejectionReason.length}/500 characters
                                </span>
                            </div>
                            
                        </div>
                    </div>    
                    
                    
                    <div className="modal-actions">
                        <button className="btn-cancel-standard" onClick={() => setRejectionId(null)}>
                            Cancel
                        </button>
                        <button className="btn-confirm-reject" onClick={submitRejection} disabled={!rejectionReason.trim()}>
                            Reject
                        </button>
                    </div>

                </div>
            </div>

        )}
    </div>
);
};
export default Approvals;

