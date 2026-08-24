import { Link, useLocation, useNavigate } from "react-router-dom";
import { GraduationCap, Search, Bookmark, Columns3, Send, User, SlidersHorizontal, Settings, ClipboardList, BarChart3 } from "lucide-react";
import { useState } from "react";
import { useApp } from "@/context/AppContext";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";

const links = [
  { to: "/", label: "Inicio", icon: GraduationCap, id: "nav-inicio" },
  { to: "/explorar", label: "Explorar Prácticas", icon: Search, id: "nav-explorar" },
  { to: "/guardadas", label: "Guardadas", icon: Bookmark, id: "nav-guardadas" },
  { to: "/comparar", label: "Comparar", icon: Columns3, id: "nav-comparar" },
  { to: "/postulaciones", label: "Mis Postulaciones", icon: Send, id: "nav-postulaciones" },
  { to: "/perfil", label: "Perfil", icon: User, id: "nav-perfil" },
  { to: "/admin", label: "Gestionar datos", icon: Settings, id: "nav-admin" },
  { to: "/prueba", label: "Modo Prueba", icon: ClipboardList, id: "nav-prueba" },
  { to: "/resultados", label: "Resultados", icon: BarChart3, id: "nav-resultados" },
];

export const TopNav = () => {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { perfiles, usuarioId, setUsuarioId, modo, cambiarModo, track, guardadas, comparacion } = useApp();
  const [q, setQ] = useState("");

  const buscar = (e) => {
    e.preventDefault();
    if (!q.trim()) return;
    track("search", null, q.trim());
    navigate(`/explorar?q=${encodeURIComponent(q.trim())}`);
  };

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/85 backdrop-blur-md">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-center gap-4 py-3">
          <Link to="/" data-testid="logo-link" className="flex items-center gap-2">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-700 text-white">
              <GraduationCap size={18} strokeWidth={1.8} />
            </span>
            <span className="font-heading text-lg font-semibold tracking-tight text-slate-900">
              UniPrácticas <span className="text-blue-700">AI</span>
            </span>
          </Link>

          <form onSubmit={buscar} className="order-3 w-full flex-1 md:order-none md:w-auto md:max-w-md">
            <div className="relative">
              <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                data-testid="nav-search-input"
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Buscar prácticas, empresas o tecnologías"
                className="w-full rounded-full border border-slate-200 bg-slate-50 py-2 pl-9 pr-4 text-sm text-slate-800 outline-none transition-colors duration-200 placeholder:text-slate-400 focus:border-blue-600 focus:bg-white focus:ring-2 focus:ring-blue-600/20"
              />
            </div>
          </form>

          <div className="ml-auto flex items-center gap-3">
            <div className="flex rounded-full border border-slate-200 bg-slate-100 p-1" data-testid="mode-toggle">
              {[
                { key: "manual", label: "Manual" },
                { key: "predictive", label: "Predictivo" },
              ].map((m) => (
                <button
                  key={m.key}
                  data-testid={`${m.key}-mode-toggle`}
                  onClick={() => cambiarModo(m.key)}
                  className={`rounded-full px-3 py-1.5 text-xs font-semibold transition-colors duration-200 ${
                    modo === m.key ? "bg-blue-700 text-white" : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  {m.label}
                </button>
              ))}
            </div>

            <Select value={String(usuarioId)} onValueChange={(v) => setUsuarioId(Number(v))}>
              <SelectTrigger data-testid="profile-selector" className="w-[220px] rounded-full border-slate-200 text-xs">
                <SelectValue placeholder="Perfil" />
              </SelectTrigger>
              <SelectContent>
                {perfiles.map((p) => (
                  <SelectItem key={p.id} value={String(p.id)} data-testid={`profile-option-${p.id}`}>
                    Perfil {p.id} — {p.especialidad}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>

        <nav className="flex items-center gap-1 overflow-x-auto pb-2">
          {links.map((l) => {
            const active = pathname === l.to;
            const badge =
              l.to === "/guardadas" ? guardadas.length : l.to === "/comparar" ? comparacion.length : 0;
            return (
              <Link
                key={l.to}
                to={l.to}
                data-testid={l.id}
                className={`flex items-center gap-2 whitespace-nowrap rounded-full px-3 py-1.5 text-sm transition-colors duration-200 ${
                  active ? "bg-blue-50 font-semibold text-blue-700" : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                <l.icon size={15} strokeWidth={1.7} />
                {l.label}
                {badge > 0 && (
                  <span className="rounded-full bg-blue-700 px-1.5 text-[10px] font-semibold text-white">{badge}</span>
                )}
              </Link>
            );
          })}
          <span className="ml-auto hidden items-center gap-1.5 text-xs text-slate-400 md:flex">
            <SlidersHorizontal size={13} /> Modo experimental: {modo === "manual" ? "búsqueda tradicional" : "recomendación predictiva"}
          </span>
        </nav>
      </div>
    </header>
  );
};
