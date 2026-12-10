import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api';

const api = axios.create({ baseURL: API_BASE });

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('mediquick_token');
  if (token) config.headers.Authorization = `Token ${token}`;
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('mediquick_token');
      if (window.location.pathname !== '/login') window.location.href = '/login';
    }
    return Promise.reject(error);
  },
);

export const authApi = {
  login: (username, password) => api.post('/auth/login/', { username, password }),
  logout: () => api.post('/auth/logout/'),
  profile: () => api.get('/auth/profile/'),
};

export const medicinesApi = {
  list: (params) => api.get('/medicines/', { params }),
  get: (id) => api.get(`/medicines/${id}/`),
  create: (data) => api.post('/medicines/', data),
  update: (id, data) => api.put(`/medicines/${id}/`, data),
  remove: (id) => api.delete(`/medicines/${id}/`),
  categories: () => api.get('/categories/', { params: { page_size: 100 } }),
};

export const batchesApi = {
  list: (params) => api.get('/batches/', { params }),
  get: (id) => api.get(`/batches/${id}/`),
  create: (data) => api.post('/batches/', data),
  update: (id, data) => api.put(`/batches/${id}/`, data),
  remove: (id) => api.delete(`/batches/${id}/`),
  suppliers: () => api.get('/suppliers/', { params: { page_size: 100 } }),
};

export const customersApi = {
  list: (params) => api.get('/customers/', { params }),
  get: (id) => api.get(`/customers/${id}/`),
  create: (data) => api.post('/customers/', data),
  update: (id, data) => api.put(`/customers/${id}/`, data),
  remove: (id) => api.delete(`/customers/${id}/`),
};

export const prescriptionsApi = {
  list: (params) => api.get('/prescriptions/', { params }),
  create: (data) => api.post('/prescriptions/', data),
  update: (id, data) => api.put(`/prescriptions/${id}/`, data),
  remove: (id) => api.delete(`/prescriptions/${id}/`),
  verify: (id) => api.post(`/prescriptions/${id}/verify/`),
  reject: (id) => api.post(`/prescriptions/${id}/reject/`),
};

export const ordersApi = {
  list: (params) => api.get('/orders/', { params }),
  get: (id) => api.get(`/orders/${id}/`),
  create: (data) => api.post('/orders/', data),
  setStatus: (id, status) => api.patch(`/orders/${id}/status/`, { status }),
};

export const analyticsApi = {
  dashboard: () => api.get('/analytics/dashboard/'),
  sales: (params) => api.get('/analytics/sales/', { params }),
  inventory: () => api.get('/analytics/inventory/'),
  expiry: () => api.get('/analytics/expiry/'),
  compliance: () => api.get('/analytics/compliance/'),
  holidays: (params) => api.get('/analytics/holidays/', { params }),
};

export default api;
