import { useAuthStore } from '@/stores/auth-store';

const API_BASE = "https://timetracker-api-m8k7.onrender.com/api";

export class ApiError extends Error {
  statusCode: number;
  constructor(message: string, statusCode: number) {
    super(message);
    this.statusCode = statusCode;
  }
}

async function request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  const token = useAuthStore.getState().token;
  const headers: HeadersInit = { 'Content-Type': 'application/json', ...options.headers };
  if (token) { (headers as Record<string, string>)['Authorization'] = `Bearer ${token}`; }
  
  const url = `${API_BASE}${endpoint}`;
  const response = await fetch(url, { ...options, headers });
  const data = await response.json();

  if (!response.ok) {
    throw new ApiError(data.detail || data.message || 'An error occurred', response.status);
  }
  return data;
}

export const api = {
  get: <T>(endpoint: string) => request<T>(endpoint, { method: 'GET' }),
  post: <T>(endpoint: string, body?: unknown) => request<T>(endpoint, { method: 'POST', body: body ? JSON.stringify(body) : undefined }),
  put: <T>(endpoint: string, body?: unknown) => request<T>(endpoint, { method: 'PUT', body: body ? JSON.stringify(body) : undefined }),
  delete: <T>(endpoint: string) => request<T>(endpoint, { method: 'DELETE' }),
};

export const authApi = {
  login: async (email: string, password: string) => {
    const result = await api.post<{ access_token: string; user: any }>('/auth/login', { email, password });
    return {
      profile: {
        id: result.user.id,
        name: `${result.user.first_name} ${result.user.last_name}`,
        email: result.user.email,
        roles: result.user.roles.map((r: any) => ({ id: r.id, value: r.name }))
      },
      token: result.access_token
    };
  },
  me: async () => {
    const user = await api.get<any>('/auth/me');
    return {
      id: user.id,
      name: `${user.first_name} ${user.last_name}`,
      email: user.email,
      roles: user.roles.map((r: any) => ({ id: r.id, value: r.name }))
    };
  }
};

export const projectsApi = {
  list: async () => {
    const projects = await api.get<any[]>('/projects');
    return { projects: projects.map(p => ({ id: p.id, name: p.name, code: p.code, status: p.is_active })) };
  },
  create: (data: { name: string; code: string }) => api.post<any>('/projects', data)
};

export const timeEntriesApi = {
  list: (params?: any) => api.get<any[]>('/time-entries'),
  create: (data: any) => api.post<any>('/time-entries', data)
};



