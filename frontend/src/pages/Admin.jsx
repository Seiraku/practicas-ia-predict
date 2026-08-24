import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useApp } from "@/context/AppContext";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter } from "@/components/ui/dialog";
import { Plus, Pencil, Trash2 } from "lucide-react";
import { toast } from "sonner";

const PRACTICA_VACIA = {
  titulo: "", empresa: "", ciudad: "Santiago de Chile", modalidad: "Híbrido", duracion_meses: 3,
  requisitos_clave: "", beneficios: "", por_que_interesa: "", tipo_practica: "", descripcion: "",
  responsabilidades: "",
};

const PERFIL_VACIO = {
  nombre: "", programa: "Ingeniería en Informática", mencion: "", ano: "3", especialidad: "",
  habilidades: "", intereses: "", modalidad_preferida: "Híbrido", duracion_min_max_meses: "3-6",
};

const Campo = ({ label, value, onChange, testid, textarea = false, type = "text", hint }) => (
  <label className="block">
    <span className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-slate-500">{label}</span>
    {textarea ? (
      <textarea
        data-testid={testid}
        value={value}
        rows={3}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm outline-none transition-colors duration-200 focus:border-blue-600 focus:ring-2 focus:ring-blue-600/20"
      />
    ) : (
      <input
        data-testid={testid}
        type={type}
        value={value}
        onChange={(e) => onChange(type === "number" ? Number(e.target.value) : e.target.value)}
        className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm outline-none transition-colors duration-200 focus:border-blue-600 focus:ring-2 focus:ring-blue-600/20"
      />
    )}
    {hint && <span className="mt-1 block text-xs text-slate-400">{hint}</span>}
  </label>
);

