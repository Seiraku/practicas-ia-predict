import { useCallback, useEffect, useState } from "react";
import { Search, Heart, HeartHandshake, Send, Columns3, ChevronDown, ArrowLeft, MapPin, Clock, Building2, Trash2, Sparkles } from "lucide-react";
import { api } from "@/lib/api";
import { Filters } from "@/components/Filters";
import { TestProfile } from "@/components/test/TestProfile";
import { compararPractica, detallePractica, guardarPractica, listarPracticas, postularPractica, registrarEvento, testApi } from "@/lib/testApi";
import { toast } from "sonner";

const VACIO = { ciudad: "todas", modalidad: "todas", duracion: "todas", tipo_practica: "todos" };

const Barra = ({ nivel }) => (
  <div className="flex gap-1">
    {[1, 2, 3, 4, 5].map((i) => (
      <span key={i} className={`h-2.5 w-8 rounded-sm ${i <= nivel ? "bg-blue-700" : "bg-slate-200"}`} />
    ))}
  </div>
);

export const TestExplorer = ({ estado, onEstado }) => {
  const sessionId = estado.sesion.id;
  const explicaciones = estado.explicaciones_activas;
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const [filtros, setFiltros] = useState(VACIO);
  const [facets, setFacets] = useState({});
  const [items, setItems] = useState([]);
  const [catalogo, setCatalogo] = useState([]);
  const [vista, setVista] = useState("oportunidades");
  const [detalle, setDetalle] = useState(null);
  const [transparencia, setTransparencia] = useState(false);
  const [razones, setRazones] = useState(false);

  useEffect(() => {
    api.get("/facets").then((r) => setFacets(r.data));
    listarPracticas(sessionId, {}).then((r) => setCatalogo(r.items));
    registrarEvento(sessionId, "PAGE_VIEW", "test_explorer", { vista: "listado" });
  }, [sessionId]);

  const cargar = useCallback(async () => {
    const params = {
      q: query || undefined,
      ciudad: filtros.ciudad !== "todas" ? filtros.ciudad : undefined,
      modalidad: filtros.modalidad !== "todas" ? filtros.modalidad : undefined,
      duracion: filtros.duracion !== "todas" ? filtros.duracion : undefined,
      tipo_practica: filtros.tipo_practica !== "todos" ? filtros.tipo_practica : undefined,
    };
    const r = await listarPracticas(sessionId, params);
    setItems(r.items);
    if (explicaciones) registrarEvento(sessionId, "RECOMMENDATION_VIEWED", "test_explorer", { total: r.items.length });
  }, [sessionId, query, filtros, explicaciones]);

  useEffect(() => {
    cargar();
  }, [cargar]);

  const buscar = async (e) => {
    e.preventDefault();
    setQuery(q.trim());
    await registrarEvento(sessionId, "SEARCH", "test_explorer", { termino: q.trim() });
  };

  const cambiarFiltro = async (key, value) => {
    setFiltros((f) => ({ ...f, [key]: value }));
    const esQuitar = value === "todas" || value === "todos";
    await registrarEvento(sessionId, esQuitar ? "FILTER_REMOVED" : "FILTER_APPLIED", "test_explorer", {
      filter: key, value,
    });
  };

  const abrirDetalle = async (id) => {
    const d = await detallePractica(sessionId, id);
    setDetalle(d);
    setTransparencia(false);
    setRazones(false);
    await registrarEvento(sessionId, "PRACTICE_VIEWED", "test_detail", { practica_id: id });
    if (explicaciones) await registrarEvento(sessionId, "RECOMMENDATION_CLICKED", "test_detail", { practica_id: id });
    await onEstado();
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const volver = async () => {
    setDetalle(null);
    await registrarEvento(sessionId, "NAVIGATION_BACK", "test_explorer", {});
  };

  const origen = () => {
    if (explicaciones) return "recomendacion";
    if (query) return "busqueda";
    if (Object.values(filtros).some((v) => v !== "todas" && v !== "todos")) return "filtro";
    return "listado";
  };

  const onComparar = async (id) => {
    try {
      await compararPractica(sessionId, id);
      await onEstado();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "No se pudo actualizar la comparación");
    }
  };

  const cambiarVista = async (nueva) => {
    setVista(nueva);
    setDetalle(null);
    await registrarEvento(sessionId, "PAGE_VIEW", `test_${nueva}`, { vista: nueva });
    if (nueva === "comparacion") {
      await registrarEvento(sessionId, "COMPARISON_VIEWED", "test_comparacion", {
        practicas: (estado.comparacion || []).join(","),
      });
    }
  };

  const quitarInteres = async (id) => {
    await testApi.delete(`/sessions/${sessionId}/saved/${id}`);
    await onEstado();
  };

  const onInteresa = async (id) => {
    await guardarPractica(sessionId, id, origen());
    toast.success("Añadida a «Me interesa»");
    await onEstado();
  };

  const onPostular = async (id, titulo) => {
    await postularPractica(sessionId, id, origen());
    toast.success(`Postulación iniciada correctamente para: ${titulo}`);
    await onEstado();
  };

  const interesan = estado.guardadas || [];
  const comparacion = estado.comparacion || [];
  const postuladas = (estado.postulaciones || []).map((a) => a.practica_id);
  const resolver = (id) => catalogo.find((p) => p.id === id) || items.find((p) => p.id === id);

  if (detalle) {
    return (
      <div className="space-y-6" data-testid="test-detail">
        <button
          data-testid="test-back-btn"
          onClick={volver}
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-blue-700 hover:text-blue-800"
        >
          <ArrowLeft size={15} /> Volver a los resultados
        </button>

        <div className="rounded-2xl border border-slate-200 bg-white p-7">
          <h2 className="font-heading text-3xl font-bold tracking-tight text-slate-900">{detalle.titulo}</h2>
          <p className="mt-2 flex items-center gap-2 text-slate-600"><Building2 size={15} /> {detalle.empresa}</p>
          <div className="mt-4 flex flex-wrap gap-2 text-sm text-slate-600">
            <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-3 py-1"><MapPin size={13} /> {detalle.ciudad}</span>
            <span className="rounded-full bg-slate-100 px-3 py-1">{detalle.modalidad}</span>
            <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-3 py-1"><Clock size={13} /> {detalle.duracion}</span>
            <span className="rounded-full border border-slate-200 px-3 py-1">{detalle.tipo_practica}</span>
          </div>

          <div className="mt-6 flex flex-wrap gap-2">
            <button
              data-testid={`test-detail-apply-${detalle.id}`}
              onClick={() => onPostular(detalle.id, detalle.titulo)}
              className="inline-flex items-center gap-2 rounded-full bg-blue-700 px-5 py-2.5 text-sm font-semibold text-white transition-colors duration-200 hover:bg-blue-800"
            >
              <Send size={14} /> {postuladas.includes(detalle.id) ? "Postulación iniciada" : "Postular"}
            </button>
            <button
              data-testid={`test-detail-interest-${detalle.id}`}
              onClick={() => onInteresa(detalle.id)}
              className="inline-flex items-center gap-2 rounded-full border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-700 transition-colors duration-200 hover:border-blue-600 hover:text-blue-700"
            >
              {interesan.includes(detalle.id) ? <HeartHandshake size={14} className="text-blue-700" /> : <Heart size={14} />} Me interesa
            </button>
            <button
              data-testid={`test-detail-compare-${detalle.id}`}
              onClick={() => onComparar(detalle.id)}
              className="inline-flex items-center gap-2 rounded-full border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-700 transition-colors duration-200 hover:border-blue-600 hover:text-blue-700"
            >
              <Columns3 size={14} /> {comparacion.includes(detalle.id) ? "En comparación" : "Comparar"}
            </button>
          </div>
        </div>

        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-5 lg:col-span-2">
            {[
              ["Descripción", <p key="d" className="text-base leading-relaxed text-slate-600">{detalle.descripcion}</p>],
              ["Responsabilidades", <ul key="r" className="space-y-2 text-base text-slate-600">{(detalle.responsabilidades || []).map((x) => <li key={x} className="flex gap-2"><span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-blue-700" />{x}</li>)}</ul>],
              ["Requisitos", <ul key="q" className="space-y-2 text-base text-slate-600">{detalle.requisitos_clave.split(";").map((x) => <li key={x} className="flex gap-2"><span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-slate-400" />{x.trim()}</li>)}</ul>],
              ["Beneficios", <ul key="b" className="space-y-2 text-base text-slate-600">{(detalle.beneficios || "").split(";").filter(Boolean).map((x) => <li key={x} className="flex gap-2"><span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500" />{x.trim()}</li>)}</ul>],
            ].map(([titulo, contenido]) => (
              <section key={titulo} className="rounded-2xl border border-slate-200 bg-white p-6">
                <h3 className="font-heading text-lg font-medium text-slate-800">{titulo}</h3>
                <div className="mt-3">{contenido}</div>
              </section>
            ))}
          </div>

          {explicaciones && (
            <aside className="space-y-5">
              <section className="rounded-2xl border border-indigo-100 bg-indigo-50/60 p-6">
                <button
                  data-testid="test-why-toggle"
                  onClick={async () => {
                    setRazones((r) => !r);
                    if (!razones) await registrarEvento(sessionId, "AI_EXPLANATION_VIEWED", "test_detail", { practica_id: detalle.id });
                  }}
                  className="flex w-full items-center justify-between gap-3 text-left"
                >
                  <span className="font-heading text-base font-medium text-indigo-900">¿Por qué se recomienda esta práctica?</span>
                  <ChevronDown size={17} className={`text-indigo-500 transition-transform duration-200 ${razones ? "rotate-180" : ""}`} />
                </button>
                {razones && (
                  <ol className="mt-4 space-y-3" data-testid="test-why-content">
                    {(detalle.explicaciones || []).map((e, i) => (
                      <li key={i} className="text-sm leading-relaxed text-indigo-900">
                        <span className="font-semibold">{i + 1}.</span> {e.texto}
                        <span className="mt-1 block text-[11px] uppercase tracking-wide text-indigo-500">Señal: {e.senal}</span>
                      </li>
                    ))}
                  </ol>
                )}
              </section>

              <section className="rounded-2xl border border-slate-200 bg-white p-6">
                <button
                  data-testid="test-transparency-toggle"
                  onClick={async () => {
                    setTransparencia((t) => !t);
                    if (!transparencia) await registrarEvento(sessionId, "TRANSPARENCY_VIEWED", "test_detail", { practica_id: detalle.id });
                  }}
                  className="flex w-full items-center justify-between gap-3 text-left"
                >
                  <span className="font-heading text-base font-medium text-slate-800">Transparencia de la recomendación</span>
                  <ChevronDown size={17} className={`text-slate-500 transition-transform duration-200 ${transparencia ? "rotate-180" : ""}`} />
                </button>
                {transparencia && (
                  <div className="mt-4 space-y-3" data-testid="test-transparency-content">
                    {(detalle.senales || []).map((s) => (
                      <div key={s.nombre}>
                        <p className="mb-1.5 text-sm text-slate-700">{s.nombre}</p>
                        <Barra nivel={s.nivel} />
                      </div>
                    ))}
                  </div>
                )}
              </section>
            </aside>
          )}
        </div>
      </div>
    );
  }

  const Tarjeta = ({ p }) => (
    <article
      key={p.id}
      data-testid={`test-card-${p.id}`}
      className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-6 transition-transform duration-200 hover:-translate-y-0.5"
    >
      <div>
        <h3 className="font-heading text-lg font-semibold leading-snug text-slate-900">{p.titulo}</h3>
        <p className="mt-1 flex items-center gap-1.5 text-sm text-slate-600"><Building2 size={13} className="text-slate-400" /> {p.empresa}</p>
      </div>

      <div className="flex flex-wrap gap-2 text-xs text-slate-600">
        <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1"><MapPin size={12} /> {p.ciudad}</span>
        <span className="rounded-full bg-slate-100 px-2.5 py-1">{p.modalidad}</span>
        <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1"><Clock size={12} /> {p.duracion}</span>
        <span className="rounded-full border border-slate-200 px-2.5 py-1">{p.tipo_practica}</span>
        {explicaciones && p.similar_a_marcadas && (
          <span
            data-testid={`test-similar-badge-${p.id}`}
            className="inline-flex items-center gap-1 rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-indigo-800"
          >
            <Sparkles size={12} /> Parecida a lo que te interesa
          </span>
        )}
      </div>

      <p className="text-sm leading-relaxed text-slate-600">
        <span className="font-medium text-slate-700">Requisitos: </span>{p.requisitos_clave}
      </p>

      {explicaciones && p.explicaciones?.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
          <p className="text-sm leading-relaxed text-slate-700">{p.explicaciones[0].texto}</p>
        </div>
      )}

      <div className="mt-auto flex flex-wrap gap-2 pt-1">
        <button
          data-testid={`test-apply-${p.id}`}
          onClick={() => onPostular(p.id, p.titulo)}
          className="inline-flex items-center gap-1.5 rounded-full bg-blue-700 px-3.5 py-2 text-sm font-semibold text-white transition-colors duration-200 hover:bg-blue-800"
        >
          <Send size={13} /> {postuladas.includes(p.id) ? "Postulada" : "Postular"}
        </button>
        <button
          data-testid={`test-interest-${p.id}`}
          onClick={() => onInteresa(p.id)}
          className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 px-3.5 py-2 text-sm font-medium text-slate-700 transition-colors duration-200 hover:border-blue-600 hover:text-blue-700"
        >
          {interesan.includes(p.id) ? <HeartHandshake size={14} className="text-blue-700" /> : <Heart size={14} />} Me interesa
        </button>
        <button
          data-testid={`test-compare-${p.id}`}
          onClick={() => onComparar(p.id)}
          className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-2 text-sm font-medium transition-colors duration-200 ${
            comparacion.includes(p.id)
              ? "bg-slate-900 text-white hover:bg-slate-800"
              : "border border-slate-200 text-slate-700 hover:border-blue-600 hover:text-blue-700"
          }`}
        >
          <Columns3 size={14} /> {comparacion.includes(p.id) ? "En comparación" : "Comparar"}
        </button>
        <button
          data-testid={`test-detail-${p.id}`}
          onClick={() => abrirDetalle(p.id)}
          className="ml-auto text-sm font-semibold text-blue-700 hover:text-blue-800"
        >
          Ver detalle
        </button>
      </div>
    </article>
  );

  const pestañas = [
    { key: "oportunidades", label: "Oportunidades" },
    { key: "interes", label: `Me interesa (${interesan.length})` },
    { key: "comparacion", label: `Comparación (${comparacion.length})` },
    { key: "perfil", label: "Mi perfil" },
  ];

  const FILAS_COMPARACION = [
    ["Empresa", "empresa"],
    ["Ciudad", "ciudad"],
    ["Modalidad", "modalidad"],
    ["Duración", "duracion"],
    ["Tipo de práctica", "tipo_practica"],
    ["Requisitos", "requisitos_clave"],
    ["Beneficios", "beneficios"],
    ["Resumen", "descripcion"],
  ];

  return (
    <div className="space-y-6" data-testid="test-explorer">
      <div className="flex flex-wrap rounded-full border border-slate-200 bg-slate-100 p-1 sm:w-fit" data-testid="test-tabs">
        {pestañas.map((t) => (
          <button
            key={t.key}
            data-testid={`test-tab-${t.key}`}
            onClick={() => cambiarVista(t.key)}
            className={`rounded-full px-5 py-2 text-sm font-semibold transition-colors duration-200 ${
              vista === t.key ? "bg-white text-blue-700 shadow-sm" : "text-slate-600 hover:text-slate-900"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {vista === "oportunidades" && (
        <>
          <form onSubmit={buscar} className="flex flex-wrap gap-3">
            <div className="relative flex-1 min-w-[240px]">
              <Search size={16} className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                data-testid="test-search-input"
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Buscar por tecnología, área o empresa"
                className="w-full rounded-full border border-slate-200 bg-white py-3 pl-11 pr-4 text-sm outline-none transition-colors duration-200 focus:border-blue-600 focus:ring-2 focus:ring-blue-600/20"
              />
            </div>
            <button
              type="submit"
              data-testid="test-search-submit"
              className="rounded-full bg-blue-700 px-6 py-3 text-sm font-semibold text-white transition-colors duration-200 hover:bg-blue-800"
            >
              Buscar
            </button>
          </form>

          <Filters facets={facets} filtros={filtros} onChange={cambiarFiltro} />

          <div className="flex flex-wrap items-center gap-4 text-sm text-slate-600">
            <span data-testid="test-results-count">{items.length} oportunidad(es)</span>
            <span data-testid="test-viewed-count" className="rounded-full bg-slate-100 px-3 py-1">
              Revisadas: {(estado.vistas || []).length}
            </span>
            <span className="rounded-full bg-slate-100 px-3 py-1">Me interesa: {interesan.length}</span>
            <span className="rounded-full bg-slate-100 px-3 py-1">Postulaciones: {postuladas.length}</span>
          </div>

          <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
            {items.map((p) => <Tarjeta key={p.id} p={p} />)}
          </div>
        </>
      )}

      {vista === "interes" && (
        <div className="space-y-4" data-testid="test-interest-view">
          {interesan.length === 0 ? (
            <p className="rounded-2xl border border-dashed border-slate-300 p-10 text-center text-slate-500">
              Todavía no has marcado prácticas con «Me interesa».
            </p>
          ) : (
            <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
              {interesan.map((id) => {
                const p = resolver(id);
                return p ? (
                  <div key={id} className="space-y-2">
                    <Tarjeta p={p} />
                    <button
                      data-testid={`test-uninterest-${id}`}
                      onClick={() => quitarInteres(id)}
                      className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 transition-colors duration-200 hover:text-rose-600"
                    >
                      <Trash2 size={12} /> Quitar de «Me interesa»
                    </button>
                  </div>
                ) : null;
              })}
            </div>
          )}
        </div>
      )}

      {vista === "perfil" && <TestProfile estado={estado} onEstado={onEstado} />}

      {vista === "comparacion" && (
        <div data-testid="test-comparison-view">
          {comparacion.length === 0 ? (
            <p className="rounded-2xl border border-dashed border-slate-300 p-10 text-center text-slate-500">
              Agrega prácticas con el botón «Comparar» para verlas aquí.
            </p>
          ) : (
            <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white">
              <table className="w-full min-w-[720px] text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50">
                    <th className="w-44 px-5 py-4 text-xs uppercase tracking-wide text-slate-500">Atributo</th>
                    {comparacion.map((id) => (
                      <th key={id} className="px-5 py-4 font-heading text-base font-semibold text-slate-900">
                        {resolver(id)?.titulo}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {FILAS_COMPARACION.map(([label, key]) => (
                    <tr key={key} className="border-b border-slate-100">
                      <td className="px-5 py-4 text-xs font-medium uppercase tracking-wide text-slate-500">{label}</td>
                      {comparacion.map((id) => (
                        <td key={id} className="px-5 py-4 align-top text-slate-700">{resolver(id)?.[key]}</td>
                      ))}
                    </tr>
                  ))}
                  <tr>
                    <td className="px-5 py-4" />
                    {comparacion.map((id) => (
                      <td key={id} className="px-5 py-4">
                        <div className="flex flex-wrap gap-2">
                          <button
                            data-testid={`test-comparison-apply-${id}`}
                            onClick={() => onPostular(id, resolver(id)?.titulo)}
                            className="inline-flex items-center gap-1.5 rounded-full bg-blue-700 px-3.5 py-2 text-xs font-semibold text-white transition-colors duration-200 hover:bg-blue-800"
                          >
                            <Send size={12} /> {postuladas.includes(id) ? "Postulada" : "Postular"}
                          </button>
                          <button
                            data-testid={`test-comparison-remove-${id}`}
                            onClick={() => onComparar(id)}
                            className="rounded-full border border-slate-200 px-3 py-2 text-xs font-medium text-slate-600 transition-colors duration-200 hover:border-rose-400 hover:text-rose-600"
                          >
                            Quitar
                          </button>
                        </div>
                      </td>
                    ))}
                  </tr>
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
