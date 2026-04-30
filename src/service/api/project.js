const BASE_URL = "https://timetracker-api-m8k7.onrender.com/api/projects";
const getToken = () => localStorage.getItem("token");

//COMMON FETCH HANDLER
console.log("Token:", getToken());
const handleResponse = async (res) => {
  if (res.status === 401) {
    console.error("Token expired or invalid");

    localStorage.removeItem("user");
    localStorage.removeItem("token");

    window.location.href = "/login"; 
    return;
  }

  const data = await res.json();

  if (!res.ok || data.status !== "success") {
    console.error("API ERROR:", data);
    throw new Error(data.message || "Something went wrong");
  }

  return data;
};



// GET ALL  PROJECTS
export const getProjects = async (page = 1, size = 100) => {
  const res = await fetch(`${BASE_URL}?page=${page}&size=${size}`,{
    headers: {
      Authorization: `Bearer ${getToken()}`
    }
  });
  const data = await handleResponse(res);
  return data.data.projects;
};

//GET PROJECT BY ID
export const getProjectById = async (id) => {
  const res = await fetch(`${BASE_URL}/${id}`, {
    headers: {
      Authorization: `Bearer ${getToken()}`
    }
  });
  const data = await handleResponse(res);
  return data.data;
};

//GET PROJECT MEMBERS
export const getProjectMembers = async (projectId) => {
  const res =await fetch (`${BASE_URL}/${projectId}/members`,{
    headers:{
    Authorization: `Bearer ${getToken()}`
    }
  });
  const data = await handleResponse(res);
  return data.data;
};

// CREATE PROJECT
export const createProject = async (payload) => {
  const res = await fetch (`${BASE_URL}`,{
    method: "POST",
    headers: {
      "Content-Type" : "application/json",
      Authorization: `Bearer ${getToken()}`
    },
    body: JSON.stringify(payload)
  });
  const data= await handleResponse(res);
  return data;
};

//UPDATE PROJECT
export const updateProject = async (id,payload) => {
  const res = await fetch (`${BASE_URL}/${id}`,{
    method: "PUT",
    headers: {
      "Content-Type" : "application/json",
      Authorization: `Bearer ${getToken()}`
    },
    body: JSON.stringify(payload)
  });
  const data = await handleResponse(res);
  return data;
};

//DELETE PROJECT
export const deleteProject = async (projectId) => {
  const res = await fetch(`${BASE_URL}/${projectId}`, {
    method: "DELETE",
    headers: {
      Authorization: `Bearer ${getToken()}`
    }
  });
  const data = await handleResponse(res);
  return data.data;
}

//ADD MEMBER TO PROJECT
export const addProjectMember = async (projectId, payload) => {
    const res = await fetch(`${BASE_URL}/${projectId}/members`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${getToken()}`
        },
        body: JSON.stringify(payload)
    });

    const data = await handleResponse(res);
    return data.data;
};

//REMOVE MEMBER FROM PROJECT
export const removeProjectMember = async (projectId, userId) => {
    const res = await fetch(`${BASE_URL}/${projectId}/members/${userId}`, {
        method: "DELETE",
        headers: {
            Authorization: `Bearer ${getToken()}`
        }
    });

    return await handleResponse(res);
};
