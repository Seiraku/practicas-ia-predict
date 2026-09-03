import { useEffect, useState } from "react";
import { GraduationCap, ClipboardList, Timer, CheckCircle2 } from "lucide-react";
import { toast } from "sonner";
import { avanzar, crearSesion, finalizar, heartbeat, obtenerSesion, saltarTarea } from "@/lib/testApi";
import { TestBar } from "@/components/test/TestBar";
import { TestExplorer } from "@/components/test/TestExplorer";

const STORAGE_KEY = "uniprac_test_session";
const fmt = (s) => `${Math.floor((s || 0) / 60)} min ${String((s || 0) % 60).padStart(2, "0")} s`;

export default function Prueba() {
  const [estado, setEstado] = useState(null);
  const [codigo, setCodigo] = useState("");
  const [mensaje, setMensaje] = useState(null);
  const [pausa, setPausa] = useState(null);
  const [cargando, setCargando] = useState(false);

  useEffect(() => {
    const id = localStorage.getItem(STORAGE_KEY);
    if (id) {
      obtenerSesion(id)
        .then(setEstado)
        .catch(() => localStorage.removeItem(STORAGE_KEY));
    }
  }, []);

  useEffect(() => {
    if (!estado || estado.sesion.completed) return;
    const sid = estado.sesion.id;
    const ping = async () => {
      if (document.visibilityState !== "visible") return;
      const r = await heartbeat(sid);
      if (r?.inactividad_detectada) {
        setPausa(r.inactividad_detectada);
        const e = await obtenerSesion(sid);
        setEstado(e);
      }
    };
    const i = setInterval(ping, 20000);
    document.addEventListener("visibilitychange", ping);
    return () => {
      clearInterval(i);
      document.removeEventListener("visibilitychange", ping);
    };
  }, [estado]);

  const refrescar = async () => {
    const previa = estado?.sesion?.inactive_seconds || 0;
    const e = await obtenerSesion(estado.sesion.id);
    setEstado(e);
    const nueva = e.sesion.inactive_seconds || 0;
    if (nueva > previa) setPausa(nueva - previa);
    return e;
  };

  const comenzar = async () => {
    const rol = codigo.trim().toUpperCase();
    if (!/^\d{6,12}-?[\dK]?$/.test(rol)) {
      setMensaje("Ingresa tu ROL USM para comenzar (por ejemplo: 202073015-4).");
      return;
    }
    setCargando(true);
    setMensaje(null);
    try {
      const e = await crearSesion({ participant_id: rol });
      localStorage.setItem(STORAGE_KEY, e.sesion.id);
      setEstado(e);
    } finally {
      setCargando(false);
    }
  };

  const siguiente = async () => {
    setCargando(true);
    setMensaje(null);
    try {
      if (estado.sesion.status === "ready_to_finish") {
        const e = await finalizar(estado.sesion.id);
        setEstado(e);
      } else {
        const e = await avanzar(estado.sesion.id);
        setEstado(e);
      }
    } catch (err) {
      const detalle = err?.response?.data?.detail || "Debes completar correctamente la tarea actual antes de continuar.";
      setMensaje(detalle);
      toast.error(detalle);
    } finally {
      setCargando(false);
    }
  };

  const saltar = async () => {
    setCargando(true);
    setMensaje(null);
    try {
      const e = await saltarTarea(estado.sesion.id);
      setEstado(e);
      toast.info("Tarea saltada. Queda registrada en los resultados.");
    } catch (err) {
      const detalle = err?.response?.data?.detail || "No se pudo saltar la tarea";
      setMensaje(detalle);
      toast.error(detalle);
    } finally {
      setCargando(false);
    }
  };

  const nuevaSesion = () => {
    localStorage.removeItem(STORAGE_KEY);
    setEstado(null);
    setMensaje(null);
    setCodigo("");
  };

  // ---------- pantalla inicial ----------
  if (!estado) {
    return (
      <div className="min-h-screen bg-slate-50">
        <div className="mx-auto max-w-3xl px-4 py-16 sm:px-6">
          <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-blue-700 text-white">
            <GraduationCap size={20} strokeWidth={1.8} />
          </span>
          <h1 className="mt-6 font-heading text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl" data-testid="test-intro-title">
            Prueba de Usabilidad
          </h1>
          <p className="mt-5 text-base leading-relaxed text-slate-600">
            Durante esta prueba deberás realizar una serie de actividades relacionadas con la búsqueda de
            prácticas profesionales. Lee cuidadosamente las instrucciones de cada tarea y complétala antes de
            continuar. El sistema registrará automáticamente el tiempo y algunas acciones realizadas durante
            la interacción.
          </p>

          <ul className="mt-8 space-y-3">
            {[
              [ClipboardList, "Realizarás 4 tareas guiadas, una después de la otra."],
              [Timer, "El tiempo de cada tarea y el tiempo total se registran automáticamente."],
              [CheckCircle2, "No existen respuestas correctas o incorrectas fuera de las instrucciones de cada tarea."],
            ].map(([Icon, texto]) => (
              <li key={texto} className="flex items-start gap-3 rounded-2xl border border-slate-200 bg-white p-4">
                <Icon size={18} className="mt-0.5 shrink-0 text-blue-700" strokeWidth={1.7} />
                <span className="text-sm leading-relaxed text-slate-700">{texto}</span>
              </li>
            ))}
          </ul>

          <div className="mt-8">
            <label className="block max-w-sm">
              <span className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-slate-500">
                ROL USM <span className="text-rose-600">*</span>
              </span>
              <input
                data-testid="participant-code-input"
                value={codigo}
                onChange={(e) => setCodigo(e.target.value)}
                placeholder="Ej: 202073015-4"
                className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm outline-none transition-colors duration-200 focus:border-blue-600 focus:ring-2 focus:ring-blue-600/20"
              />
              <span className="mt-1.5 block text-xs text-slate-500">
                Se usa únicamente para vincular esta prueba con tu respuesta a la encuesta SUS.
              </span>
            </label>
            {mensaje && (
              <p className="mt-3 max-w-sm rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800" data-testid="intro-validation-message">
                {mensaje}
              </p>
            )}
            <p className="mt-4 text-xs text-slate-500">
              La configuración del sistema se asigna automáticamente de forma equilibrada entre los
              participantes.
            </p>
          </div>

          <button
            data-testid="start-test-btn"
            onClick={comenzar}
            disabled={cargando}
            className="mt-8 w-full rounded-full bg-blue-700 px-8 py-4 text-base font-semibold text-white transition-colors duration-200 hover:bg-blue-800 disabled:bg-slate-300"
          >
            Comenzar prueba
          </button>
          <p className="mt-4 text-xs leading-relaxed text-slate-500">
            No se solicita información personal sensible. Durante la prueba trabajarás con un perfil
            académico de referencia (Estudiante de Prueba · Ingeniería en Informática · UX/UI Developer),
            cuyas habilidades e intereses podrás ajustar cuando la tarea lo indique. Todos los datos
            registrados se utilizan únicamente para fines de investigación de una memoria de título: se
            emplean solo para comparar los resultados de esta prueba con las respuestas de la encuesta SUS,
            y no serán utilizados para ningún otro propósito ni compartidos sin tu consentimiento previo.
          </p>
        </div>
      </div>
    );
  }

  // ---------- pantalla final ----------
  if (estado.sesion.completed) {
    const total = estado.sesion.total_duration_seconds;
    return (
      <div className="min-h-screen bg-slate-50">
        <div className="mx-auto max-w-2xl px-4 py-20 sm:px-6" data-testid="test-completed">
          <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-600 text-white">
            <CheckCircle2 size={22} />
          </span>
          <h1 className="mt-6 font-heading text-4xl font-bold tracking-tight text-slate-900">Prueba completada</h1>
          <p className="mt-4 text-base leading-relaxed text-slate-600">
            Has completado todas las tareas de la prueba. Gracias por tu participación.
          </p>
          <p className="mt-3 rounded-2xl border border-blue-200 bg-blue-50 p-4 text-sm leading-relaxed text-blue-900" data-testid="sus-notice">
            Para finalizar tu participación, realiza la encuesta de satisfacción SUS indicada por el
            investigador.
          </p>
          <div className="mt-8 grid gap-4 sm:grid-cols-3">
            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <p className="text-xs uppercase tracking-wide text-slate-500">Tareas completadas</p>
              <p className="mt-1 font-heading text-2xl font-semibold text-slate-900" data-testid="final-completed">
                {estado.tareas.filter((t) => t.success).length} de {estado.tareas.length}
              </p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <p className="text-xs uppercase tracking-wide text-slate-500">Tiempo total</p>
              <p className="mt-1 font-heading text-2xl font-semibold text-slate-900" data-testid="final-total-time">{fmt(total)}</p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <p className="text-xs uppercase tracking-wide text-slate-500">Participante</p>
              <p className="mt-1 font-heading text-2xl font-semibold text-slate-900">{estado.sesion.participant_id}</p>
            </div>
          </div>
          <button
            data-testid="new-session-btn"
            onClick={nuevaSesion}
            className="mt-8 rounded-full bg-blue-700 px-6 py-3 text-sm font-semibold text-white transition-colors duration-200 hover:bg-blue-800"
          >
            Finalizar
          </button>
        </div>
      </div>
    );
  }

  // ---------- prueba en curso ----------
  return (
    <div className="min-h-screen bg-slate-50" data-testid="test-runner">
      <TestBar
        estado={estado}
        definicion={estado.tareas_definicion}
        onSiguiente={siguiente}
        onSaltar={saltar}
        mensaje={mensaje}
        cargando={cargando}
      />
      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
        {pausa && (
          <div
            data-testid="inactivity-notice"
            className="mb-6 flex flex-wrap items-center gap-3 rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900"
          >
            <span>
              Detectamos una pausa de {Math.floor(pausa / 60)} min {pausa % 60} s. Ese tiempo se registra
              aparte y no se contará como tiempo de trabajo en la tarea.
            </span>
            <button
              data-testid="dismiss-inactivity"
              onClick={() => setPausa(null)}
              className="ml-auto rounded-full border border-amber-300 px-3 py-1 text-xs font-semibold transition-colors duration-200 hover:bg-amber-100"
            >
              Entendido
            </button>
          </div>
        )}
        <TestExplorer estado={estado} onEstado={refrescar} />
      </main>
      <footer className="border-t border-slate-200 bg-white py-6">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-4 px-4 text-xs text-slate-500 sm:px-6">
          <span>Sesión {estado.sesion.id.slice(0, 8)} · perfil experimental de referencia</span>
          {estado.sesion.inactive_seconds > 0 && (
            <span data-testid="inactivity-total">Inactividad registrada: {estado.sesion.inactive_seconds} s</span>
          )}
        </div>
      </footer>
    </div>
  );
}
