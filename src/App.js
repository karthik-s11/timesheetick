import { BrowserRouter, Routes, Route, Navigate, useNavigate } from 'react-router-dom';
import React, { useState } from 'react';
import Login from './components/Login';
import ForgotPassword from './components/ForgotPassword';
import ResetPassword from './components/ResetPassword';
import VerifyEmail from './components/VerifyEmail';

import './styles/index.css';
import Layout from './components/Layout';
import Dashboard from './components/Dashboard';
import UserProvisioning from './components/UserProvisioning';
import Approvals from './components/Approvals';
import TimeEntries from './components/TimeEntries';
import Project from './components/Project';
import Reports from './components/Reports';



function App() {
  const [user, setUser] = useState(() =>{
    const savedUser = localStorage.getItem("user");
    return savedUser ? JSON.parse(savedUser) : null;
  });
  

  const handleLogout = () => {
    localStorage.removeItem("user");
    localStorage.removeItem("activePage");
    setUser(null);
  };


  if (!user) {
    return (
      <BrowserRouter>
      <Routes>
        <Route path="/" 
        element={
          <Login onLoginSuccess={(data) => {
            setUser(data);
            localStorage.setItem("user",JSON.stringify(data));
          }}
          />
        }
        />

        <Route path="/login"
        element={
          <Login onLoginSuccess={(data) =>{
            setUser(data);
            localStorage.setItem("user",JSON.stringify(data));
          }}
          />
        }
        />
        {/*Auth Routes*/}
        <Route path="/forgot-password" element={<ForgotPassword/>}/>
        <Route path="/reset-password" element={<ResetPassword/>}/>
        <Route path="reset-password/:token" element={<ResetPassword/>}/>
        <Route path="/verify-email" element={<VerifyEmail/>}/>

        <Route path="*" element={<Navigate to="/"/>}/>

      </Routes>
      </BrowserRouter>
    );
  }

  return (
    <BrowserRouter>
    <Layout user={user} onLogout={handleLogout}>
      <Routes>

        {/*Dashboard*/}

        <Route path="/" element={<Dashboard user={user}/>}/>

        {/*UserProvisioning*/}

        <Route path="/users" element={
          user?.role === "Admin"
          ? <UserProvisioning user={user}/>
          :<Navigate to="/"/>
        }
        />
        
        <Route path="/projects" element={<Project user={user}/>}/>
        <Route path="/reports" element={<Reports user={user}/>}/>
        <Route path="/approvals" element={<Approvals currentUserRole={user.role}/>}/>  
        <Route path="/entries" element={<TimeEntries user={user}/>}/>

        <Route path="*" element={<Navigate to="/"/>}/>

      </Routes>
    </Layout>
    </BrowserRouter>
  );
}

  
export default App;