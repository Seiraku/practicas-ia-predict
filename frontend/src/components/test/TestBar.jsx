import { useEffect, useState } from "react";
import { Timer, Clock } from "lucide-react";

const fmt = (s) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;

const segundosDesde = (iso) => (iso ? Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 1000)) : 0);

export const TestBar = ({ estado, definicion, onSiguiente, onSaltar, mensaje, cargando }) => {
  const { sesion, tareas } = estado;
  const numero = sesion.current_task;
  const tarea = tareas.find((t) => t.task_number === numero);
  const total = definicion.length;
  const completadas = tareas.filter((t) => t.success).length;
  const progreso = Math.round((completadas / total) * 100);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    const i = setInterval(() => setTick((t) => t + 1), 1000);
    return () => clearInterval(i);
  }, []);

  const tiempoTarea = segundosDesde(tarea?.start_time) + tick * 0;
  const tiempoTotal = segundosDesde(sesion.start_time);
  const def = definicion.find((d) => d.numero === numero) || definicion[definicion.length - 1];
  const listo = sesion.status === "ready_to_finish";

  return (
    <div className="sticky top-0 z-40 border-b border-slate-200 bg-white/90 backdrop-blur-md" data-testid="test-bar">
      <div className="mx-auto max-w-6xl px-4 py-4 sm:px-6">
        <div className="flex flex-wrap items-center gap-4">
          <span className="rounded-full bg-blue-700 px-3 py-1 text-xs font-semibold text-white" data-testid="test-participant">
            {sesion.participant_id}
          </span>
          <span className="text-sm font-semibold text-slate-800" data-testid="test-task-indicator">
            {listo ? "Prueba lista para finalizar" : `Tarea ${numero} de ${total}`}
          </span>
          <span className="text-sm text-slate-600">{def?.nombre}</span>
          <span className="ml-auto flex items-center gap-4 text-sm text-slate-600">
            <span className="inline-flex items-center gap-1.5" data-testid="task-timer">
              <Timer size={14} className="text-blue-700" /> Tiempo de la tarea: {fmt(tiempoTarea)}
            </span>
            <span className="inline-flex items-center gap-1.5 text-slate-500" data-testid="total-timer">
              <Clock size={14} /> Tiempo total: {fmt(tiempoTotal)}
            </span>
          </span>
        </div>

        <div className="mt-3 flex items-center gap-3">
          <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-200">
            <div className="h-full rounded-full bg-blue-700 transition-[width] duration-300" style={{ width: `${progreso}%` }} />
          </div>
          <span className="text-xs font-semibold text-slate-500" data-testid="test-progress">{progreso}%</span>
        </div>

        <div className="mt-4 flex flex-wrap items-start gap-4 rounded-2xl border border-slate-200 bg-slate-50/70 p-4">
          <div className="flex-1">
            <h2 className="font-heading text-lg font-semibold text-slate-900" data-testid="task-title">{def?.titulo}</h2>
            <p className="mt-1 text-sm leading-relaxed text-slate-600" data-testid="task-instruction">{def?.instruccion}</p>
            <p className="mt-1 text-xs text-slate-500">{def?.ayuda}</p>
            {mensaje && (
              <p className="mt-3 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800" data-testid="task-validation-message">
                {mensaje}
              </p>
            )}
          </div>
          <button
            data-testid={listo ? "finish-test-btn" : "next-task-btn"}
            onClick={onSiguiente}
            disabled={cargando}
            className="rounded-full bg-blue-700 px-6 py-2.5 text-sm font-semibold text-white transition-colors duration-200 hover:bg-blue-800 disabled:bg-slate-300"
          >
            {listo ? "Finalizar prueba" : numero === definicion.length ? "Completar tarea 5" : "Siguiente tarea"}
          </button>
          {!listo && tiempoTarea >= (estado.skip_after_seconds || 60) && (
            <button
              data-testid="skip-task-btn"
              onClick={onSaltar}
              disabled={cargando}
              className="rounded-full border border-slate-300 px-5 py-2.5 text-sm font-medium text-slate-600 transition-colors duration-200 hover:border-slate-500 hover:text-slate-900 disabled:opacity-50"
            >
              Saltar esta tarea
            </button>
          )}
        </div>
      </div>
    </div>
  );
};
