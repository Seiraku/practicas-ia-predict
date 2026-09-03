import { useState } from "react";
import { Plus, X } from "lucide-react";
import { toast } from "sonner";
import { editarPerfilSesion, registrarEvento } from "@/lib/testApi";

const CAMPOS = [
  { campo: "habilidades", titulo: "Habilidades", placeholder: "Ej: Investigación UX" },
  { campo: "intereses", titulo: "Intereses", placeholder: "Ej: Diseño de interfaces" },
];

export const TestProfile = ({ estado, onEstado }) => {
  const sessionId = estado.sesion.id;
  const perfil = estado.perfil || {};
  const [valores, setValores] = useState({ habilidades: "", intereses: "" });

  const enviar = async (campo, valor, accion) => {
    try {
      await editarPerfilSesion(sessionId, campo, valor, accion);
      setValores((v) => ({ ...v, [campo]: "" }));
      toast.success(accion === "add" ? `«${valor}» agregado a tu perfil` : `«${valor}» quitado de tu perfil`);
      await onEstado();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "No se pudo actualizar tu perfil");
    }
  };

  return (
    <div className="space-y-6" data-testid="test-profile-view">
      <section className="rounded-2xl border border-slate-200 bg-white p-7">
        <h2 className="font-heading text-2xl font-semibold text-slate-800">{perfil.nombre}</h2>
        <div className="mt-5 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {[
            ["Carrera", perfil.programa],
            ["Mención", perfil.mencion],
            ["Nivel", perfil.ano],
            ["Especialidad", perfil.especialidad],
          ].map(([k, v]) => (
            <div key={k}>
              <p className="text-xs uppercase tracking-wide text-slate-500">{k}</p>
              <p className="mt-1 text-sm text-slate-800">{v}</p>
            </div>
          ))}
        </div>
      </section>

      {CAMPOS.map(({ campo, titulo, placeholder }) => (
        <section key={campo} className="rounded-2xl border border-slate-200 bg-white p-7" data-testid={`test-profile-${campo}`}>
          <h3 className="font-heading text-lg font-medium text-slate-800">{titulo}</h3>
          <form
            className="mt-4 flex flex-wrap gap-3"
            onSubmit={async (e) => {
              e.preventDefault();
              const valor = valores[campo].trim();
              if (!valor) return;
              await registrarEvento(sessionId, "CLICK", "test_profile", { accion: "agregar", campo });
              await enviar(campo, valor, "add");
            }}
          >
            <input
              data-testid={`test-profile-input-${campo}`}
              value={valores[campo]}
              onChange={(e) => setValores((v) => ({ ...v, [campo]: e.target.value }))}
              placeholder={placeholder}
              className="min-w-[240px] flex-1 rounded-full border border-slate-200 bg-white px-5 py-3 text-sm outline-none transition-colors duration-200 focus:border-blue-600 focus:ring-2 focus:ring-blue-600/20"
            />
            <button
              type="submit"
              data-testid={`test-profile-add-${campo}`}
              className="inline-flex items-center gap-1.5 rounded-full bg-blue-700 px-6 py-3 text-sm font-semibold text-white transition-colors duration-200 hover:bg-blue-800"
            >
              <Plus size={15} /> Agregar
            </button>
          </form>
          <div className="mt-5 flex flex-wrap gap-2">
            {(perfil[campo] || []).map((v) => (
              <span
                key={v}
                data-testid={`test-profile-chip-${v}`}
                className="inline-flex items-center gap-2 rounded-full bg-slate-100 px-3 py-1.5 text-xs text-slate-700"
              >
                {v}
                <button
                  data-testid={`test-profile-remove-${v}`}
                  onClick={() => enviar(campo, v, "remove")}
                  className="text-slate-400 transition-colors duration-200 hover:text-rose-600"
                  aria-label={`Quitar ${v}`}
                >
                  <X size={13} />
                </button>
              </span>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
};
