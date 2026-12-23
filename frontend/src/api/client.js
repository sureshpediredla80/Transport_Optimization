import axios from 'axios'

const rawApiUrl = (import.meta.env.VITE_API_URL || '').trim().replace(/\/+$/, '')

const api = axios.create({
  baseURL: rawApiUrl ? `${rawApiUrl}/api/v1` : '/api/v1',
  timeout: 30000,
})

export function extractErrorMessage(err) {
  return (
    err?.response?.data?.error?.message ||
    err?.response?.data?.detail ||
    err?.message ||
    'Request failed'
  )
}

export const transitApi = {
  // Health & Dashboard
  getHealth: () => api.get('/health').then(r => r.data),
  getDashboardStats: () => api.get('/dashboard/stats').then(r => r.data),
  getAlerts: (params) => api.get('/alerts', { params }).then(r => r.data),
  getScenarios: () => api.get('/scenarios').then(r => r.data),
  getMapTopology: () => api.get('/map/topology').then(r => r.data),

  // Stops
  getStops: (params) => api.get('/stops', { params }).then(r => r.data),
  createStop: (data) => api.post('/stops', data).then(r => r.data),

  // Routes
  getRoutes: (params) => api.get('/routes', { params }).then(r => r.data),
  createRoute: (data) => api.post('/routes', data).then(r => r.data),
  updateRoute: (id, data) => api.put(`/routes/${id}`, data).then(r => r.data),
  deleteRoute: (id) => api.delete(`/routes/${id}`).then(r => r.data),

  // Buses
  getBuses: (params) => api.get('/buses', { params }).then(r => r.data),
  createBus: (data) => api.post('/buses', data).then(r => r.data),
  updateBus: (id, data) => api.put(`/buses/${id}`, data).then(r => r.data),
  patchBusStatus: (id, status) => api.patch(`/buses/${id}/status`, { status }).then(r => r.data),
  deleteBus: (id) => api.delete(`/buses/${id}`).then(r => r.data),

  // Demand & ML Forecasting
  getDemand: (params) => api.get('/demand', { params }).then(r => r.data),
  getDemandSummary: (params) => api.get('/demand/summary', { params }).then(r => r.data),
  trainForecast: (data) => api.post('/forecast/train', data).then(r => r.data),
  getForecastModels: () => api.get('/forecast/models').then(r => r.data),
  getForecastDemand: (params) => api.get('/forecast/demand', { params }).then(r => r.data),

  // Dynamic Fleet Allocation (OR-Tools)
  optimizeFleet: (data) => api.post('/optimize/fleet', data).then(r => r.data),
  applyOptimizationRun: (runId) => api.post(`/optimize/runs/${runId}/apply`).then(r => r.data),
  getAllocationRuns: (params) => api.get('/allocations', { params }).then(r => r.data),
  getAllocationRun: (id) => api.get(`/allocations/${id}`).then(r => r.data),

  // Simulation
  getSimulationPresets: () => api.get('/simulation/presets').then(r => r.data),
  runSimulation: (data) => api.post('/simulation/run', data).then(r => r.data),
  getSimulationSessions: () => api.get('/simulation/sessions').then(r => r.data),
}
