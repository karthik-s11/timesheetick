import { useNavigate } from "react-router-dom";
import { requestPasswordReset } from "../service/api/auth";
import React, {useState} from "react";

const ForgotPassword = () => {
    const navigate = useNavigate();
    const [email, setEmail] = useState("");
    const [message, setMessage] = useState("");
    const [error, setError] = useState("");

    const handleSubmit = async (e) => {
        e.preventDefault();

        if(!email) {
            setError("Email is required");
            return;
        }
        if (!/\S+@\S+\.\S+/.test(email)) {
            setError("Invalid email");
            return;
        }
        setError("");

        try {
            const res = await requestPasswordReset(email);

            if (res.status === "success"){
                setMessage("Reset link sent to your email");
            }else {
                setError(res.message || "Something went wrong")
            }

        }catch (err){
            setError("Server error");
        }

        
    };

    return (
        <div className="login-container">
            <div className="login-card">

                <form onSubmit={handleSubmit}>
                    <div className="input-group">
                        <label>Email Address</label>
                        <input type ="email"
                        placeholder="Enter your email"
                        value={email}
                        onChange={(e) => {  
                            setEmail(e.target.value);
                            setError("");
                        }}
                        className={`form-control ${error ? "error" : ""}`}
                    />
                    {error && <span className="error-text">{error}</span>}
            </div>

            <button type="submit" className="btn-SignIn">
                send Reset Link
            </button>
        </form>

        {message && (
            <p className="success-text">{message}</p>

        ) }

        <div className="forgot-password">
            <span onClick={() => navigate("/login")}>
                Back To Login
            </span>
        </div>
        </div>
        </div>


    );
};

export default ForgotPassword;