import axios from 'axios';
import { API_BASE_URL } from '../config/api';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: { 'Content-Type': 'application/json' },
});

const auth = (token) => ({ headers: { Authorization: `Bearer ${token}` } });

export const apiService = {
  // Auth
  getNonce: (wallet) =>
    api.get(`/api/auth/wallet/nonce/?wallet=${wallet}`).then((r) => r.data),
  login: (wallet, signature) =>
    api.post('/api/auth/login/', { wallet, signature }).then((r) => r.data),
  refreshToken: (refresh) =>
    api.post('/api/auth/refresh/', { refresh }).then((r) => r.data),
  getMe: (token) =>
    api.get('/api/auth/me/', auth(token)).then((r) => r.data),

  // Medicines
  getMedicines: (params = {}) =>
    api.get('/api/medicines/', { params }).then((r) => r.data),
  getMedicine: (id) =>
    api.get(`/api/medicines/${id}/`).then((r) => r.data),
  createMedicine: (data, token) =>
    api.post('/api/medicines/', data, auth(token)).then((r) => r.data),
  updateMedicine: (id, data, token) =>
    api.put(`/api/medicines/${id}/`, data, auth(token)).then((r) => r.data),
  deleteMedicine: (id, token) =>
    api.delete(`/api/medicines/${id}/`, auth(token)).then((r) => r.data),

  // Search
  search: (q, limit = 50) =>
    api.get('/api/search/', { params: { q, limit } }).then((r) => r.data),

  // Batches
  getBatchHistory: (batchNumber) =>
    api.get(`/api/batches/${batchNumber}/history/`).then((r) => r.data),
  getBatchQR: (batchNumber) =>
    api.get(`/api/batches/${batchNumber}/qr/`).then((r) => r.data),

  // Records
  getRecords: (params = {}) =>
    api.get('/api/records/', { params }).then((r) => r.data),
  getRecordsByMedicine: (medicineId, params = {}) =>
    api.get(`/api/records/${medicineId}/`, { params }).then((r) => r.data),
  createRecord: (data, token) =>
    api.post('/api/records/', data, auth(token)).then((r) => r.data),

  // Blockchain
  getBlockchainStatus: (token = null) =>
    token
      ? api.get('/api/blockchain/status/', auth(token)).then((r) => r.data)
      : api.get('/api/blockchain/status/').then((r) => r.data),
  getBlockchainAudit: (params = {}) =>
    api.get('/api/blockchain/sync-audit/', { params }).then((r) => r.data),
  getBlockchainLot: (lotId) =>
    api.get(`/api/blockchain/lots/${lotId}/`).then((r) => r.data),
  getBlockchainLotHistory: (lotId) =>
    api.get(`/api/blockchain/lots/${lotId}/history/`).then((r) => r.data),
  getBlockchainEvents: (params = {}) =>
    api.get('/api/blockchain/events/', { params }).then((r) => r.data),

  // Role management
  listRoles: (token) =>
    api.get('/api/blockchain/roles/', auth(token)).then((r) => r.data),
  addRole: (data, token) =>
    api.post('/api/blockchain/roles/add/', data, auth(token)).then((r) => r.data),
  revokeRole: (data, token) =>
    api.post('/api/blockchain/roles/revoke/', data, auth(token)).then((r) => r.data),
  activateRole: (data, token) =>
    api.post('/api/blockchain/roles/activate/', data, auth(token)).then((r) => r.data),
};
