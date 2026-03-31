import React, { useState, useEffect } from 'react';
import { MessageSquare, Send, X, Minus, Maximize2, CheckCircle2, AlertCircle } from 'lucide-react';
import { supportAPI } from '../services/api';
import useAuthStore from '../stores/authStore';

const FloatingSupport = () => {
    const { user, isAuthenticated } = useAuthStore();
    const [isOpen, setIsOpen] = useState(false);
    const [isMinimized, setIsMinimized] = useState(false);
    const [loading, setLoading] = useState(false);
    const [status, setStatus] = useState({ type: '', message: '' });
    

    // Persistent form state
    const [formData, setFormData] = useState({
        name: '',
        email: '',
        category: 'Feedback',
        message: '',
        anonymous: false
    });

    // Track anonymous mode for logged-in users
    const [sendAnonymously, setSendAnonymously] = useState(false);

    // Prefill user data if authenticated and form is empty
    useEffect(() => {
        if (isAuthenticated && user && !sendAnonymously) {
            setFormData(prev => ({
                ...prev,
                name: user.name || '',
                email: user.email || ''
            }));
        } else if (sendAnonymously) {
            setFormData(prev => ({
                ...prev,
                name: '',
                email: ''
            }));
        }
    }, [isAuthenticated, user, sendAnonymously]);


    const handleChange = (e) => {
        setFormData({ ...formData, [e.target.name]: e.target.value });
    };

    const handleAnonymousChange = (e) => {
        setSendAnonymously(e.target.checked);
    };

    const toggleOpen = () => {
        setIsOpen(!isOpen);
        if (isMinimized) setIsMinimized(false);
    };

    const toggleMinimize = (e) => {
        e.stopPropagation();
        setIsMinimized(!isMinimized);
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        setLoading(true);
        setStatus({ type: '', message: '' });

        try {
            await supportAPI.submitFeedback(formData);
            setStatus({ type: 'success', message: 'Thank you! Your feedback has been sent.' });
            // Reset message but keep name/email
            setFormData(prev => ({
                ...prev,
                category: 'Feedback',
                message: ''
            }));
            
            // Auto close after success
            setTimeout(() => {
                setStatus({ type: '', message: '' });
                setIsOpen(false);
            }, 3000);
        } catch (error) {
            setStatus({ 
                type: 'error', 
                message: error.response?.data?.message || 'Failed to send. Please try again.' 
            });
        } finally {
            setLoading(false);
        }
    };

    if (!isOpen) {
        return (
            <button 
                className="floating-support-btn" 
                onClick={toggleOpen}
                title="Support & Feedback"
                style={{
                    position: 'fixed',
                    bottom: 30,
                    right: 30,
                    left: 'unset',
                    zIndex: 2000
                }}
            >
                <MessageSquare size={24} />
            </button>
        );
    }

    return (
        <div className="support-widget-container" style={{position: 'fixed', bottom: 30, right: 30, left: 'unset', zIndex: 2000}}>
            <div className={`support-popup ${isMinimized ? 'minimized' : ''}`}>
                <div className="support-header" onClick={() => isMinimized && setIsMinimized(false)}>
                    <h3>
                        <MessageSquare size={18} />
                        Support & Feedback
                    </h3>
                    <div className="support-header-actions">
                        <button className="support-header-btn" onClick={toggleMinimize} title={isMinimized ? "Expand" : "Minimize"}>
                            {isMinimized ? <Maximize2 size={16} /> : <Minus size={16} />}
                        </button>
                        <button className="support-header-btn" onClick={toggleOpen} title="Close">
                            <X size={16} />
                        </button>
                    </div>
                </div>

                <div className={`support-body ${isMinimized ? 'hidden' : ''}`}>
                    {status.message && (
                        <div className={`login-error ${status.type === 'success' ? 'success-message' : ''}`} 
                             style={{ 
                                 backgroundColor: status.type === 'success' ? 'rgba(16, 185, 129, 0.1)' : 'rgba(239, 68, 68, 0.1)',
                                 color: status.type === 'success' ? '#047857' : '#b91c1c',
                                 marginBottom: '16px',
                                 padding: '10px',
                                 borderRadius: '8px',
                                 fontSize: '13px',
                                 display: 'flex',
                                 alignItems: 'center',
                                 gap: '8px'
                             }}>
                            {status.type === 'success' ? <CheckCircle2 size={16} /> : <AlertCircle size={16} />}
                            {status.message}
                        </div>
                    )}

                    <form onSubmit={handleSubmit}>
                        <div className="form-group" style={{ marginBottom: '12px' }}>
                            <label className="form-label" style={{ fontSize: '12px' }}>Name</label>
                            <input
                                type="text"
                                name="name"
                                value={formData.name}
                                onChange={handleChange}
                                required
                                className="form-input"
                                placeholder="Your Name"
                                style={{ padding: '8px 12px' }}
                            />
                        </div>

                                                <div className="form-group" style={{ marginBottom: '12px' }}>
                                                        <label className="form-label" style={{ fontSize: '12px' }}>Email</label>
                                                        <input
                                                                type="email"
                                                                name="email"
                                                                value={formData.email}
                                                                onChange={(!isAuthenticated || sendAnonymously) ? handleChange : undefined}
                                                                required={!sendAnonymously}
                                                                className="form-input"
                                                                placeholder={isAuthenticated && !sendAnonymously ? "Your email (read-only)" : "Email"}
                                                                style={{ padding: '8px 12px' }}
                                                                readOnly={isAuthenticated && !sendAnonymously}
                                                        />
                                                        {isAuthenticated && (
                                                            <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginTop: '2px' }}>
                                                                <label style={{ cursor: 'pointer' }}>
                                                                    <input
                                                                        type="checkbox"
                                                                        checked={sendAnonymously}
                                                                        onChange={handleAnonymousChange}
                                                                        style={{ marginRight: '6px' }}
                                                                    />
                                                                    Send anonymously
                                                                </label>
                                                            </div>
                                                        )}
                                                </div>

                        <div className="form-group" style={{ marginBottom: '12px' }}>
                            <label className="form-label" style={{ fontSize: '12px' }}>Inquiry Type</label>
                            <select
                                name="category"
                                value={formData.category}
                                onChange={handleChange}
                                className="form-select"
                                style={{ padding: '8px 12px' }}
                            >
                                <option value="Feedback">General Feedback</option>
                                <option value="Bug Report">Bug Report</option>
                                <option value="Feature Request">Feature Request</option>
                                <option value="Support">Technical Support</option>
                            </select>
                        </div>

                        <div className="form-group" style={{ marginBottom: '16px' }}>
                            <label className="form-label" style={{ fontSize: '12px' }}>Message</label>
                            <textarea
                                name="message"
                                value={formData.message}
                                onChange={handleChange}
                                required
                                rows="4"
                                className="form-input"
                                style={{ resize: 'none', padding: '8px 12px' }}
                                placeholder="How can we help you?"
                            ></textarea>
                        </div>

                        <button
                            type="submit"
                            disabled={loading}
                            className="btn btn-primary"
                            style={{ width: '100%', justifyContent: 'center', padding: '10px' }}
                        >
                            {loading ? (
                                <span className="spinner" style={{ width: '16px', height: '16px' }}></span>
                            ) : (
                                <>
                                    <Send size={16} />
                                    <span>Send Feedback</span>
                                </>
                            )}
                        </button>
                    </form>
                </div>
            </div>
        </div>
    );
};

export default FloatingSupport;
