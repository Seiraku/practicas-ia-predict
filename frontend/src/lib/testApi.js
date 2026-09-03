import axios from "axios";

const API = `${process.env.REACT_APP_BACKEND_URL}/api/test`;

export const testApi = axios.create({ baseURL: API });

export const crearSesion = (body) => testApi.post("/sessions", body).then((r) => r.data);
export const obtenerSesion = (id) => testApi.get(`/sessions/${id}`).then((r) => r.data);
export const registrarEvento = (id, event_type, screen, metadata = {}) =>
  testApi.post(`/sessions/${id}/events`, { event_type, screen, metadata }).catch(() => null);
export const listarPracticas = (id, params) =>
  testApi.get(`/sessions/${id}/practices`, { params }).then((r) => r.data);
export const detallePractica = (id, pid) =>
  testApi.get(`/sessions/${id}/practices/${pid}`).then((r) => r.data);
export const seleccionar = (id, practica_id, origen) =>
  testApi.post(`/sessions/${id}/select`, { practica_id, origen }).then((r) => r.data);
export const compararPractica = (id, practica_id) =>
  testApi.post(`/sessions/${id}/compare`, { practica_id }).then((r) => r.data);
export const guardarPractica = (id, practica_id, origen) =>
  testApi.post(`/sessions/${id}/saved`, { practica_id, origen }).then((r) => r.data);
export const editarPerfilSesion = (id, campo, valor, accion = "add") =>
  testApi.post(`/sessions/${id}/profile`, { campo, valor, accion }).then((r) => r.data);
export const postularPractica = (id, practica_id, origen) =>
  testApi.post(`/sessions/${id}/apply`, { practica_id, origen }).then((r) => r.data);
export const avanzar = (id) => testApi.post(`/sessions/${id}/advance`).then((r) => r.data);
export const finalizar = (id) => testApi.post(`/sessions/${id}/finish`).then((r) => r.data);
export const saltarTarea = (id) => testApi.post(`/sessions/${id}/skip`).then((r) => r.data);
export const heartbeat = (id) => testApi.post(`/sessions/${id}/heartbeat`).then((r) => r.data).catch(() => null);
export const recorrido = (id, code) =>
  testApi.get(`/sessions/${id}/timeline`, { headers: { "x-research-code": code } }).then((r) => r.data);
export const EXPORT_BASE = API;
