const BASE_URL ="https://timetracker-api-m8k7.onrender.com/api/users";
const getToken = () => localStorage.getItem("token");

// get all users
export const getUsers = async () => {
    const res = await fetch(`${BASE_URL}?page=1&size=100`,{
        headers:{
            "Content-Type": "application/json",
            Authorization: `Bearer ${getToken()}`
        }
    });
    const data = await res.json();
    console.log("Users API:", data)
    return data;
};



// get current user
export const getCurrentUser = async () => {
    const res = await fetch(`${BASE_URL}/me`, {
        headers:{
            Authorization: `Bearer ${getToken()}`
        }
    });
    return await res.json();
};


// get user by id
export const getUserById = async (id) => {
    const res = await fetch(`${BASE_URL}/${id}`, {
        headers: {
            Authorization: `Bearer ${getToken()}`
        }
    });
    return await res.json();
}


// get all manager
export const getManagers =async () => {
    const res = await fetch(`${BASE_URL}/managers/list`, {
        headers:{
            Authorization: `Bearer ${getToken()}` 
        }
    });
    const data = await res.json();
    console.log("Managers API:", data);
    return data.data || [];
}

// create user
export const createUser = async (payload) => {
    const res = await fetch(`${BASE_URL}`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${getToken()}`
        },
        body: JSON.stringify(payload)
    });
    return await res.json();
};

//update user(full update)
export const updateUser = async (id, payload) => {
    const res = await fetch(`${BASE_URL}/${id}`, {
        method: "PUT",
        headers:{
            "Content-Type": "application/json",
            Authorization: `Bearer ${getToken()}`
        },
        body:JSON.stringify({
            name: payload.name,
            email:payload.email,
            username:payload.username || payload.name,
            parent_id:payload.manager ? Number(payload.manager) : null

        })
    });
    return await res.json();
};


//update roles
export const updateUserRoles = async (id , roles) => {
    const res = await fetch(`${BASE_URL}/${id}/roles`, {
        method: "PUT",
        headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${getToken()}`
        },
        body:JSON.stringify(roles)  //array of role IDs or objects based on backend

    }); 
    return await res.json();
};


// update my username
export const updateUserName = async (id, username) => {
    const res = await fetch(`${BASE_URL}/${id}`, {
        method: "PUT",
        headers: {
            "Content-Type":"application/json",
            Authorization: `Bearer ${getToken()}`
        },
        body:JSON.stringify({username:username})

    });
    return await res.json()
};


// Delete user
export const deleteUser = async (id) => {
    const res = await fetch(`${BASE_URL}/${id}`, {
        method: "DELETE",
        headers: {
            Authorization: `Bearer ${getToken()}`
        },
    });
    return await res.json();
};


// import users
export const importUsers =async (file) => {
    const formData = new FormData();
    formData.append("file", file);

    const res = await fetch(`${BASE_URL}/import`, {
        method: "POST",
        headers: {
            Authorization: `Bearer ${getToken()}`
        },
        body: formData
    });
    return await res.json();
};