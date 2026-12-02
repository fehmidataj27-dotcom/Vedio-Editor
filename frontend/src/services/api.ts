import axios from 'axios';

export const API_BASE = 'http://127.0.0.1:8000/api';
export const WS_BASE = 'ws://127.0.0.1:8000/api/ws';

export const api = axios.create({
  baseURL: API_BASE,
});
