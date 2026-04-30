import React, {useEffect, useState} from "react";
import { useSearchParams, useNavigate } from "react-router-dom";
import {verifyEmail} from "../service/api/auth";



const VerifyEmail = () => {
    const [status, setStatus] = useState("Verifying");
    const [loading, setLoading] = useState(true);
    const [searchParams] = useSearchParams();
    const navigate = useNavigate();

    useEffect(() => {
        const handleVerification = async () => {
            const token = searchParams.get("token");

            if (!token) {
                setStatus("Invalid or expired verification link");
                setLoading(false);
                return;
            }

            try {
                await verifyEmail(token);

                setStatus("Email verified successfully");
                setLoading(false);

                setTimeout(() => {
                    navigate("/login");
                },2000);

            }catch (error) {
                setStatus(error.message || "Verification failed");
                setLoading(false);
            }
        };
        handleVerification();
    }, [searchParams, navigate]);
        

    return (
        <div className="login-container">
            <div className="login-card">
                {loading ? (
                    <p>Verifying your email...</p>
                ) : (
                    <p>{status}</p>
                )}
                
        
                <div className="forgot-password">
                    <span onClick={() => navigate("/login")}>
                        Go to Login
                    </span>
                </div>
            </div>
        </div>
    );
};

export default VerifyEmail;