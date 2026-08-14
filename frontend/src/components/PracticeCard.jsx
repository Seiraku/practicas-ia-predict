import { Link } from "react-router-dom";
import { Bookmark, BookmarkCheck, Columns3, MapPin, Clock, Building2, Send, Sparkle, ThumbsUp, ThumbsDown, ArrowRight, ChevronDown } from "lucide-react";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { useApp } from "@/context/AppContext";

export const PracticeCard = ({ practica, predictivo = false }) => {
  const { guardar, alternarComparacion, postular, moverEstado, enviarFeedback, track, estaGuardada, enComparacion, estaPostulada } = useApp();
  const guardada = estaGuardada(practica.id);
  const comparando = enComparacion(practica.id);
  const postulada = estaPostulada(practica.id);

  return (
    <article
      data-testid={`practice-card-${practica.id}`}
      className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-[0_8px_30px_rgb(0,0,0,0.04)] transition-transform duration-200 hover:-translate-y-0.5 hover:shadow-lg"
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="font-heading text-lg font-semibold leading-snug text-slate-900">
            <Link to={`/practica/${practica.id}`} onClick={() => track("click", practica.id)} className="hover:text-blue-700">
              {practica.titulo}
            </Link>
          </h3>
          <p className="mt-1 flex items-center gap-1.5 text-sm text-slate-600">
            <Building2 size={14} strokeWidth={1.7} className="text-slate-400" /> {practica.empresa}
          </p>
        </div>
        {predictivo && (
          <span
            data-testid={`predictive-badge-${practica.id}`}
            className="flex shrink-0 items-center gap-1 rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-[11px] font-semibold text-indigo-700"
          >
            <Sparkle size={11} strokeWidth={2} /> Predictiva
          </span>
        )}
      </div>

      <div className="flex flex-wrap gap-2 text-xs text-slate-600">
        <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1">
          <MapPin size={12} strokeWidth={1.8} /> {practica.ciudad}
        </span>
        <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1">{practica.modalidad}</span>
        <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1">
          <Clock size={12} strokeWidth={1.8} /> {practica.duracion}
        </span>
        <span className="inline-flex items-center gap-1 rounded-full border border-slate-200 px-2.5 py-1 font-medium text-slate-700">
          {practica.tipo_practica}
        </span>
      </div>

      <p className="text-sm leading-relaxed text-slate-600">
        <span className="font-medium text-slate-700">Requisitos: </span>
        {practica.requisitos_clave}
      </p>

      {predictivo && practica.explicaciones?.length > 0 && (
        <div className="rounded-xl border border-indigo-100 bg-indigo-50/50 p-3.5" data-testid={`explanation-${practica.id}`}>
          <ul className="space-y-1.5">
            {practica.explicaciones.slice(0, 2).map((e, i) => (
              <li key={i} className="text-sm leading-relaxed text-indigo-900">
                {e.texto}
                <span className="ml-1 text-[11px] uppercase tracking-wide text-indigo-500">· {e.senal}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="mt-auto flex flex-wrap items-center gap-2 pt-1">
        <button
          data-testid={`apply-btn-${practica.id}`}
          disabled={postulada}
          onClick={() => postular(practica.id)}
          className="inline-flex items-center gap-1.5 rounded-full bg-blue-700 px-4 py-2 text-sm font-semibold text-white transition-colors duration-200 hover:bg-blue-800 focus:ring-2 focus:ring-blue-600 focus:ring-offset-2 disabled:bg-slate-300"
        >
          <Send size={14} strokeWidth={1.8} /> {postulada ? "Postulada" : "Aplicar"}
        </button>
        <button
          data-testid={`save-btn-${practica.id}`}
          onClick={() => guardar(practica.id)}
          className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 px-3.5 py-2 text-sm font-medium text-slate-700 transition-colors duration-200 hover:border-blue-600 hover:text-blue-700"
        >
          {guardada ? <BookmarkCheck size={14} className="text-blue-700" /> : <Bookmark size={14} />}
          {guardada ? "Guardada" : "Guardar"}
        </button>
        <button
          data-testid={`compare-btn-${practica.id}`}
          onClick={() => alternarComparacion(practica.id)}
          className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 px-3.5 py-2 text-sm font-medium text-slate-700 transition-colors duration-200 hover:border-blue-600 hover:text-blue-700"
        >
          <Columns3 size={14} /> {comparando ? "En comparación" : "Comparar"}
        </button>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <button
              data-testid={`move-state-btn-${practica.id}`}
              className="inline-flex items-center gap-1 rounded-full border border-slate-200 px-3 py-2 text-sm font-medium text-slate-700 transition-colors duration-200 hover:border-blue-600 hover:text-blue-700"
            >
              Mover a <ChevronDown size={13} />
            </button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="start">
            <DropdownMenuItem data-testid={`move-saved-${practica.id}`} onClick={() => moverEstado(practica.id, "guardadas")}>
              Guardadas
            </DropdownMenuItem>
            <DropdownMenuItem data-testid={`move-compare-${practica.id}`} onClick={() => moverEstado(practica.id, "comparacion")}>
              Comparación
            </DropdownMenuItem>
            <DropdownMenuItem data-testid={`move-apply-${practica.id}`} onClick={() => moverEstado(practica.id, "postulacion")}>
              Postulación
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
        <Link
          to={`/practica/${practica.id}`}
          data-testid={`detail-link-${practica.id}`}
          onClick={() => track("click", practica.id)}
          className="ml-auto inline-flex items-center gap-1 text-sm font-semibold text-blue-700 hover:text-blue-800"
        >
          Ver detalle <ArrowRight size={14} />
        </Link>
      </div>

      {predictivo && (
        <div className="flex items-center gap-3 border-t border-slate-100 pt-3">
          <span className="text-xs text-slate-500">¿Te resulta útil esta recomendación?</span>
          <button
            data-testid={`feedback-useful-${practica.id}`}
            onClick={() => enviarFeedback(practica.id, true)}
            className="inline-flex items-center gap-1 rounded-full border border-slate-200 px-2.5 py-1 text-xs text-slate-600 transition-colors duration-200 hover:border-emerald-500 hover:text-emerald-700"
          >
            <ThumbsUp size={12} /> Útil
          </button>
          <button
            data-testid={`feedback-not-relevant-${practica.id}`}
            onClick={() => enviarFeedback(practica.id, false)}
            className="inline-flex items-center gap-1 rounded-full border border-slate-200 px-2.5 py-1 text-xs text-slate-600 transition-colors duration-200 hover:border-rose-400 hover:text-rose-600"
          >
            <ThumbsDown size={12} /> No relevante
          </button>
        </div>
      )}
    </article>
  );
};
