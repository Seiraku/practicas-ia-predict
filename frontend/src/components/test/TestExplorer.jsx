import { useCallback, useEffect, useState } from "react";
import { Search, Bookmark, BookmarkCheck, Send, CheckCircle2, ChevronDown, ArrowLeft, MapPin, Clock, Building2, Sparkle } from "lucide-react";
import { api } from "@/lib/api";
import { Filters } from "@/components/Filters";
import { detallePractica, guardarPractica, listarPracticas, postularPractica, registrarEvento, seleccionar } from "@/lib/testApi";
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
  const predictivo = estado.sesion.version === "predictive";
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const [filtros, setFiltros] = useState(VACIO);
  const [facets, setFacets] = useState({});
  const [items, setItems] = useState([]);
  const [detalle, setDetalle] = useState(null);
  const [transparencia, setTransparencia] = useState(false);
  const [razones, setRazones] = useState(false);

  useEffect(() => {
    api.get("/facets").then((r) => setFacets(r.data));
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
    if (predictivo) registrarEvento(sessionId, "RECOMMENDATION_VIEWED", "test_explorer", { total: r.items.length });
  }, [sessionId, query, filtros, predictivo]);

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
    if (predictivo) await registrarEvento(sessionId, "RECOMMENDATION_CLICKED", "test_detail", { practica_id: id });
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const volver = async () => {
    setDetalle(null);
    await registrarEvento(sessionId, "NAVIGATION_BACK", "test_explorer", {});
  };

  const origen = () => {
    if (predictivo) return "recomendacion_predictiva";
    if (query) return "busqueda_manual";
    if (Object.values(filtros).some((v) => v !== "todas" && v !== "todos")) return "filtro";
    return "listado_manual";
  };

  const onSeleccionar = async (id) => {
    try {
      await seleccionar(sessionId, id, origen());
      await onEstado();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "No se pudo seleccionar");
    }
  };

  const onGuardar = async (id) => {
    await guardarPractica(sessionId, id, origen());
    toast.success("Práctica guardada en tu sesión de prueba");
    await onEstado();
  };

  const onPostular = async (id, titulo) => {
    await postularPractica(sessionId, id, origen());
    toast.success(`Postulación iniciada correctamente para: ${titulo}`);
    await onEstado();
  };

  const seleccionadas = estado.seleccionadas || [];
  const guardadas = estado.guardadas || [];
  const postuladas = (estado.postulaciones || []).map((a) => a.practica_id);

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
              data-testid={`test-detail-save-${detalle.id}`}
              onClick={() => onGuardar(detalle.id)}
              className="inline-flex items-center gap-2 rounded-full border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-700 transition-colors duration-200 hover:border-blue-600 hover:text-blue-700"
            >
              {guardadas.includes(detalle.id) ? <BookmarkCheck size={14} className="text-blue-700" /> : <Bookmark size={14} />} Guardar
            </button>
            <button
              data-testid={`test-detail-select-${detalle.id}`}
              onClick={() => onSeleccionar(detalle.id)}
              className="inline-flex items-center gap-2 rounded-full border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-700 transition-colors duration-200 hover:border-blue-600 hover:text-blue-700"
            >
              <CheckCircle2 size={14} /> {seleccionadas.includes(detalle.id) ? "Seleccionada" : "Seleccionar para esta prueba"}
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

          {predictivo && (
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

  return (
    <div className="space-y-6" data-testid="test-explorer">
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
        <span data-testid="test-selected-count" className="rounded-full bg-slate-100 px-3 py-1">
          Seleccionadas para la prueba: {seleccionadas.length} de 3
        </span>
        <span className="rounded-full bg-slate-100 px-3 py-1">Guardadas: {guardadas.length}</span>
        <span className="rounded-full bg-slate-100 px-3 py-1">Postulaciones: {postuladas.length}</span>
      </div>

      <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
        {items.map((p) => (
          <article
            key={p.id}
            data-testid={`test-card-${p.id}`}
            className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-6 transition-transform duration-200 hover:-translate-y-0.5"
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="font-heading text-lg font-semibold leading-snug text-slate-900">{p.titulo}</h3>
                <p className="mt-1 flex items-center gap-1.5 text-sm text-slate-600"><Building2 size={13} className="text-slate-400" /> {p.empresa}</p>
              </div>
              {predictivo && (
                <span className="flex shrink-0 items-center gap-1 rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-[11px] font-semibold text-indigo-700">
                  <Sparkle size={11} /> Predictiva
                </span>
              )}
            </div>

            <div className="flex flex-wrap gap-2 text-xs text-slate-600">
              <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1"><MapPin size={12} /> {p.ciudad}</span>
              <span className="rounded-full bg-slate-100 px-2.5 py-1">{p.modalidad}</span>
              <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1"><Clock size={12} /> {p.duracion}</span>
              <span className="rounded-full border border-slate-200 px-2.5 py-1">{p.tipo_practica}</span>
            </div>

            <p className="text-sm leading-relaxed text-slate-600">
              <span className="font-medium text-slate-700">Requisitos: </span>{p.requisitos_clave}
            </p>

            {predictivo && p.explicaciones?.length > 0 && (
              <div className="rounded-xl border border-indigo-100 bg-indigo-50/50 p-3.5">
                <p className="text-sm leading-relaxed text-indigo-900">{p.explicaciones[0].texto}</p>
              </div>
            )}

            <div className="mt-auto flex flex-wrap gap-2 pt-1">
              <button
                data-testid={`test-select-${p.id}`}
                onClick={() => onSeleccionar(p.id)}
                className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-2 text-sm font-medium transition-colors duration-200 ${
                  seleccionadas.includes(p.id)
                    ? "bg-emerald-600 text-white hover:bg-emerald-700"
                    : "border border-slate-200 text-slate-700 hover:border-blue-600 hover:text-blue-700"
                }`}
              >
                <CheckCircle2 size={14} /> {seleccionadas.includes(p.id) ? "Seleccionada" : "Seleccionar para esta prueba"}
              </button>
              <button
                data-testid={`test-save-${p.id}`}
                onClick={() => onGuardar(p.id)}
                className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 px-3.5 py-2 text-sm font-medium text-slate-700 transition-colors duration-200 hover:border-blue-600 hover:text-blue-700"
              >
                {guardadas.includes(p.id) ? <BookmarkCheck size={14} className="text-blue-700" /> : <Bookmark size={14} />} Guardar
              </button>
              <button
                data-testid={`test-apply-${p.id}`}
                onClick={() => onPostular(p.id, p.titulo)}
                className="inline-flex items-center gap-1.5 rounded-full bg-blue-700 px-3.5 py-2 text-sm font-semibold text-white transition-colors duration-200 hover:bg-blue-800"
              >
                <Send size={13} /> Postular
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
        ))}
      </div>
    </div>
  );
};
