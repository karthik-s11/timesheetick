
    import React, {useState} from "react";
    import { loginUser } from "../service/api";
    import Visibility from "@mui/icons-material/Visibility";
    import VisibilityOff  from "@mui/icons-material/VisibilityOff";

    const Login = ({onLoginSuccess}) => {
        const[email, setEmail] = useState("");
        const[password, setPassword]= useState("");
        const[showPassword, setShowPassword] = useState(false);
        const[loading, setLoading] = useState(false);

        const[errors, setErrors] = useState({});
        const[forgotMode, setForgotMode] = useState(false);

        const handleLogin = async(e) => {
            e.preventDefault();
            let newErrors ={};
            if (!email) {
                newErrors.email ="Email is required";
            }else if (!/\S+@\S+\.\S+/.test(email)){
                newErrors.email = "Invalid email";
            }

            if (!forgotMode && !password){
                newErrors.password = "Password required"
            }

            if (Object.keys(newErrors).length > 0){
                setErrors(newErrors);
                return;
            }

            setErrors({});
            setLoading(true);
            try{
                if (forgotMode) {
                    alert ("Password reset link sent to your email!");
                }else {
                    const response = await loginUser(email,password);
                 
                if(response.token){
                    localStorage.setItem("token",response.token);

                    const userData = response.user || {
                        name: response.name,
                        role:response.role,
                        email:response.email
                    };
                    onLoginSuccess(userData);
                }
            }

            } catch(error){
                setErrors({
                    password:"Invalid email or password"
                });

            } finally {
                setLoading(false);
            }
        };

        return (
            <div className="login-container">
                <div className="login-card">
                    <div className="logo-section">
                        <img src ="https://tickmarks.net/wp-content/uploads/2021/06/Tickmarks_Logo.svg" 
                        alt="Tickmarks Logo" 
                        className="logo" />
                        <p className="Subtitle">Sign in to TimeTracker</p>
                    </div>   

                    <form onSubmit={handleLogin}> 
                        <div className="input-group">
                            <label>Email Address</label>
                            <input
                            type="email"
                            placeholder="Enter your email"
                            value={email}

                            onChange={(e)=> {
                                setEmail(e.target.value);
                                setErrors(prev => ({...prev,email: ""}));
                            }}
                            className={errors.email ? "input-error" : ""}
                          />
                          {errors.email &&(
                            <span className="error-text">{errors.email}</span>
                          )}
                      </div>

                        {!forgotMode && (
                            <div className="input-group">

                                <label>Password</label>
                                <div className="password-wrapper">
                                    <input type={showPassword ? "text" : "password"}
                                    placeholder="Enter your Password"
                                    value={password}

                                    onChange={(e)=> {
                                         setPassword(e.target.value);
                                         setErrors(prev => ({...prev, password: ""}));
                                        }}

                                    className={errors.password ? "input-error" : ""}
                                />
                                <span className="eye-icon"
                                onClick={()=> setShowPassword(!showPassword)}>
                                {showPassword ? <VisibilityOff/> : <Visibility/>} 
                                </span>
                            </div>

                            {errors.password && (
                            <span className="error-text">{errors.password}</span>
                           )}
                           </div>
                        )}

                        <div className="forgot-password">
                            {!forgotMode ? (
                                <span onClick={() => setForgotMode(true)}>
                                    Forgot Password?
                                </span>
                            ) : (
                                <span onClick={() => setForgotMode(false)}>
                                    Back to Login
                                </span>
                            )}
                        </div>   

                        <button type ="submit"  className="btn-SignIn" disabled={loading}>
                            {loading ? "Signing In..." : forgotMode ? "Send Reset Link" :"Sign In"}
                        </button>
                    </form>

            
            </div>
            </div>
        );
    };
    export default Login;