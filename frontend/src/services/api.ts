import axios from 'axios';

const RAW_API = (import.meta as any).env?.VITE_API_URL?.replace(/\/+$/, '') || 'http://127.0.0.1:8000';
export const API_BASE = `${RAW_API}/api`;
export const WS_BASE = `${RAW_API.replace(/^http/, 'ws')}/api/ws`;

export const api = axios.create({
  baseURL: API_BASE,
});
