import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "@/lib/api";
import { useApp } from "@/context/AppContext";
import {
  Bookmark, BookmarkCheck, Columns3, Send, ThumbsUp, ThumbsDown, ChevronDown,
  MapPin, Clock, Building2, Sparkle, ArrowRight,
} from "lucide-react";

const Barra = ({ nivel }) => (
  <div className="flex gap-1" aria-label={`nivel ${nivel} de 5`}>
    {[1, 2, 3, 4, 5].map((i) => (
      <span key={i} className={`h-2.5 w-8 rounded-sm ${i <= nivel ? "bg-blue-700" : "bg-slate-200"}`} />
    ))}
  </div>
);

export default function Detalle() {
  const { id } = useParams();
  const { usuarioId, modo, track, guardar, comparar, postular, enviarFeedback, estaGuardada, enComparacion, estaPostulada, version } = useApp();
  const [p, setP] = useState(null);
  const [abierto, setAbierto] = useState(false);

  useEffect(() => {
    const cargar = async () => {
      const r = await api.get(`/practices/${id}`, { params: { usuario_id: usuarioId, modo } });
      setP(r.data);
      track("view_detail", Number(id));
    };
    cargar();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, usuarioId, modo, version]);

  if (!p) return <p className="text-slate-500">Cargando…</p>;
  const predictivo = modo === "predictive";

  return (
    <div className="space-y-8" data-testid="detalle-page">
      <div className="rounded-2xl border border-slate-200 bg-white p-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="font-heading text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">{p.titulo}</h1>
            <p className="mt-2 flex items-center gap-2 text-base text-slate-600">
              <Building2 size={16} className="text-slate-400" /> {p.empresa}
            </p>
            <div className="mt-4 flex flex-wrap gap-2 text-sm text-slate-600">
              <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-3 py-1"><MapPin size={13} /> {p.ciudad}</span>
              <span className="rounded-full bg-slate-100 px-3 py-1">{p.modalidad}</span>
              <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-3 py-1"><Clock size={13} /> {p.duracion}</span>
              <span className="rounded-full border border-slate-200 px-3 py-1 font-medium">{p.tipo_practica}</span>
            </div>
          </div>
          {predictivo && (
            <span className="flex items-center gap-1 rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700">
              <Sparkle size={12} /> Predictiva
            </span>
          )}
        </div>

        <div className="mt-6 flex flex-wrap gap-2">
          <button
            data-testid="detail-apply-btn"
            disabled={estaPostulada(p.id)}
            onClick={() => postular(p.id)}
            className="inline-flex items-center gap-2 rounded-full bg-blue-700 px-5 py-2.5 text-sm font-semibold text-white transition-colors duration-200 hover:bg-blue-800 disabled:bg-slate-300"
          >
            <Send size={15} /> {estaPostulada(p.id) ? "Ya postulaste" : "Aplicar"}
          </button>
          <button
            data-testid="detail-save-btn"
            onClick={() => guardar(p.id)}
            className="inline-flex items-center gap-2 rounded-full border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-700 transition-colors duration-200 hover:border-blue-600 hover:text-blue-700"
          >
            {estaGuardada(p.id) ? <BookmarkCheck size={15} className="text-blue-700" /> : <Bookmark size={15} />}
            {estaGuardada(p.id) ? "Guardada" : "Guardar"}
          </button>
          <button
            data-testid="detail-compare-btn"
            onClick={() => comparar(p.id)}
            className="inline-flex items-center gap-2 rounded-full border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-700 transition-colors duration-200 hover:border-blue-600 hover:text-blue-700"
          >
            <Columns3 size={15} /> {enComparacion(p.id) ? "En comparación" : "Comparar"}
          </button>
        </div>
      </div>

      <div className="grid gap-8 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <section className="rounded-2xl border border-slate-200 bg-white p-7">
            <h2 className="font-heading text-xl font-medium text-slate-800">Descripción</h2>
            <p className="mt-3 text-base leading-relaxed text-slate-600">{p.descripcion}</p>
          </section>

          <section className="rounded-2xl border border-slate-200 bg-white p-7">
            <h2 className="font-heading text-xl font-medium text-slate-800">Responsabilidades</h2>
            <ul className="mt-3 space-y-2 text-base text-slate-600">
              {(p.responsabilidades || []).map((r) => (
                <li key={r} className="flex gap-2"><span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-blue-700" />{r}</li>
              ))}
            </ul>
          </section>

          <section className="rounded-2xl border border-slate-200 bg-white p-7">
            <h2 className="font-heading text-xl font-medium text-slate-800">Requisitos</h2>
            <ul className="mt-3 space-y-2 text-base text-slate-600">
              {p.requisitos_clave.split(";").map((r) => (
                <li key={r} className="flex gap-2"><span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-slate-400" />{r.trim()}</li>
              ))}
            </ul>
          </section>

          <section className="rounded-2xl border border-slate-200 bg-white p-7">
            <h2 className="font-heading text-xl font-medium text-slate-800">Beneficios</h2>
            <ul className="mt-3 space-y-2 text-base text-slate-600">
              {p.beneficios.split(";").map((r) => (
                <li key={r} className="flex gap-2"><span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500" />{r.trim()}</li>
              ))}
            </ul>
          </section>
        </div>

        <aside className="space-y-6">
          {predictivo && (
            <>
              <section className="rounded-2xl border border-indigo-100 bg-indigo-50/60 p-6" data-testid="why-good-option">
                <h2 className="font-heading text-lg font-medium text-indigo-900">¿Por qué es una buena opción para ti?</h2>
                <ol className="mt-4 space-y-3">
                  {(p.explicaciones || []).map((e, i) => (
                    <li key={i} className="text-sm leading-relaxed text-indigo-900">
                      <span className="mr-1 font-semibold">{i + 1}.</span> {e.texto}
                      <span className="mt-1 block text-[11px] uppercase tracking-wide text-indigo-500">Señal: {e.senal}</span>
                    </li>
                  ))}
                </ol>
              </section>

              <section className="rounded-2xl border border-slate-200 bg-white p-6" data-testid="transparency-panel">
                <button
                  data-testid="transparency-toggle"
                  onClick={() => setAbierto((a) => !a)}
                  className="flex w-full items-center justify-between text-left"
                >
                  <span className="font-heading text-lg font-medium text-slate-800">Transparencia de la recomendación</span>
                  <ChevronDown size={18} className={`text-slate-500 transition-transform duration-200 ${abierto ? "rotate-180" : ""}`} />
                </button>
                {abierto && (
                  <div className="mt-5 space-y-4" data-testid="transparency-content">
                    {(p.senales || []).map((s) => (
                      <div key={s.nombre}>
                        <p className="mb-1.5 text-sm text-slate-700">{s.nombre}</p>
                        <Barra nivel={s.nivel} />
                      </div>
                    ))}
                    <p className="pt-2 text-xs leading-relaxed text-slate-500">
                      Las barras indican qué señales influyeron más en esta recomendación. No representan un porcentaje de afinidad.
                    </p>
                  </div>
                )}
              </section>

              <section className="rounded-2xl border border-slate-200 bg-white p-6">
                <p className="text-sm text-slate-700">¿Te resulta útil esta recomendación?</p>
                <div className="mt-3 flex gap-2">
                  <button
                    data-testid="detail-feedback-useful"
                    onClick={() => enviarFeedback(p.id, true)}
                    className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 px-3.5 py-2 text-sm text-slate-700 transition-colors duration-200 hover:border-emerald-500 hover:text-emerald-700"
                  >
                    <ThumbsUp size={14} /> Útil
                  </button>
                  <button
                    data-testid="detail-feedback-not-relevant"
                    onClick={() => enviarFeedback(p.id, false)}
                    className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 px-3.5 py-2 text-sm text-slate-700 transition-colors duration-200 hover:border-rose-400 hover:text-rose-600"
                  >
                    <ThumbsDown size={14} /> No relevante
                  </button>
                </div>
              </section>
            </>
          )}

          <section className="rounded-2xl border border-slate-200 bg-white p-6" data-testid="related-practices">
            <h2 className="font-heading text-lg font-medium text-slate-800">Prácticas relacionadas</h2>
            <ul className="mt-4 space-y-4">
              {(p.relacionadas || []).map((r) => (
                <li key={r.id}>
                  <Link
                    to={`/practica/${r.id}`}
                    data-testid={`related-${r.id}`}
                    className="group block rounded-xl border border-slate-100 p-3 transition-colors duration-200 hover:border-blue-200 hover:bg-blue-50/40"
                  >
                    <span className="block text-sm font-semibold text-slate-800 group-hover:text-blue-700">{r.titulo}</span>
                    <span className="mt-1 block text-xs text-slate-500">{r.empresa} · {r.ciudad} · {r.modalidad}</span>
                    <span className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-blue-700">
                      Ver detalle <ArrowRight size={12} />
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        </aside>
      </div>
    </div>
  );
}
