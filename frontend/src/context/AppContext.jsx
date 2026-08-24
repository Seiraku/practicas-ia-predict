import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, logInteraction } from "@/lib/api";
import { toast } from "sonner";

const AppContext = createContext(null);
export const useApp = () => useContext(AppContext);

export function AppProvider({ children }) {
  const [perfiles, setPerfiles] = useState([]);
  const [usuarioId, setUsuarioId] = useState(1);
  const [modo, setModo] = useState("predictive");
  const [config, setConfig] = useState({ sensibilidad: "equilibrado", personalizacion: true });
  const [guardadas, setGuardadas] = useState([]);
  const [comparacion, setComparacion] = useState([]);
  const [postulaciones, setPostulaciones] = useState([]);
  const [version, setVersion] = useState(0);

  const perfil = perfiles.find((p) => p.id === usuarioId);

  useEffect(() => {
    api.get("/profiles").then((r) => setPerfiles(r.data));
  }, [version]);

  const refresh = useCallback(async () => {
    const [g, c, p, s] = await Promise.all([
      api.get(`/saved/${usuarioId}`),
      api.get(`/compare/${usuarioId}`),
      api.get(`/applications/${usuarioId}`),
      api.get(`/settings/${usuarioId}`),
    ]);
    setGuardadas(g.data);
    setComparacion(c.data);
    setPostulaciones(p.data);
    setConfig({ sensibilidad: s.data.sensibilidad, personalizacion: s.data.personalizacion });
  }, [usuarioId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const bump = () => setVersion((v) => v + 1);

  const track = useCallback(
    (tipo, practica_id = null, detalle = null) =>
      logInteraction({ usuario_id: usuarioId, practica_id, tipo_interaccion: tipo, modo, detalle }),
    [usuarioId, modo]
  );

  const guardar = async (practicaId) => {
    await api.post("/saved", { usuario_id: usuarioId, practica_id: practicaId, modo });
    toast.success("Práctica guardada");
    await refresh();
    bump();
  };

  const eliminarGuardada = async (itemId) => {
    await api.delete(`/saved/${itemId}`);
    toast.success("Eliminada de guardadas");
    await refresh();
    bump();
  };

  const comparar = async (practicaId) => {
    try {
      await api.post("/compare", { usuario_id: usuarioId, practica_id: practicaId, modo });
      toast.success("Agregada a comparación");
      await refresh();
      bump();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "No se pudo agregar a comparación");
    }
  };

  const quitarComparacion = async (itemId) => {
    await api.delete(`/compare/${itemId}`);
    await refresh();
    bump();
  };

  const alternarComparacion = async (practicaId) => {
    const item = comparacion.find((c) => c.practica_id === practicaId);
    if (item) {
      await quitarComparacion(item.id);
      toast.success("Quitada de comparación");
    } else {
      await comparar(practicaId);
    }
  };

  const moverEstado = async (practicaId, destino) => {
    if (destino === "guardadas") await guardar(practicaId);
    if (destino === "comparacion") await comparar(practicaId);
    if (destino === "postulacion") await postular(practicaId);
    logInteraction({
      usuario_id: usuarioId, practica_id: practicaId,
      tipo_interaccion: "move_state", modo, detalle: destino,
    });
  };

  const postular = async (practicaId) => {
    await api.post("/applications", { usuario_id: usuarioId, practica_id: practicaId, modo });
    toast.success("Postulación registrada");
    await refresh();
    bump();
  };

  const enviarFeedback = async (practicaId, util) => {
    await api.post("/feedback", { usuario_id: usuarioId, practica_id: practicaId, util, modo });
    toast.success(util ? "Gracias, lo tendremos en cuenta" : "Ajustaremos tus recomendaciones");
    bump();
  };

  const actualizarConfig = async (next) => {
    const merged = { ...config, ...next, usuario_id: usuarioId };
    setConfig({ sensibilidad: merged.sensibilidad, personalizacion: merged.personalizacion });
    await api.put("/settings", merged);
    bump();
  };

  const cambiarModo = (nuevo) => {
    setModo(nuevo);
    logInteraction({ usuario_id: usuarioId, tipo_interaccion: "mode_change", modo: nuevo, detalle: nuevo });
  };

  const value = {
    perfiles, perfil, usuarioId, setUsuarioId, modo, cambiarModo, config, actualizarConfig,
    guardadas, comparacion, postulaciones, refresh, track, guardar, eliminarGuardada,
    comparar, quitarComparacion, alternarComparacion, moverEstado, postular, enviarFeedback, version, bump,
    estaGuardada: (id) => guardadas.some((g) => g.practica_id === id),
    enComparacion: (id) => comparacion.some((c) => c.practica_id === id),
    estaPostulada: (id) => postulaciones.some((a) => a.practica_id === id),
  };

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}
