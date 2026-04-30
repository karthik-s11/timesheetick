
//Authentication Login
export const loginUser =async (identifier, password) => {
    try {
        const response = await fetch(
            "https://timetracker-api-m8k7.onrender.com/api/auth/login",
            {
                method:"POST",
                headers: {
                    "Content-Type":"application/json"
                },
                body:JSON.stringify({
                    identifier, 
                    password
                })
            }
        );
        const result = await response.json();
        
        if (result.status === "success") {
            return {
                id: result.data.profile.id, 
                token: result.data.token,
                name: result.data.profile.name,
                identifier: result.data.profile.identifier,
                role: result.data.profile.roles[0]?.value || "Employee"
            };
        }

        else {
            throw new Error(result.message || "Login failed");
            
        }
    }catch (error) {
        throw new Error(error.message || "Something went wrong");
    }

};

// Request password reset

export const requestPasswordReset =async (email) => {
    try {
        const res = await fetch(
            "https://timetracker-api-m8k7.onrender.com/api/auth/request-password-reset",
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({email})
            }
        );
        return await res.json();
    } catch(error) {
        throw new Error("Failed to send reset link");
    }
};


// Reset password
export const resetPassword = async (token,password) => {
    try {
        const res = await fetch(
            "https://timetracker-api-m8k7.onrender.com/api/auth/reset-password",
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({token, new_password:password})
            }
        );
        return await res.json();
    }catch (error) {
        throw new Error("Reset failed");
    }
};


// verify email
export const verifyEmail = async (token) => {
    try {
        const res = await fetch(
            `https://timetracker-api-m8k7.onrender.com/api/auth/verify-email?token=${token}`,
            {
                method: "GET"
            }

        );
        const result = await res.json();

        if (result.status === "success") {
            return result;  
        } else {
            throw new Error(result.message || "verification failed");
        }
    } catch (error) {
        throw new Error(error.message || "Something went wrong");
    }
};
