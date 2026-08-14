import { Link } from "react-router-dom";
import { useApp } from "@/context/AppContext";
import { CheckCircle2 } from "lucide-react";

export default function Postulaciones() {
  const { postulaciones } = useApp();

  return (
    <div className="space-y-6" data-testid="postulaciones-page">
      <h1 className="font-heading text-4xl font-bold tracking-tight text-slate-900">Mis postulaciones</h1>
      <p className="text-base text-slate-600">Estas son las prácticas a las que ya postulaste desde el portal.</p>

      {postulaciones.length === 0 ? (
        <p className="rounded-2xl border border-dashed border-slate-300 p-10 text-center text-slate-500" data-testid="postulaciones-empty">
          Todavía no registras postulaciones.
        </p>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {postulaciones.map((a) => (
            <div key={a.id} className="rounded-2xl border border-slate-200 bg-white p-6" data-testid={`application-row-${a.practica_id}`}>
              <div className="flex items-start justify-between gap-3">
                <div>
                  <Link to={`/practica/${a.practica_id}`} className="font-heading text-lg font-semibold text-slate-900 hover:text-blue-700">
                    {a.practica.titulo}
                  </Link>
                  <p className="mt-1 text-sm text-slate-600">
                    {a.practica.empresa} · {a.practica.ciudad} · {a.practica.modalidad}
                  </p>
                </div>
                <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700">
                  <CheckCircle2 size={12} /> {a.estado || "Postulada"}
                </span>
              </div>
              <p className="mt-4 text-xs text-slate-500">
                Postulada el {new Date(a.fecha).toLocaleDateString("es-CL")} · modo {a.modo === "manual" ? "manual" : "predictivo"}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
