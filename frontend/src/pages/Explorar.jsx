import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Search } from "lucide-react";
import { api } from "@/lib/api";
import { useApp } from "@/context/AppContext";
import { PracticeCard } from "@/components/PracticeCard";
import { Filters } from "@/components/Filters";

const VACIO = { ciudad: "todas", modalidad: "todas", duracion: "todas", tipo_practica: "todos" };

export default function Explorar() {
  const { usuarioId, modo, cambiarModo, track, version } = useApp();
  const [params] = useSearchParams();
  const [q, setQ] = useState(params.get("q") || "");
  const [query, setQuery] = useState(params.get("q") || "");
  const [filtros, setFiltros] = useState(VACIO);
  const [facets, setFacets] = useState({});
  const [items, setItems] = useState([]);

  useEffect(() => {
    api.get("/facets").then((r) => setFacets(r.data));
  }, []);

  useEffect(() => {
    const cargar = async () => {
      const p = {
        q: query || undefined,
        ciudad: filtros.ciudad !== "todas" ? filtros.ciudad : undefined,
        modalidad: filtros.modalidad !== "todas" ? filtros.modalidad : undefined,
        duracion: filtros.duracion !== "todas" ? filtros.duracion : undefined,
        tipo_practica: filtros.tipo_practica !== "todos" ? filtros.tipo_practica : undefined,
      };
      if (modo === "predictive") {
        const r = await api.get(`/recommendations/${usuarioId}`, { params: p });
        setItems(r.data.items);
      } else {
        const r = await api.get("/practices", { params: p });
        setItems(r.data);
      }
    };
    cargar();
  }, [usuarioId, modo, filtros, query, version]);

  const cambiarFiltro = (key, value) => {
    setFiltros((f) => ({ ...f, [key]: value }));
    track("filter", null, `${key}=${value}`);
  };

  const buscar = (e) => {
    e.preventDefault();
    setQuery(q.trim());
    track("search", null, q.trim());
  };

  return (
    <div className="space-y-8" data-testid="explorar-page">
      <div>
        <h1 className="font-heading text-4xl font-bold tracking-tight text-slate-900">Explorar prácticas</h1>
        <p className="mt-3 max-w-2xl text-base text-slate-600">
          Cambia entre búsqueda manual y recomendaciones predictivas. Ambas usan la misma base de prácticas.
        </p>
      </div>

      <div className="flex rounded-full border border-slate-200 bg-slate-100 p-1 sm:w-fit" data-testid="search-tabs">
        {[
          { key: "manual", label: "Manual" },
          { key: "predictive", label: "Predictivas" },
        ].map((t) => (
          <button
            key={t.key}
            data-testid={`${t.key === "manual" ? "manual" : "predictive"}-tab`}
            onClick={() => cambiarModo(t.key)}
            className={`flex-1 rounded-full px-6 py-2 text-sm font-semibold transition-colors duration-200 ${
              modo === t.key ? "bg-white text-blue-700 shadow-sm" : "text-slate-600 hover:text-slate-900"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      <form onSubmit={buscar} className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[260px]">
          <Search size={16} className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-400" />
          <input
            data-testid="search-input"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Ej: React, datos, soporte, Docker…"
            className="w-full rounded-full border border-slate-200 bg-white py-3 pl-11 pr-4 text-sm outline-none transition-colors duration-200 focus:border-blue-600 focus:ring-2 focus:ring-blue-600/20"
          />
        </div>
        <button
          type="submit"
          data-testid="search-submit"
          className="rounded-full bg-blue-700 px-6 py-3 text-sm font-semibold text-white transition-colors duration-200 hover:bg-blue-800"
        >
          Buscar
        </button>
        <button
          type="button"
          data-testid="clear-filters"
          onClick={() => { setFiltros(VACIO); setQ(""); setQuery(""); }}
          className="rounded-full border border-slate-200 px-5 py-3 text-sm font-medium text-slate-700 transition-colors duration-200 hover:border-blue-600 hover:text-blue-700"
        >
          Limpiar
        </button>
      </form>

      <Filters facets={facets} filtros={filtros} onChange={cambiarFiltro} />

      <p className="text-sm text-slate-500" data-testid="results-count">
        {items.length} práctica(s) {modo === "predictive" ? "ordenadas por relevancia predictiva" : "según tus criterios de búsqueda"}
      </p>

      <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
        {items.map((p) => (
          <PracticeCard key={p.id} practica={p} predictivo={modo === "predictive"} />
        ))}
      </div>
      {items.length === 0 && (
        <p className="rounded-2xl border border-dashed border-slate-300 p-10 text-center text-slate-500" data-testid="empty-results">
          No se encontraron prácticas con esos criterios.
        </p>
      )}
    </div>
  );
}
