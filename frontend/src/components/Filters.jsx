import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const DURACIONES = [
  { value: "todas", label: "Cualquier duración" },
  { value: "1-3", label: "1 a 3 meses" },
  { value: "4-6", label: "4 a 6 meses" },
  { value: "6+", label: "6 meses o más" },
];

export const Filters = ({ facets, filtros, onChange }) => {
  const campo = (key, label, options, testid) => (
    <div className="flex-1 min-w-[180px]">
      <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-slate-500">{label}</label>
      <Select value={filtros[key]} onValueChange={(v) => onChange(key, v)}>
        <SelectTrigger data-testid={testid} className="rounded-xl border-slate-200 bg-white text-sm">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {options.map((o) => (
            <SelectItem key={o.value} value={o.value}>
              {o.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );

  return (
    <div className="flex flex-wrap gap-4 rounded-2xl border border-slate-200 bg-white p-5" data-testid="filters-panel">
      {campo("ciudad", "Ciudad", [{ value: "todas", label: "Todas las ciudades" }, ...(facets.ciudades || []).map((c) => ({ value: c, label: c }))], "filter-ciudad")}
      {campo("modalidad", "Modalidad", [{ value: "todas", label: "Todas las modalidades" }, ...(facets.modalidades || []).map((c) => ({ value: c, label: c }))], "filter-modalidad")}
      {campo("duracion", "Duración", DURACIONES, "filter-duracion")}
      {campo("tipo_practica", "Tipo de práctica", [{ value: "todos", label: "Todos los tipos" }, ...(facets.tipos || []).map((c) => ({ value: c, label: c }))], "filter-tipo")}
    </div>
  );
};