export default function Admin() {
  const { bump, version } = useApp();
  const [tab, setTab] = useState("practicas");
  const [practicas, setPracticas] = useState([]);
  const [perfiles, setPerfiles] = useState([]);
  const [form, setForm] = useState(null);
  const [editId, setEditId] = useState(null);

  useEffect(() => {
    Promise.all([api.get("/practices"), api.get("/profiles")]).then(([p, u]) => {
      setPracticas(p.data);
      setPerfiles(u.data);
    });
  }, [version]);

  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  const abrirPractica = (p = null) => {
    setEditId(p?.id ?? null);
    setForm(p ? { ...PRACTICA_VACIA, ...p, responsabilidades: (p.responsabilidades || []).join("\n") } : { ...PRACTICA_VACIA });
    setTab("practicas");
  };

  const abrirPerfil = (p = null) => {
    setEditId(p?.id ?? null);
    setForm(
      p
        ? {
            ...PERFIL_VACIO, ...p,
            habilidades: (p.habilidades || []).join(", "),
            intereses: (p.intereses || []).join(", "),
            modalidad_preferida: p.preferencias?.modalidad || "",
            duracion_min_max_meses: p.preferencias?.duracion_min_max_meses || "3-6",
          }
        : { ...PERFIL_VACIO }
    );
    setTab("perfiles");
  };

  const guardar = async () => {
    try {
      if (tab === "practicas") {
        const body = {
          ...form,
          responsabilidades: String(form.responsabilidades || "").split("\n").map((s) => s.trim()).filter(Boolean),
        };
        delete body.id;
        delete body.duracion;
        if (!body.titulo || !body.empresa || !body.tipo_practica) return toast.error("Completa título, empresa y tipo");
        editId ? await api.put(`/admin/practices/${editId}`, body) : await api.post("/admin/practices", body);
      } else {
        const body = {
          ...form,
          habilidades: String(form.habilidades || "").split(",").map((s) => s.trim()).filter(Boolean),
          intereses: String(form.intereses || "").split(",").map((s) => s.trim()).filter(Boolean),
        };
        delete body.id;
        delete body.preferencias;
        if (!body.nombre || !body.especialidad) return toast.error("Completa nombre y especialidad");
        editId ? await api.put(`/admin/profiles/${editId}`, body) : await api.post("/admin/profiles", body);
      }
      toast.success("Guardado correctamente");
      setForm(null);
      setEditId(null);
      bump();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "No se pudo guardar");
    }
  };

  const borrar = async (tipo, id) => {
    try {
      await api.delete(`/admin/${tipo}/${id}`);
      toast.success("Eliminado");
      bump();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "No se pudo eliminar");
    }
  };

  return (
    <div className="space-y-8" data-testid="admin-page">
      <div>
        <h1 className="font-heading text-4xl font-bold tracking-tight text-slate-900">Panel de prácticas y perfiles</h1>
        <p className="mt-3 max-w-2xl text-base text-slate-600">
          Agrega, edita o elimina prácticas y perfiles sin tocar el código. El recomendador se recalcula al guardar.
        </p>
      </div>

      <div className="flex rounded-full border border-slate-200 bg-slate-100 p-1 sm:w-fit">
        {[
          { key: "practicas", label: "Prácticas" },
          { key: "perfiles", label: "Perfiles" },
        ].map((t) => (
          <button
            key={t.key}
            data-testid={`admin-tab-${t.key}`}
            onClick={() => { setTab(t.key); setForm(null); }}
            className={`rounded-full px-6 py-2 text-sm font-semibold transition-colors duration-200 ${
              tab === t.key ? "bg-white text-blue-700 shadow-sm" : "text-slate-600 hover:text-slate-900"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "practicas" ? (
        <section className="space-y-4">
          <button
            data-testid="admin-new-practice"
            onClick={() => abrirPractica()}
            className="inline-flex items-center gap-2 rounded-full bg-blue-700 px-5 py-2.5 text-sm font-semibold text-white transition-colors duration-200 hover:bg-blue-800"
          >
            <Plus size={15} /> Nueva práctica
          </button>
          <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white">
            <table className="w-full min-w-[720px] text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-5 py-3">Título</th>
                  <th className="px-5 py-3">Empresa</th>
                  <th className="px-5 py-3">Ciudad</th>
                  <th className="px-5 py-3">Modalidad</th>
                  <th className="px-5 py-3">Tipo</th>
                  <th className="px-5 py-3">Acciones</th>
                </tr>
              </thead>
              <tbody>
                {practicas.map((p) => (
                  <tr key={p.id} className="border-t border-slate-100" data-testid={`admin-practice-row-${p.id}`}>
                    <td className="px-5 py-4 font-medium text-slate-900">{p.titulo}</td>
                    <td className="px-5 py-4 text-slate-600">{p.empresa}</td>
                    <td className="px-5 py-4 text-slate-600">{p.ciudad}</td>
                    <td className="px-5 py-4 text-slate-600">{p.modalidad}</td>
                    <td className="px-5 py-4 text-slate-600">{p.tipo_practica}</td>
                    <td className="px-5 py-4">
                      <div className="flex gap-2">
                        <button
                          data-testid={`admin-edit-practice-${p.id}`}
                          onClick={() => abrirPractica(p)}
                          className="inline-flex items-center gap-1 rounded-full border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors duration-200 hover:border-blue-600 hover:text-blue-700"
                        >
                          <Pencil size={12} /> Editar
                        </button>
                        <button
                          data-testid={`admin-delete-practice-${p.id}`}
                          onClick={() => borrar("practices", p.id)}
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
        </section>
      ) : (
        <section className="space-y-4">
          <button
            data-testid="admin-new-profile"
            onClick={() => abrirPerfil()}
            className="inline-flex items-center gap-2 rounded-full bg-blue-700 px-5 py-2.5 text-sm font-semibold text-white transition-colors duration-200 hover:bg-blue-800"
          >
            <Plus size={15} /> Nuevo perfil
          </button>
          <div className="grid gap-4 md:grid-cols-2">
            {perfiles.map((p) => (
              <div key={p.id} className="rounded-2xl border border-slate-200 bg-white p-6" data-testid={`admin-profile-row-${p.id}`}>
                <h3 className="font-heading text-lg font-semibold text-slate-900">{p.nombre}</h3>
                <p className="mt-1 text-sm text-slate-600">{p.programa} · {p.especialidad} · {p.ano}º año</p>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {(p.habilidades || []).map((h) => (
                    <span key={h} className="rounded-full bg-slate-100 px-2.5 py-1 text-xs text-slate-700">{h}</span>
                  ))}
                </div>
                <div className="mt-4 flex gap-2">
                  <button
                    data-testid={`admin-edit-profile-${p.id}`}
                    onClick={() => abrirPerfil(p)}
                    className="inline-flex items-center gap-1 rounded-full border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors duration-200 hover:border-blue-600 hover:text-blue-700"
                  >
                    <Pencil size={12} /> Editar
                  </button>
                  <button
                    data-testid={`admin-delete-profile-${p.id}`}
                    onClick={() => borrar("profiles", p.id)}
                    className="inline-flex items-center gap-1 rounded-full border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 transition-colors duration-200 hover:border-rose-400 hover:text-rose-600"
                  >
                    <Trash2 size={12} /> Eliminar
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      <Dialog open={!!form} onOpenChange={(o) => !o && setForm(null)}>
        <DialogContent className="max-h-[85vh] overflow-y-auto rounded-2xl sm:max-w-2xl" data-testid="admin-dialog">
          <DialogHeader>
            <DialogTitle className="font-heading">
              {editId ? "Editar" : "Nueva"} {tab === "practicas" ? "práctica" : "perfil"}
            </DialogTitle>
            <DialogDescription className="text-sm text-slate-500">
              Los cambios se guardan en la base de datos y el recomendador se recalcula al instante.
            </DialogDescription>
          </DialogHeader>
          {form && tab === "practicas" && (
            <div className="grid gap-4 sm:grid-cols-2">
              <Campo label="Título" value={form.titulo} onChange={(v) => set("titulo", v)} testid="input-titulo" />
              <Campo label="Empresa" value={form.empresa} onChange={(v) => set("empresa", v)} testid="input-empresa" />
              <Campo label="Ciudad" value={form.ciudad} onChange={(v) => set("ciudad", v)} testid="input-ciudad" />
              <Campo label="Modalidad" value={form.modalidad} onChange={(v) => set("modalidad", v)} testid="input-modalidad" />
              <Campo label="Duración (meses)" type="number" value={form.duracion_meses} onChange={(v) => set("duracion_meses", v)} testid="input-duracion" />
              <Campo label="Tipo de práctica" value={form.tipo_practica} onChange={(v) => set("tipo_practica", v)} testid="input-tipo" />
              <div className="sm:col-span-2">
                <Campo label="Requisitos clave" value={form.requisitos_clave} onChange={(v) => set("requisitos_clave", v)} testid="input-requisitos" hint="Separa con punto y coma (;)" />
              </div>
              <div className="sm:col-span-2">
                <Campo label="Beneficios" value={form.beneficios} onChange={(v) => set("beneficios", v)} testid="input-beneficios" hint="Separa con punto y coma (;)" />
              </div>
              <div className="sm:col-span-2">
                <Campo label="Descripción" textarea value={form.descripcion} onChange={(v) => set("descripcion", v)} testid="input-descripcion" />
              </div>
              <div className="sm:col-span-2">
                <Campo label="Responsabilidades" textarea value={form.responsabilidades} onChange={(v) => set("responsabilidades", v)} testid="input-responsabilidades" hint="Una por línea" />
              </div>
            </div>
          )}
          {form && tab === "perfiles" && (
            <div className="grid gap-4 sm:grid-cols-2">
              <Campo label="Nombre" value={form.nombre} onChange={(v) => set("nombre", v)} testid="input-nombre" />
              <Campo label="Carrera" value={form.programa} onChange={(v) => set("programa", v)} testid="input-programa" />
              <Campo label="Mención" value={form.mencion} onChange={(v) => set("mencion", v)} testid="input-mencion" />
              <Campo label="Año" value={form.ano} onChange={(v) => set("ano", v)} testid="input-ano" />
              <Campo label="Especialidad" value={form.especialidad} onChange={(v) => set("especialidad", v)} testid="input-especialidad" />
              <Campo label="Modalidad preferida" value={form.modalidad_preferida} onChange={(v) => set("modalidad_preferida", v)} testid="input-modalidad-pref" />
              <Campo label="Duración preferida" value={form.duracion_min_max_meses} onChange={(v) => set("duracion_min_max_meses", v)} testid="input-duracion-pref" hint="Formato 3-6" />
              <div className="sm:col-span-2">
                <Campo label="Habilidades" value={form.habilidades} onChange={(v) => set("habilidades", v)} testid="input-habilidades" hint="Separa con comas" />
              </div>
              <div className="sm:col-span-2">
                <Campo label="Intereses" value={form.intereses} onChange={(v) => set("intereses", v)} testid="input-intereses" hint="Separa con comas" />
              </div>
            </div>
          )}
          <DialogFooter>
            <button
              data-testid="admin-cancel"
              onClick={() => setForm(null)}
              className="rounded-full border border-slate-200 px-4 py-2 text-sm font-medium text-slate-700 transition-colors duration-200 hover:border-slate-400"
            >
              Cancelar
            </button>
            <button
              data-testid="admin-save"
              onClick={guardar}
              className="rounded-full bg-blue-700 px-5 py-2 text-sm font-semibold text-white transition-colors duration-200 hover:bg-blue-800"
            >
              Guardar
            </button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
