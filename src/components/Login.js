
    import { useNavigate } from "react-router-dom";
    import React, {useState} from "react";
    import { loginUser } from "../service/api/auth";
    import Visibility from "@mui/icons-material/Visibility";
    import VisibilityOff  from "@mui/icons-material/VisibilityOff";

    const Login = ({onLoginSuccess}) => {
        const[identifier, setIdentifier] = useState("");
        const[password, setPassword]= useState("");
        const[showPassword, setShowPassword] = useState(false);
        const[loading, setLoading] = useState(false);
        const[errors, setErrors] = useState({});
        const navigate = useNavigate();
            
        
        const handleLogin = async(e) => {
            e.preventDefault();
            let newErrors ={};
            if (!identifier) {
                newErrors.identifier ="Email is required";
            }else if (!/\S+@\S+\.\S+/.test(identifier)){
                newErrors.identifier = "Invalid email";
            }

            if (!password){
                newErrors.password = "Password required"
            }

            if (Object.keys(newErrors).length > 0){
                setErrors(newErrors);
                return;
            }

            setErrors({});
            setLoading(true);

            try{
                const response = await loginUser(identifier, password);

                console.log("LOGIN RESPONSE:", response);

                const token = response.token;
                 
                if(token){
                    localStorage.setItem("token",token);
                    const userWithTimeZone = {
                        ...response,
                        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone
                    };
                    localStorage.setItem("user", JSON.stringify(userWithTimeZone));

                    
                    onLoginSuccess(userWithTimeZone);
                    navigate("/")
                } else {
                    throw new Error("Token not found")
                }
            

            } catch(error){
                console.error(error);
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
                            <label>Email address</label>
                            <input
                            type="identifier"
                            placeholder="Enter your email"
                            value={identifier}

                            onChange={(e)=> {
                                setIdentifier(e.target.value);
                                setErrors(prev => ({...prev,identifier: ""}));
                            }}
                            className={`form-control ${errors.identifier ? "error" : ""}`}
                          />
                          {errors.identifier &&(
                            <span className="error-text">{errors.identifier}</span>
                          )}
                      </div>

                        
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

                                    className={`form-control ${errors.password ? "error" : ""}`}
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
                    

                        <div className="forgot-password">
                            
                                <span onClick={() => navigate("/forgot-password")}>
                                    Forgot Password?
                                </span>    
                            
                        </div>   

                        <button type ="submit"  className="btn-SignIn" disabled={loading}>
                            {loading ? "Signing In..." :"Sign In"}
                        </button>
                    </form>

            
            </div>
            </div>
        );
    };
    export default Login;