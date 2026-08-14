"""Recomendador híbrido liviano: TF-IDF + similitud coseno + características estructuradas + Logistic Regression."""
import re
import unicodedata
import numpy as np
from datetime import datetime, timezone
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics.pairwise import cosine_similarity

POSITIVE_TYPES = {"save", "apply", "feedback_positive", "compare"}
NEGATIVE_TYPES = {"feedback_negative"}
WEAK_POSITIVE_TYPES = {"view_detail", "click"}

STOPWORDS = {
    "de", "la", "el", "los", "las", "y", "o", "en", "con", "para", "un", "una", "del",
    "al", "por", "que", "se", "su", "sus", "es", "basico", "basica", "interes", "manejo",
    "conocimientos", "practica", "practicas", "junior", "asistente", "mas", "muy", "si",
}

SENSITIVITY = {"exploratorio": 0.55, "equilibrado": 1.0, "preciso": 1.45}


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


def norm(text: str) -> str:
    return strip_accents(str(text or "").lower())


def tokens(text: str) -> set:
    return {t for t in re.split(r"[^a-z0-9+#\.]+", norm(text)) if len(t) > 2 and t not in STOPWORDS}


def practice_text(p: dict) -> str:
    parts = [
        p.get("titulo", ""), p.get("tipo_practica", ""), p.get("requisitos_clave", ""),
        p.get("descripcion", ""), " ".join(p.get("responsabilidades", []) or []),
        p.get("por_que_interesa", ""), p.get("modalidad", ""), p.get("ciudad", ""),
        p.get("beneficios", ""),
    ]
    return norm(" ".join(parts))


def profile_text(perfil: dict) -> str:
    prefs = perfil.get("preferencias", {}) or {}
    parts = [
        perfil.get("mencion", ""), perfil.get("programa", ""), perfil.get("especialidad", ""),
        " ".join(perfil.get("habilidades", []) or []), " ".join(perfil.get("intereses", []) or []),
        str(prefs.get("modalidad", "")),
    ]
    return norm(" ".join(parts))


def duracion_rango(perfil: dict):
    raw = str((perfil.get("preferencias") or {}).get("duracion_min_max_meses", "1-12"))
    nums = re.findall(r"\d+", raw)
    if len(nums) >= 2:
        return int(nums[0]), int(nums[1])
    return 1, 12


def modalidad_familia(modalidad: str) -> set:
    m = norm(modalidad)
    fam = set()
    if "remoto parcial" in m or "hibrid" in m or "2 dias" in m:
        fam.update({"remoto_parcial", "hibrido"})
    if "remoto" in m and "parcial" not in m:
        fam.add("remoto")
    if "presencial" in m:
        fam.add("presencial")
    if "hibrid" in m:
        fam.add("hibrido")
    return fam or {"otro"}


