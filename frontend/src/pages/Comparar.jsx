import { Link } from "react-router-dom";
import { useApp } from "@/context/AppContext";
import { X, Send } from "lucide-react";

const FILAS = [
  ["Empresa", "empresa"],
  ["Ciudad", "ciudad"],
  ["Modalidad", "modalidad"],
  ["Duración", "duracion"],
  ["Tipo de práctica", "tipo_practica"],
  ["Requisitos", "requisitos_clave"],
  ["Beneficios", "beneficios"],
];

export default function Comparar() {
  const { comparacion, quitarComparacion, postular, estaPostulada } = useApp();

  return (
    <div className="space-y-6" data-testid="comparar-page">
      <h1 className="font-heading text-4xl font-bold tracking-tight text-slate-900">Comparación de prácticas</h1>
      <p className="text-base text-slate-600">
        Puedes comparar hasta 3 prácticas. La comparación es objetiva: solo muestra los datos declarados por cada oferta.
      </p>

      {comparacion.length === 0 ? (
        <p className="rounded-2xl border border-dashed border-slate-300 p-10 text-center text-slate-500" data-testid="comparar-empty">
          Aún no has agregado prácticas a la comparación.
        </p>
      ) : (
        <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white">
          <table className="w-full min-w-[720px] text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50">
                <th className="w-44 px-5 py-4 text-xs uppercase tracking-wide text-slate-500">Atributo</th>
                {comparacion.map((c) => (
                  <th key={c.id} className="px-5 py-4" data-testid={`compare-col-${c.practica_id}`}>
                    <div className="flex items-start justify-between gap-2">
                      <Link to={`/practica/${c.practica_id}`} className="font-heading text-base font-semibold text-slate-900 hover:text-blue-700">
                        {c.practica.titulo}
                      </Link>
                      <button
                        data-testid={`compare-remove-${c.practica_id}`}
                        onClick={() => quitarComparacion(c.id)}
                        className="rounded-full p-1 text-slate-400 transition-colors duration-200 hover:bg-slate-200 hover:text-slate-700"
                      >
                        <X size={14} />
                      </button>
                    </div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {FILAS.map(([label, key]) => (
                <tr key={key} className="border-b border-slate-100">
                  <td className="px-5 py-4 text-xs font-medium uppercase tracking-wide text-slate-500">{label}</td>
                  {comparacion.map((c) => (
                    <td key={c.id} className="px-5 py-4 align-top text-slate-700">{c.practica[key]}</td>
                  ))}
                </tr>
              ))}
              <tr>
                <td className="px-5 py-4" />
                {comparacion.map((c) => (
                  <td key={c.id} className="px-5 py-4">
                    <button
                      data-testid={`compare-apply-${c.practica_id}`}
                      disabled={estaPostulada(c.practica_id)}
                      onClick={() => postular(c.practica_id)}
                      className="inline-flex items-center gap-1.5 rounded-full bg-blue-700 px-4 py-2 text-xs font-semibold text-white transition-colors duration-200 hover:bg-blue-800 disabled:bg-slate-300"
                    >
                      <Send size={12} /> {estaPostulada(c.practica_id) ? "Postulada" : "Postular"}
                    </button>
                  </td>
                ))}
              </tr>
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
