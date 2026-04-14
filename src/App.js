import React, { useState } from 'react';
import './styles/index.css';
import Layout from './components/Layout';
import Dashboard from './components/Dashboard';
import UserProvisioning from './components/UserProvisioning';
import Login from './components/Login';
import Approvals from './components/Approvals';
import TimeEntries from './components/TimeEntries';
import Project from './components/Project';
import Reports from './components/Reports';

function App() {
  const [user, setUser] = useState(() =>{
    const savedUser = localStorage.getItem("user");
    return savedUser ? JSON.parse(savedUser) : null;
  });
  const [activePage, setActivePage] = useState(() => {
    return localStorage.getItem("activePage") || "dashboard";
  });

  const handlePageChange = (page) => {
    setActivePage(page);
    localStorage.setItem("activePage",page);
  };

  const handleLogout = () => {
    localStorage.removeItem("user");
    localStorage.removeItem("activePage");
    setUser(null);
  };


  if (!user) return <Login onLoginSuccess={(data) => {
    setUser(data);
    setActivePage("dashboard");
    localStorage.setItem("user", JSON.stringify(data));
    localStorage.setItem("activePage", "dashboard");
  }} />;

  const renderPage = () => {
    switch(activePage) {
      case 'provisioning': 
      if (user.role === 'Admin' || user.role === 'Manager'){
        return <UserProvisioning user={user} />;
      }
      return <Dashboard user={user} setActivePage={handlePageChange} />;
      
      case 'approvals': return <Approvals currentUserRole={user.role}/>;

      case 'reports': return <Reports user={user} />;

      case 'entries': 
      if (user.role === 'Admin'){
        return <Dashboard user={user} setActivePage={handlePageChange}/>;
      }
      return <TimeEntries user={user} />;

      case 'projects': return <Project user={user}/>;

      default: return <Dashboard user={user} setActivePage={handlePageChange} />;
    }
  };

  return (
    <Layout 
      user={user} 
      activePage={activePage} 
      setActivePage={handlePageChange} 
      onLogout={handleLogout}
    >
        {renderPage()}
     </Layout>
   
  );
}

export default App;