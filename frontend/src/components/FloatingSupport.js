import React from 'react';
import { useNavigate } from 'react-router-dom';
import { MessageSquare } from 'lucide-react';

const FloatingSupport = () => {
    const navigate = useNavigate();

    return (
        <button 
            className="floating-support-btn" 
            onClick={() => navigate('/support')}
            title="Support & Feedback"
            aria-label="Support & Feedback"
        >
            <MessageSquare size={24} />
        </button>
    );
};

export default FloatingSupport;
