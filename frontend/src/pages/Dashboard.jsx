import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import { useApp } from "@/context/AppContext";
import { PracticeCard } from "@/components/PracticeCard";
import { Bookmark, Columns3, Send, Sparkle, Search } from "lucide-react";

export default function Dashboard() {
  const { perfil, usuarioId, modo, guardadas, comparacion, postulaciones, version, track } = useApp();
  const [items, setItems] = useState([]);
  const [meta, setMeta] = useState({});

  useEffect(() => {
    const cargar = async () => {
      if (modo === "predictive") {
        const r = await api.get(`/recommendations/${usuarioId}`, { params: { limit: 6 } });
        setItems(r.data.items);
        setMeta(r.data);
      } else {
        const r = await api.get("/practices");
        setItems(r.data.slice(0, 6));
        setMeta({});
      }
    };
    cargar();
  }, [usuarioId, modo, version]);

  const resumen = [
    { label: "Guardadas", value: guardadas.length, icon: Bookmark, to: "/guardadas", id: "kpi-guardadas" },
    { label: "En comparación", value: comparacion.length, icon: Columns3, to: "/comparar", id: "kpi-comparacion" },
    { label: "Postulaciones", value: postulaciones.length, icon: Send, to: "/postulaciones", id: "kpi-postulaciones" },
  ];

  return (
    <div className="space-y-10" data-testid="dashboard-page">
      <section className="grid gap-8 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <p className="text-sm font-medium uppercase tracking-wide text-blue-700">Portal de prácticas profesionales</p>
          <h1 className="mt-2 font-heading text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl">
            Hola, {perfil?.especialidad || "estudiante"}
          </h1>
          <p className="mt-4 max-w-2xl text-base leading-relaxed text-slate-600">
            {modo === "predictive"
              ? "Estas oportunidades fueron ordenadas según tu perfil académico, tus habilidades y tu historial de interacción."
              : "Explora el catálogo completo de prácticas usando el buscador y los filtros disponibles."}
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link
              to="/explorar"
              data-testid="cta-explorar"
              className="inline-flex items-center gap-2 rounded-full bg-blue-700 px-5 py-2.5 text-sm font-semibold text-white transition-colors duration-200 hover:bg-blue-800"
            >
              <Search size={15} /> Explorar prácticas
            </Link>
            <Link
              to="/perfil"
              data-testid="cta-perfil"
              className="inline-flex items-center gap-2 rounded-full border border-slate-200 px-5 py-2.5 text-sm font-semibold text-slate-700 transition-colors duration-200 hover:border-blue-600 hover:text-blue-700"
            >
              Perfil y configuración de IA
            </Link>
          </div>
        </div>

        <aside className="rounded-2xl border border-slate-200 bg-white p-6" data-testid="profile-summary">
          <h2 className="font-heading text-xl font-medium text-slate-800">Resumen del perfil</h2>
          <dl className="mt-4 space-y-3 text-sm">
            <div>
              <dt className="text-xs uppercase tracking-wide text-slate-500">Carrera</dt>
              <dd className="text-slate-800">{perfil?.programa}</dd>
            </div>
            <div>
              <dt className="text-xs uppercase tracking-wide text-slate-500">Mención · Año</dt>
              <dd className="text-slate-800">{perfil?.mencion} · {perfil?.ano}º año</dd>
            </div>
            <div>
              <dt className="text-xs uppercase tracking-wide text-slate-500">Especialidad</dt>
              <dd className="text-slate-800">{perfil?.especialidad}</dd>
            </div>
            <div>
              <dt className="text-xs uppercase tracking-wide text-slate-500">Habilidades</dt>
              <dd className="mt-1 flex flex-wrap gap-1.5">
                {(perfil?.habilidades || []).map((h) => (
                  <span key={h} className="rounded-full bg-slate-100 px-2.5 py-1 text-xs text-slate-700">{h}</span>
                ))}
              </dd>
            </div>
          </dl>
        </aside>
      </section>

      <section className="grid gap-4 sm:grid-cols-3">
        {resumen.map((r) => (
          <Link
            key={r.label}
            to={r.to}
            data-testid={r.id}
            className="flex items-center gap-4 rounded-2xl border border-slate-200 bg-white p-5 transition-transform duration-200 hover:-translate-y-0.5"
          >
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50 text-blue-700">
              <r.icon size={18} strokeWidth={1.7} />
            </span>
            <span>
              <span className="block font-heading text-2xl font-semibold text-slate-900">{r.value}</span>
              <span className="text-sm text-slate-500">{r.label}</span>
            </span>
          </Link>
        ))}
      </section>

      <section>
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="font-heading text-2xl font-semibold text-slate-800" data-testid="recommendations-title">
              {modo === "predictive" ? "Recomendaciones para ti" : "Prácticas disponibles"}
            </h2>
            {modo === "predictive" && (
              <p className="mt-1 flex items-center gap-1.5 text-sm text-slate-500">
                <Sparkle size={13} className="text-indigo-600" />
                Señales consideradas: {meta.interacciones_consideradas || 0} interacciones ·{" "}
                {meta.modo_modelo === "predictivo" ? "modelo predictivo activo" : "similitud de contenido y perfil"}
              </p>
            )}
          </div>
          <Link to="/explorar" onClick={() => track("click")} className="text-sm font-semibold text-blue-700 hover:text-blue-800">
            Ver todas
          </Link>
        </div>

        <div className="mt-6 grid gap-6 md:grid-cols-2 xl:grid-cols-3">
          {items.map((p) => (
            <PracticeCard key={p.id} practica={p} predictivo={modo === "predictive"} />
          ))}
        </div>
      </section>
    </div>
  );
}
