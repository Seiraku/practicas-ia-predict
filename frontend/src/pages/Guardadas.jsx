import { Link } from "react-router-dom";
import { useApp } from "@/context/AppContext";
import { Trash2, Columns3, Send, ExternalLink } from "lucide-react";

export default function Guardadas() {
  const { guardadas, eliminarGuardada, comparar, postular, estaPostulada } = useApp();

  return (
    <div className="space-y-6" data-testid="guardadas-page">
      <h1 className="font-heading text-4xl font-bold tracking-tight text-slate-900">Prácticas guardadas</h1>
      <p className="text-base text-slate-600">Revisa las oportunidades que guardaste para decidir más tarde.</p>

      {guardadas.length === 0 ? (
        <p className="rounded-2xl border border-dashed border-slate-300 p-10 text-center text-slate-500" data-testid="guardadas-empty">
          Todavía no has guardado prácticas.
        </p>
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-5 py-3">Puesto</th>
                <th className="px-5 py-3">Empresa</th>
                <th className="px-5 py-3">Modalidad</th>
                <th className="px-5 py-3">Ciudad</th>
                <th className="px-5 py-3">Guardada</th>
                <th className="px-5 py-3">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {guardadas.map((g) => (
                <tr key={g.id} className="border-t border-slate-100" data-testid={`saved-row-${g.practica_id}`}>
                  <td className="px-5 py-4 font-medium text-slate-900">{g.practica.titulo}</td>
                  <td className="px-5 py-4 text-slate-600">{g.practica.empresa}</td>
                  <td className="px-5 py-4 text-slate-600">{g.practica.modalidad}</td>
                  <td className="px-5 py-4 text-slate-600">{g.practica.ciudad}</td>
                  <td className="px-5 py-4 text-slate-500">{new Date(g.fecha).toLocaleDateString("es-CL")}</td>
                  <td className="px-5 py-4">
                    <div className="flex flex-wrap gap-2">
                      <Link
                        to={`/practica/${g.practica_id}`}
                        data-testid={`saved-open-${g.practica_id}`}
                        className="inline-flex items-center gap-1 rounded-full border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors duration-200 hover:border-blue-600 hover:text-blue-700"
                      >
                        <ExternalLink size={12} /> Abrir
                      </Link>
                      <button
                        data-testid={`saved-compare-${g.practica_id}`}
                        onClick={() => comparar(g.practica_id)}
                        className="inline-flex items-center gap-1 rounded-full border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors duration-200 hover:border-blue-600 hover:text-blue-700"
                      >
                        <Columns3 size={12} /> Comparar
                      </button>
                      <button
                        data-testid={`saved-apply-${g.practica_id}`}
                        disabled={estaPostulada(g.practica_id)}
                        onClick={() => postular(g.practica_id)}
                        className="inline-flex items-center gap-1 rounded-full bg-blue-700 px-3 py-1.5 text-xs font-semibold text-white transition-colors duration-200 hover:bg-blue-800 disabled:bg-slate-300"
                      >
                        <Send size={12} /> {estaPostulada(g.practica_id) ? "Postulada" : "Postular"}
                      </button>
                      <button
                        data-testid={`saved-delete-${g.practica_id}`}
                        onClick={() => eliminarGuardada(g.id)}
                        className="inline-flex items-center gap-1 rounded-full border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 transition-colors duration-200 hover:border-rose-400 hover:text-rose-600"
                      >
                        <Trash2 size={12} /> Eliminar
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