class Recomendador:
    """Determinista: mismos datos => mismas recomendaciones."""

    def __init__(self, practicas: list):
        self.practicas = sorted(practicas, key=lambda p: p["id"])
        self.corpus = [practice_text(p) for p in self.practicas]
        self.vectorizer = TfidfVectorizer(sublinear_tf=True, ngram_range=(1, 1), min_df=1)
        self.matrix = self.vectorizer.fit_transform(self.corpus)
        self.index = {p["id"]: i for i, p in enumerate(self.practicas)}

    # ---------- características ----------
    def features(self, perfil: dict, p: dict, behavior_centroid=None) -> dict:
        pt = self.vectorizer.transform([profile_text(perfil)])
        i = self.index[p["id"]]
        sim = float(cosine_similarity(pt, self.matrix[i])[0][0])

        p_tokens = tokens(practice_text(p))
        hab = perfil.get("habilidades", []) or []
        skill_hits = [h for h in hab if tokens(h) & p_tokens]
        int_list = perfil.get("intereses", []) or []
        interest_hits = [x for x in int_list if tokens(x) & p_tokens]

        prefs = perfil.get("preferencias", {}) or {}
        mod_match = 1.0 if modalidad_familia(prefs.get("modalidad", "")) & modalidad_familia(p.get("modalidad", "")) else 0.0

        dmin, dmax = duracion_rango(perfil)
        dur = p.get("duracion_meses") or 0
        dur_ok = 1.0 if dmin <= dur <= dmax else 0.0

        esp_tokens = tokens(perfil.get("especialidad", ""))
        esp_match = len(esp_tokens & p_tokens) / max(len(esp_tokens), 1)

        beh = 0.0
        if behavior_centroid is not None:
            beh = float(cosine_similarity(behavior_centroid, self.matrix[i])[0][0])

        return {
            "sim": sim,
            "skill": len(skill_hits) / max(len(hab), 1),
            "interest": len(interest_hits) / max(len(int_list), 1),
            "modalidad": mod_match,
            "ciudad": 0.0,
            "duracion": dur_ok,
            "especialidad": min(esp_match, 1.0),
            "behavior": beh,
            "_skill_hits": skill_hits,
            "_interest_hits": interest_hits,
        }

    @staticmethod
    def vector(f: dict) -> list:
        return [f["sim"], f["skill"], f["interest"], f["modalidad"], f["duracion"], f["especialidad"]]

    # ---------- señales de comportamiento ----------
    def behavior(self, interacciones: list):
        pos_ids, neg_ids, weights = [], [], {}
        for it in interacciones:
            pid = it.get("practica_id")
            tipo = it.get("tipo_interaccion")
            if pid is None or pid not in self.index:
                continue
            if tipo in POSITIVE_TYPES:
                pos_ids.append(pid)
                weights[pid] = weights.get(pid, 0) + 2
            elif tipo in WEAK_POSITIVE_TYPES:
                weights[pid] = weights.get(pid, 0) + 1
            elif tipo in NEGATIVE_TYPES:
                neg_ids.append(pid)
                weights[pid] = weights.get(pid, 0) - 3
        centroid = None
        strong = [pid for pid, w in sorted(weights.items()) if w > 0]
        if strong:
            rows = [self.matrix[self.index[pid]] for pid in strong]
            centroid = sum(rows) / len(rows)
        return centroid, set(pos_ids), set(neg_ids), weights

    def _train(self, perfil, interacciones, centroid):
        labels, X = [], []
        seen = {}
        for it in interacciones:
            pid = it.get("practica_id")
            tipo = it.get("tipo_interaccion")
            if pid not in self.index:
                continue
            if tipo in POSITIVE_TYPES:
                seen[pid] = 1
            elif tipo in NEGATIVE_TYPES:
                seen[pid] = 0
        for pid, y in sorted(seen.items()):
            X.append(self.vector(self.features(perfil, self.practicas[self.index[pid]])))
            labels.append(y)
        if len(set(labels)) < 2 or len(labels) < 4:
            return None
        model = LogisticRegression(max_iter=500, random_state=42)
        model.fit(np.array(X), np.array(labels))
        return model

    # ---------- ranking ----------
    def recomendar(self, perfil: dict, interacciones: list, sensibilidad="equilibrado",
                   personalizacion=True, filtros=None, limit=None):
        centroid, pos, neg, weights = self.behavior(interacciones) if personalizacion else (None, set(), set(), {})
        model = self._train(perfil, interacciones, centroid) if personalizacion else None
        k = SENSITIVITY.get(sensibilidad, 1.0)

        candidatos = [p for p in self.practicas if _pasa_filtros(p, filtros)]
        results = []
        for p in candidatos:
            f = self.features(perfil, p, centroid)
            base = (
                3.2 * f["sim"] + 2.4 * f["skill"] + 1.8 * f["interest"]
                + 0.9 * f["modalidad"] + 0.5 * f["duracion"] + 1.2 * f["especialidad"]
            )
            score = base * k
            if centroid is not None:
                score += 1.6 * f["behavior"] * k
            if model is not None:
                prob = float(model.predict_proba(np.array([self.vector(f)]))[0][1])
                score = 0.6 * score + 2.5 * prob
            if p["id"] in neg:
                score -= 4.0
            if sensibilidad == "exploratorio":
                score += 0.35 * (1 - f["sim"])
            results.append((score, p, f, model is not None))

        results.sort(key=lambda r: (-r[0], r[1]["id"]))
        salida = []
        for score, p, f, used_model in results:
            item = dict(p)
            item["explicaciones"] = self.explicar(perfil, f, p, interacciones)
            item["senales"] = self.senales(f, interacciones)
            item["fuente_modelo"] = "predictivo" if used_model else "contenido"
            salida.append(item)
        return salida[:limit] if limit else salida

    # ---------- explicabilidad ----------
    def explicar(self, perfil, f, p, interacciones):
        exp = []
        if f["_skill_hits"]:
            hs = ", ".join(h.split(" (")[0] for h in f["_skill_hits"][:2])
            exp.append({"texto": f"Recomendado porque coincide con tus habilidades en {hs}.", "senal": "Habilidades"})
        if f["_interest_hits"]:
            it = ", ".join(f["_interest_hits"][:2]).lower()
            exp.append({"texto": f"Recomendado porque has mostrado interés en {it}.", "senal": "Intereses"})
        if f["especialidad"] > 0:
            exp.append({"texto": f"Recomendado porque coincide con tu especialidad en {perfil.get('especialidad')}.", "senal": "Perfil académico"})
        if f["modalidad"] == 1.0:
            exp.append({"texto": f"Recomendado porque su modalidad ({p.get('modalidad')}) coincide con tu preferencia.", "senal": "Preferencias"})
        mods_hist = {norm(x) for x in _modalidades_interactuadas(interacciones, self.practicas, self.index)}
        if mods_hist and modalidad_familia(p.get("modalidad", "")) & {m for mm in mods_hist for m in modalidad_familia(mm)}:
            exp.append({"texto": "Recomendado porque has interactuado anteriormente con prácticas de esta modalidad.", "senal": "Historial de interacción"})
        if f["duracion"] == 1.0:
            exp.append({"texto": f"Su duración de {p.get('duracion')} está dentro del rango que prefieres.", "senal": "Preferencias"})
        if not exp:
            exp.append({"texto": "Recomendado porque amplía tu exploración hacia áreas distintas a tu perfil habitual.", "senal": "Exploración"})
        return exp[:3]

    def senales(self, f, interacciones):
        hist = min(len([i for i in interacciones if i.get("practica_id") is not None]) / 8.0, 1.0)
        def nivel(v):
            return max(1, min(5, int(round(v * 5)))) if v > 0 else 0
        return [
            {"nombre": "Competencias técnicas", "nivel": nivel(min(f["skill"] * 1.6, 1.0))},
            {"nombre": "Intereses", "nivel": nivel(min(f["interest"] * 1.6, 1.0))},
            {"nombre": "Especialidad académica", "nivel": nivel(f["especialidad"])},
            {"nombre": "Modalidad", "nivel": nivel(f["modalidad"] * 0.9)},
            {"nombre": "Ubicación y duración", "nivel": nivel(f["duracion"] * 0.8)},
            {"nombre": "Historial de interacción", "nivel": nivel(max(hist, f["behavior"]))},
        ]

    # ---------- qué aprendió el sistema ----------
    def aprendizajes(self, perfil, interacciones):
        conteo_tipo, conteo_mod, conteo_skill = {}, {}, {}
        for it in interacciones:
            pid = it.get("practica_id")
            if pid not in self.index:
                continue
            peso = 2 if it.get("tipo_interaccion") in POSITIVE_TYPES else 1
            if it.get("tipo_interaccion") in NEGATIVE_TYPES:
                continue
            p = self.practicas[self.index[pid]]
            conteo_tipo[p["tipo_practica"]] = conteo_tipo.get(p["tipo_practica"], 0) + peso
            conteo_mod[p["modalidad"]] = conteo_mod.get(p["modalidad"], 0) + peso
            for tok in tokens(p.get("requisitos_clave", "")):
                conteo_skill[tok] = conteo_skill.get(tok, 0) + peso

        def confianza(n):
            return "Confianza alta" if n >= 6 else ("Confianza media" if n >= 3 else "Confianza baja")

        out = []
        for tipo, n in sorted(conteo_tipo.items(), key=lambda x: (-x[1], x[0]))[:3]:
            out.append({
                "titulo": f"Interés en prácticas de {tipo}",
                "detalle": f"Has interactuado con {n} señal(es) relacionadas con prácticas del área {tipo}.",
                "confianza": confianza(n),
            })
        for mod, n in sorted(conteo_mod.items(), key=lambda x: (-x[1], x[0]))[:1]:
            out.append({
                "titulo": f"Preferencia por modalidad {mod}",
                "detalle": "Tus interacciones recientes se concentran en oportunidades con esta modalidad.",
                "confianza": confianza(n),
            })
        top_skills = [s for s, n in sorted(conteo_skill.items(), key=lambda x: (-x[1], x[0]))[:4]]
        if top_skills:
            out.append({
                "titulo": "Competencias que estás explorando",
                "detalle": "Aparecen con frecuencia en las prácticas que revisas: " + ", ".join(top_skills) + ".",
                "confianza": confianza(len(top_skills) + 1),
            })
        if not out:
            out.append({
                "titulo": "Aún estamos conociéndote",
                "detalle": "Por ahora las recomendaciones se basan en tu perfil académico, habilidades e intereses declarados.",
                "confianza": "Confianza baja",
            })
        return out


