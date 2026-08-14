import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useApp } from "@/context/AppContext";
import { Slider } from "@/components/ui/slider";
import { Switch } from "@/components/ui/switch";
import { RotateCcw, Activity } from "lucide-react";
import { toast } from "sonner";

const NIVELES = ["exploratorio", "equilibrado", "preciso"];
const ETIQUETAS = {
  exploratorio: "Prioriza mostrarte oportunidades distintas a tu perfil habitual.",
  equilibrado: "Combina similitud con tu perfil y descubrimiento de nuevas áreas.",
  preciso: "Prioriza la coincidencia estricta con tu perfil, habilidades e intereses.",
};

const colorConfianza = (c) =>
  c === "Confianza alta"
    ? "border-emerald-200 bg-emerald-50 text-emerald-700"
    : c === "Confianza media"
    ? "border-amber-200 bg-amber-50 text-amber-700"
    : "border-slate-200 bg-slate-100 text-slate-600";

export default function Perfil() {
  const { perfil, usuarioId, config, actualizarConfig, version, bump } = useApp();
  const [signals, setSignals] = useState(null);
  const [metrics, setMetrics] = useState(null);

  useEffect(() => {
    Promise.all([api.get(`/profile/${usuarioId}/signals`), api.get(`/metrics/${usuarioId}`)]).then(([s, m]) => {
      setSignals(s.data);
      setMetrics(m.data);
    });
  }, [usuarioId, version]);

  const idx = Math.max(0, NIVELES.indexOf(config.sensibilidad));

  const reiniciar = async () => {
    await api.post(`/reset/${usuarioId}`);
    toast.success("Historial de interacciones reiniciado");
    bump();
  };

  return (
    <div className="space-y-8" data-testid="perfil-page">
      <div>
        <h1 className="font-heading text-4xl font-bold tracking-tight text-slate-900">Perfil y configuración de IA</h1>
        <p className="mt-3 max-w-2xl text-base text-slate-600">
          Ajusta cómo el sistema personaliza tus recomendaciones y revisa lo que ha aprendido de tus interacciones.
        </p>
      </div>

      <section className="rounded-2xl border border-slate-200 bg-white p-7" data-testid="profile-data">
        <h2 className="font-heading text-2xl font-semibold text-slate-800">{perfil?.nombre}</h2>
        <div className="mt-5 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {[
            ["Carrera", perfil?.programa],
            ["Mención", perfil?.mencion],
            ["Año", `${perfil?.ano}º año`],
            ["Especialidad", perfil?.especialidad],
          ].map(([k, v]) => (
            <div key={k}>
              <p className="text-xs uppercase tracking-wide text-slate-500">{k}</p>
              <p className="mt-1 text-sm text-slate-800">{v}</p>
            </div>
          ))}
        </div>
        <div className="mt-6 grid gap-6 sm:grid-cols-2">
          <div>
            <p className="text-xs uppercase tracking-wide text-slate-500">Habilidades</p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {(perfil?.habilidades || []).map((h) => (
                <span key={h} className="rounded-full bg-slate-100 px-2.5 py-1 text-xs text-slate-700">{h}</span>
              ))}
            </div>
          </div>
          <div>
            <p className="text-xs uppercase tracking-wide text-slate-500">Intereses</p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {(perfil?.intereses || []).map((h) => (
                <span key={h} className="rounded-full border border-blue-100 bg-blue-50 px-2.5 py-1 text-xs text-blue-800">{h}</span>
              ))}
            </div>
          </div>
        </div>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-7" data-testid="learned-section">
        <h2 className="font-heading text-2xl font-semibold text-slate-800">Qué aprendió el sistema sobre ti</h2>
        <div className="mt-5 grid gap-4 md:grid-cols-2">
          {(signals?.aprendizajes || []).map((a) => (
            <div key={a.titulo} className="rounded-xl border border-slate-100 bg-slate-50/60 p-5">
              <div className="flex items-start justify-between gap-3">
                <h3 className="font-heading text-base font-medium text-slate-800">{a.titulo}</h3>
                <span className={`shrink-0 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${colorConfianza(a.confianza)}`}>
                  {a.confianza}
                </span>
              </div>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">{a.detalle}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-7" data-testid="algorithm-config">
        <h2 className="font-heading text-2xl font-semibold text-slate-800">Configuración del algoritmo</h2>

        <div className="mt-6 max-w-xl">
          <p className="text-sm font-medium text-slate-800">Nivel de sensibilidad de recomendaciones</p>
          <Slider
            data-testid="sensitivity-slider"
            className="mt-4"
            value={[idx]}
            min={0}
            max={2}
            step={1}
            onValueChange={([v]) => actualizarConfig({ sensibilidad: NIVELES[v] })}
          />
          <div className="mt-2 flex justify-between text-xs text-slate-500">
            <span>Exploratorio</span>
            <span>Equilibrado</span>
            <span>Preciso</span>
          </div>
          <p className="mt-3 text-sm text-slate-600" data-testid="sensitivity-label">
            <span className="font-semibold capitalize text-blue-700">{config.sensibilidad}</span>: {ETIQUETAS[config.sensibilidad]}
          </p>
        </div>

        <div className="mt-8 flex items-center justify-between gap-4 rounded-xl border border-slate-100 bg-slate-50/60 p-5">
          <div>
            <p className="text-sm font-medium text-slate-800">Personalización activa</p>
            <p className="mt-1 text-sm text-slate-600">
              Si la desactivas, las recomendaciones dejan de usar tu historial de interacción.
            </p>
          </div>
          <Switch
            data-testid="personalization-toggle"
            checked={config.personalizacion}
            onCheckedChange={(v) => actualizarConfig({ personalizacion: v })}
          />
        </div>

        <div className="mt-6 grid gap-4 sm:grid-cols-3">
          <div className="rounded-xl border border-slate-100 p-4" data-testid="model-updated">
            <p className="text-xs uppercase tracking-wide text-slate-500">Última actualización del modelo</p>
            <p className="mt-1 text-sm text-slate-800">
              {signals?.ultima_actualizacion ? new Date(signals.ultima_actualizacion).toLocaleString("es-CL") : "Sin interacciones aún"}
            </p>
          </div>
          <div className="rounded-xl border border-slate-100 p-4" data-testid="model-adjustments">
            <p className="text-xs uppercase tracking-wide text-slate-500">Interacciones consideradas</p>
            <p className="mt-1 font-heading text-2xl font-semibold text-slate-900">{signals?.interacciones_consideradas ?? 0}</p>
          </div>
          <div className="rounded-xl border border-slate-100 p-4" data-testid="explored-count">
            <p className="text-xs uppercase tracking-wide text-slate-500">Prácticas exploradas</p>
            <p className="mt-1 font-heading text-2xl font-semibold text-slate-900">{metrics?.practicas_exploradas ?? 0}</p>
          </div>
        </div>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-7" data-testid="metrics-section">
        <h2 className="flex items-center gap-2 font-heading text-2xl font-semibold text-slate-800">
          <Activity size={20} className="text-blue-700" /> Registro experimental
        </h2>
        <p className="mt-2 text-sm text-slate-600">
          Interacciones registradas por modo, disponibles para el análisis posterior del experimento.
        </p>
        <div className="mt-4 flex flex-wrap gap-3 text-sm">
          <span className="rounded-full bg-slate-100 px-3 py-1.5 text-slate-700">Modo manual: {metrics?.por_modo?.manual ?? 0}</span>
          <span className="rounded-full bg-slate-100 px-3 py-1.5 text-slate-700">Modo predictivo: {metrics?.por_modo?.predictive ?? 0}</span>
          <span className="rounded-full bg-slate-100 px-3 py-1.5 text-slate-700">Total: {metrics?.total_interacciones ?? 0}</span>
        </div>
        <div className="mt-4 flex flex-wrap gap-2 text-xs text-slate-600">
          {Object.entries(metrics?.por_tipo || {}).map(([k, v]) => (
            <span key={k} className="rounded-full border border-slate-200 px-2.5 py-1">{k}: {v}</span>
          ))}
        </div>
        <button
          data-testid="reset-history-btn"
          onClick={reiniciar}
          className="mt-6 inline-flex items-center gap-2 rounded-full border border-slate-200 px-4 py-2 text-sm font-medium text-slate-700 transition-colors duration-200 hover:border-rose-400 hover:text-rose-600"
        >
          <RotateCcw size={14} /> Reiniciar historial de este perfil
        </button>
      </section>
    </div>
  );
}
