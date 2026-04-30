import { useLocation, useNavigate } from "react-router-dom";
import {resetPassword} from "../service/api/auth";
import React, {useState} from "react";


const ResetPassword = () => {
    const navigate = useNavigate();
    const location = useLocation();

    const queryParams = new URLSearchParams(location.search);
    const token = queryParams.get("token");

    const [password, setPassword] = useState("");
    const [confirmPassword, setConfirmPassword] = useState("");
    const [error, setError] = useState("");
    const [message, setMessage] = useState("");

    

    const handleSubmit = async (e) => {
        e.preventDefault();

        if (!password || !confirmPassword) {
            setError("All fields are required");
            return;
        }

        if (password !== confirmPassword) {
            setError("password does not match");
            return;
        }  

         if (!token) {
            setError("Invalid or expired link");
            return;
        }
        setError("");
         console.log("TOKEN:", token); 


        try {
            const res = await resetPassword(token,password);

            if(res.status === "success") {
                setMessage("Password reset successful");

                setTimeout(() => {
                    navigate("/login")
                    
                }, 1000);

            }else {
                setError(res.message || "Reset failed");
            }
        }catch (err) {
            setError("Server error");
        }    
    };
    

    return (
        <div className="login-container">
            <div className="login-card">

                <form onSubmit={handleSubmit}>
                    <div className="input-group">
                        <label>New Password</label>

                        <input type ="password"
                         className={`form-control ${error ? "error" : ""}`}
                        
                        placeholder="Enter new password"
                        value={password}
                        onChange={(e) => {
                            setPassword(e.target.value);
                            setError("");
                        }}
                        />
                    </div>

                    <div className="input-group">
                        <label>Confirm password</label>
                        <input type ="password"
                         className={`form-control ${error ? "error" : ""}`}
                         
                         placeholder="Confirm password"
                         value={confirmPassword}
                         onChange={(e) => {
                            setConfirmPassword(e.target.value);
                            setError("");
                        }}
                        />
                    </div>

                    {error && <span className="error-text">{error}</span>}

                    <button type ="submit" className="btn-SignIn">
                        Reset Password
                    </button>
                </form>

                {message && <span className="success-text">{message}</span>}

                <div className="forgot-password">
                    <span onClick={() => navigate("/login")}>
                        Back to Login
                    </span>
                </div>
            </div>
        </div>
    );
};

export default ResetPassword;