def _modalidades_interactuadas(interacciones, practicas, index):
    mods = []
    for it in interacciones:
        pid = it.get("practica_id")
        if pid in index and it.get("tipo_interaccion") in POSITIVE_TYPES | WEAK_POSITIVE_TYPES:
            mods.append(practicas[index[pid]].get("modalidad", ""))
    return mods


def _pasa_filtros(p: dict, filtros) -> bool:
    if not filtros:
        return True
    q = norm(filtros.get("q") or "")
    if q:
        texto = practice_text(p)
        if not all(tok in texto for tok in q.split()):
            return False
    ciudad = filtros.get("ciudad")
    if ciudad and ciudad != "todas" and norm(ciudad) not in norm(p["ciudad"]):
        return False
    modalidad = filtros.get("modalidad")
    if modalidad and modalidad != "todas" and not (modalidad_familia(modalidad) & modalidad_familia(p["modalidad"])):
        return False
    tipo = filtros.get("tipo_practica")
    if tipo and tipo != "todos" and norm(tipo) != norm(p["tipo_practica"]):
        return False
    dur = filtros.get("duracion")
    if dur and dur != "todas":
        m = p.get("duracion_meses") or 0
        if dur == "1-3" and not (1 <= m <= 3):
            return False
        if dur == "4-6" and not (4 <= m <= 6):
            return False
        if dur == "6+" and m < 6:
            return False
    return True
