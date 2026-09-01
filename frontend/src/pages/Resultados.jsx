import { useState } from "react";
import { testApi, EXPORT_BASE, recorrido } from "@/lib/testApi";
import { Download, Lock, RefreshCw, ArrowLeft, Activity, PauseCircle } from "lucide-react";
import { toast } from "sonner";

const NOMBRE_VERSION = { manual: "Manual", predictive: "Predictiva" };

const Tabla = ({ headers, rows, testid }) => (
  <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white">
    <table className="w-full min-w-[640px] text-left text-sm" data-testid={testid}>
      <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
        <tr>{headers.map((h) => <th key={h} className="px-5 py-3">{h}</th>)}</tr>
      </thead>
      <tbody>
        {rows.map((r, i) => (
          <tr key={i} className="border-t border-slate-100">
            {r.map((c, j) => <td key={j} className="px-5 py-3 text-slate-700">{c}</td>)}
          </tr>
        ))}
      </tbody>
    </table>
  </div>
);

export default function Resultados() {
  const [codigo, setCodigo] = useState("");
  const [data, setData] = useState(null);
  const [cargando, setCargando] = useState(false);
  const [sesion, setSesion] = useState(null);

  const abrirSesion = async (sessionId) => {
    try {
      setSesion(await recorrido(sessionId, codigo));
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) {
      toast.error("No se pudo cargar el recorrido de la sesión");
    }
  };

  const cargar = async (cod = codigo) => {
    setCargando(true);
    try {
      const r = await testApi.get("/results", { headers: { "x-research-code": cod } });
      setData(r.data);
    } catch (e) {
      toast.error(e?.response?.status === 401 ? "Código de investigador inválido" : "No se pudieron cargar los resultados");
    } finally {
      setCargando(false);
    }
  };

  const descargar = (ruta) => {
    window.open(`${EXPORT_BASE}${ruta}?code=${encodeURIComponent(codigo)}`, "_blank");
  };

  if (!data) {
    return (
      <div className="min-h-screen bg-slate-50">
        <div className="mx-auto max-w-md px-4 py-24 sm:px-6">
          <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-slate-900 text-white">
            <Lock size={18} />
          </span>
          <h1 className="mt-6 font-heading text-3xl font-bold tracking-tight text-slate-900">
            Panel de Resultados Experimentales
          </h1>
          <p className="mt-3 text-sm text-slate-600">Ingresa el código de investigador para acceder.</p>
          <input
            data-testid="research-code-input"
            type="password"
            value={codigo}
            onChange={(e) => setCodigo(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && cargar()}
            placeholder="Código de acceso"
            className="mt-6 w-full rounded-xl border border-slate-200 px-4 py-3 text-sm outline-none transition-colors duration-200 focus:border-blue-600 focus:ring-2 focus:ring-blue-600/20"
          />
          <button
            data-testid="research-login-btn"
            onClick={() => cargar()}
            disabled={cargando}
            className="mt-4 w-full rounded-full bg-blue-700 px-6 py-3 text-sm font-semibold text-white transition-colors duration-200 hover:bg-blue-800 disabled:bg-slate-300"
          >
            Acceder
          </button>
        </div>
      </div>
    );
  }

  const { resumen, comparacion, participantes } = data;

  if (sesion) {
    const s = sesion.sesion;
    return (
      <div className="min-h-screen bg-slate-50">
        <div className="mx-auto max-w-6xl space-y-8 px-4 py-12 sm:px-6" data-testid="session-timeline-page">
          <button
            data-testid="back-to-results"
            onClick={() => setSesion(null)}
            className="inline-flex items-center gap-1.5 text-sm font-semibold text-blue-700 hover:text-blue-800"
          >
            <ArrowLeft size={15} /> Volver al panel
          </button>

          <div>
            <h1 className="font-heading text-4xl font-bold tracking-tight text-slate-900">
              Recorrido de {s.participant_id}
            </h1>
            <p className="mt-2 text-base text-slate-600">
              Versión {NOMBRE_VERSION[s.version]} · sesión {s.id.slice(0, 8)} · {sesion.total_eventos} eventos ·
              umbral de inactividad {sesion.umbral_inactividad} s
            </p>
          </div>

          <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              ["Tiempo total", `${s.total_duration_seconds ?? "—"} s`],
              ["Tiempo activo", `${s.total_active_seconds ?? "—"} s`],
              ["Inactividad", `${s.inactive_seconds ?? 0} s`],
              ["Pausas detectadas", sesion.pausas.length],
            ].map(([k, v]) => (
              <div key={k} className="rounded-2xl border border-slate-200 bg-white p-5">
                <p className="text-xs uppercase tracking-wide text-slate-500">{k}</p>
                <p className="mt-1 font-heading text-2xl font-semibold text-slate-900">{v}</p>
              </div>
            ))}
          </section>

          <section className="space-y-3">
            <h2 className="font-heading text-2xl font-semibold text-slate-800">Tareas</h2>
            <Tabla
              testid="table-session-tasks"
              headers={["Tarea", "Nombre", "Estado", "Total (s)", "Activo (s)", "Inactividad (s)", "Pausas", "Clics", "Navegación", "Errores", "Filtros"]}
              rows={sesion.tareas.map((t) => [
                `T${t.task_number}`, t.task_name, t.success ? "Completada" : t.status,
                t.duration_seconds ?? "—", t.active_seconds ?? "—", t.inactive_seconds ?? 0,
                t.inactivity_pauses ?? 0, t.clicks_count, t.navigation_count, t.error_attempts,
                (t.used_filters || []).join(", ") || "—",
              ])}
            />
          </section>

          <section className="space-y-3">
            <h2 className="font-heading text-2xl font-semibold text-slate-800">Paso a paso</h2>
            <ol className="space-y-2" data-testid="timeline-steps">
              {sesion.pasos.map((p) => (
                <li
                  key={p.id}
                  className={`flex flex-wrap items-center gap-3 rounded-xl border p-3.5 text-sm ${
                    p.es_inactividad ? "border-amber-200 bg-amber-50" : "border-slate-200 bg-white"
                  }`}
                >
                  <span className="w-16 shrink-0 font-mono text-xs text-slate-500">
                    +{Math.floor(p.segundo_relativo / 60)}:{String(p.segundo_relativo % 60).padStart(2, "0")}
                  </span>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-600">
                    T{p.task_number}
                  </span>
                  <span className="inline-flex items-center gap-1.5 font-medium text-slate-800">
                    {p.es_inactividad ? <PauseCircle size={14} className="text-amber-600" /> : <Activity size={14} className="text-blue-700" />}
                    {p.event_type}
                  </span>
                  <span className="text-slate-500">{p.screen}</span>
                  <span className="text-slate-600">
                    {Object.entries(p.metadata || {}).map(([k, v]) => `${k}: ${v}`).join(" · ")}
                  </span>
                  <span className="ml-auto text-xs text-slate-400">+{p.delta_segundos} s</span>
                </li>
              ))}
            </ol>
          </section>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <div className="mx-auto max-w-7xl space-y-10 px-4 py-12 sm:px-6 lg:px-8" data-testid="results-page">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="font-heading text-4xl font-bold tracking-tight text-slate-900">Panel de Resultados Experimentales</h1>
            <p className="mt-2 text-base text-slate-600">Prueba de usabilidad remota no moderada · UniPrácticas AI</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              data-testid="reload-results"
              onClick={() => cargar()}
              className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 transition-colors duration-200 hover:border-blue-600 hover:text-blue-700"
            >
              <RefreshCw size={14} /> Actualizar
            </button>
            <button
              data-testid="export-summary-csv"
              onClick={() => descargar("/export/summary.csv")}
              className="inline-flex items-center gap-2 rounded-full bg-blue-700 px-4 py-2.5 text-sm font-semibold text-white transition-colors duration-200 hover:bg-blue-800"
            >
              <Download size={14} /> CSV resumen por participante
            </button>
            <button
              data-testid="export-tasks-csv"
              onClick={() => descargar("/export/tasks.csv")}
              className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 transition-colors duration-200 hover:border-blue-600 hover:text-blue-700"
            >
              <Download size={14} /> CSV por tarea
            </button>
            <button
              data-testid="export-events-csv"
              onClick={() => descargar("/export/events.csv")}
              className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 transition-colors duration-200 hover:border-blue-600 hover:text-blue-700"
            >
              <Download size={14} /> CSV de eventos
            </button>
            <button
              data-testid="export-json"
              onClick={() => descargar("/export/results.json")}
              className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 transition-colors duration-200 hover:border-blue-600 hover:text-blue-700"
            >
              <Download size={14} /> JSON completo
            </button>
          </div>
        </div>

        <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4" data-testid="results-summary">
          {[
            ["Participantes", resumen.participantes],
            ["Pruebas completadas", resumen.completadas],
            ["Pruebas incompletas", resumen.incompletas],
            ["Tiempo total promedio", `${resumen.tiempo_total_promedio} s`],
          ].map(([k, v]) => (
            <div key={k} className="rounded-2xl border border-slate-200 bg-white p-5">
              <p className="text-xs uppercase tracking-wide text-slate-500">{k}</p>
              <p className="mt-1 font-heading text-3xl font-semibold text-slate-900">{v}</p>
            </div>
          ))}
        </section>

        <section className="space-y-4">
          <h2 className="font-heading text-2xl font-semibold text-slate-800">Métricas por tarea</h2>
          <Tabla
            testid="table-tasks"
            headers={["Tarea", "Nombre", "Intentos", "Saltadas", "Tiempo promedio (s)", "Tiempo activo (s)", "Inactividad (s)", "Tasa de éxito (%)", "Errores prom.", "Clics prom."]}
            rows={resumen.por_tarea.map((t) => [t.tarea, t.nombre, t.intentos, t.saltadas, t.tiempo_promedio, t.tiempo_activo_promedio, t.inactividad_promedio, t.tasa_exito, t.errores_promedio, t.clics_promedio])}
          />
        </section>

        <section className="space-y-4">
          <h2 className="font-heading text-2xl font-semibold text-slate-800">Comparación por versión</h2>
          <Tabla
            testid="table-comparison"
            headers={["Métrica", "Manual", "Predictiva"]}
            rows={[
              ["Participantes", ...comparacion.map((c) => c.participantes)],
              ["Pruebas completadas", ...comparacion.map((c) => c.completadas)],
              ["Tiempo total promedio (s)", ...comparacion.map((c) => c.tiempo_total_promedio)],
              ["Tiempo activo promedio (s)", ...comparacion.map((c) => c.tiempo_activo_total_promedio)],
              ["Inactividad promedio (s)", ...comparacion.map((c) => c.inactividad_promedio)],
              ...["T1", "T2", "T3", "T4", "T5"].map((t) => [`Tiempo ${t} (s)`, ...comparacion.map((c) => c.tiempo_por_tarea[t])]),
              ["Tasa de éxito (%)", ...comparacion.map((c) => c.tasa_exito)],
              ["Clics promedio", ...comparacion.map((c) => c.clics_promedio)],
              ["Navegaciones promedio", ...comparacion.map((c) => c.navegaciones_promedio)],
              ["Errores promedio", ...comparacion.map((c) => c.errores_promedio)],
              ["Tareas saltadas (total)", ...comparacion.map((c) => c.tareas_saltadas_total)],
              ["Tareas saltadas promedio", ...comparacion.map((c) => c.saltadas_promedio)],
              ["Filtros usados promedio", ...comparacion.map((c) => c.filtros_promedio)],
              ["Interacciones con recomendaciones", ...comparacion.map((c) => c.interacciones_recomendacion_promedio)],
              ["Prácticas guardadas promedio", ...comparacion.map((c) => c.guardadas_promedio)],
              ["Postulaciones promedio", ...comparacion.map((c) => c.postulaciones_promedio)],
            ]}
          />
        </section>

        <section className="space-y-4">
          <h2 className="font-heading text-2xl font-semibold text-slate-800">Detalle por participante</h2>
          <Tabla
            testid="table-participants"
            headers={["Participante", "Versión", "T1 (s)", "T2 (s)", "T3 (s)", "T4 (s)", "T5 (s)", "Total (s)", "Activo (s)", "Inactividad (s)", "Saltadas", "Estado", "Recorrido"]}
            rows={participantes.map((p) => [
              p.participant_id, NOMBRE_VERSION[p.version] || p.version,
              ...["T1", "T2", "T3", "T4", "T5"].map((t) =>
                p[t] == null ? "—" : p[`${t}_saltada`] ? `${p[t]} (saltada)` : p[t]
              ),
              p.total_segundos ?? "—", p.total_activo_segundos ?? "—", p.inactividad_segundos ?? 0,
              p.saltadas ?? 0,
              p.completada ? "Completada" : p.estado === "abandoned" ? "Abandonada" : "En curso",
              <button
                key="ver"
                data-testid={`view-session-${p.participant_id}`}
                onClick={() => abrirSesion(p.session_id)}
                className="rounded-full border border-slate-200 px-3 py-1.5 text-xs font-semibold text-blue-700 transition-colors duration-200 hover:border-blue-600 hover:bg-blue-50"
              >
                Ver recorrido
              </button>,
            ])}
          />
        </section>
      </div>
    </div>
  );
}
