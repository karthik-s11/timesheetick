

// Using Mock Api for now //
export const loginUser = async (email, password) => {
    const DEFAULT_PASSWORD = "Tickmarks@123";
    return new Promise((resolve, reject) => {
        setTimeout(() => {
            if (password !== DEFAULT_PASSWORD) {
                reject(new Error("Invalid email or password"));
                return;
            }
            
            if (email === "admin@tickmarks.com") {
                resolve({
                    token: "admin-token",
                    role: "Admin",
                    name: "Admin user"
                });
            }
           
            else if (email === "manager@tickmarks.com") {
                resolve({
                    token: "manager-token",
                    role: "Manager",
                    name: "Manager user"
                });
            }
            
            else if (email === "employee@tickmarks.com") {
                resolve({
                    token: "employee-token",
                    role: "Employee",
                    name: "Employee user"
                });
            }
            else {
                reject(new Error("Invalid email or password"));
            }
        }, 1000); 
    }); 
}; 