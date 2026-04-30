const BASE_URL = "https://timetracker-api-m8k7.onrender.com/api/time-entries";

const getToken = () => localStorage.getItem("token");

// COMMON FETCH HANDLER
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



// GET ALL TIME ENTRIES

export const getTimeEntries = async (page = 1, size = 100) => {
  const res = await fetch(`${BASE_URL}?page=${page}&size=${size}`, {
    headers: {
      Authorization: `Bearer ${getToken()}`
    }
  });

  const data = await handleResponse(res);
  return data.data.entries;
};



//  GET TIME ENTRY BY ID

export const getTimeEntryById = async (id) => {
  const res = await fetch(`${BASE_URL}/${id}`, {
    headers: {
      Authorization: `Bearer ${getToken()}`
    }
  });

  const data = await handleResponse(res);
  return data.data;
};



// CREATE TIME ENTRY

export const createTimeEntry = async (payload) => {
  const res = await fetch(`${BASE_URL}`, {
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



//  UPDATE TIME ENTRY

export const updateTimeEntry = async (id, payload) => {
  const res = await fetch(`${BASE_URL}/${id}`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${getToken()}`
    },
    body: JSON.stringify(payload)
  });

  const data = await handleResponse(res);
  return data.data;
};



//  DELETE TIME ENTRY

export const deleteTimeEntry = async (id) => {
  const res = await fetch(`${BASE_URL}/${id}`, {
    method: "DELETE",
    headers: {
      Authorization: `Bearer ${getToken()}`
    }
  });

  const data = await handleResponse(res);
  return data.data;
};



// APPROVE TIME ENTRY

export const approveTimeEntry = async (id) => {
  const res = await fetch(`${BASE_URL}/${id}/approve`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${getToken()}`
    }
  });

  const data = await handleResponse(res);
  return data.data;
};



// GET PENDING ENTRIES

export const getPendingEntries = async () => {
  const res = await fetch(
    `${BASE_URL}/pending/approvals?status=PENDING`,
    {
      headers: {
        Authorization: `Bearer ${getToken()}`
      }
    }
  );

  const data = await handleResponse(res);
  return data.data;
};



// RESUBMIT TIME ENTRY

export const resubmitTimeEntry = async (id, payload) => {
  const res = await fetch(`${BASE_URL}/${id}/resubmit`, {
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
