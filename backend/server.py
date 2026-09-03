from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import uuid
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional, Literal
from datetime import datetime, timezone

from data_seed import PRACTICAS, PERFILES
from recommender import Recomendador, _pasa_filtros
import test_mode

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

client = AsyncIOMotorClient(os.environ['MONGO_URL'])
db = client[os.environ['DB_NAME']]

app = FastAPI(title="UniPrácticas AI")
api = APIRouter(prefix="/api")
logger = logging.getLogger(__name__)

PRACTICAS_CACHE = [dict(p) for p in PRACTICAS]
PERFILES_CACHE = [dict(p) for p in PERFILES]
recomendador = Recomendador(PRACTICAS_CACHE)


async def reload_cache():
    global PRACTICAS_CACHE, PERFILES_CACHE, recomendador
    pr = await db.practicas.find({}, {"_id": 0}).sort("id", 1).to_list(1000)
    pe = await db.perfiles.find({}, {"_id": 0}).sort("id", 1).to_list(1000)
    if pr:
        PRACTICAS_CACHE = pr
    if pe:
        PERFILES_CACHE = pe
    recomendador = Recomendador(PRACTICAS_CACHE)

TIPOS_INTERACCION = {
    "search", "view_detail", "save", "unsave", "compare", "uncompare", "apply",
    "feedback_positive", "feedback_negative", "filter", "click", "move_state", "mode_change",
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------- Modelos ----------------
class Interaccion(BaseModel):
    usuario_id: int
    practica_id: Optional[int] = None
    tipo_interaccion: str
    modo: Literal["manual", "predictive"] = "manual"
    detalle: Optional[str] = None


class InteraccionOut(Interaccion):
    id: str
    timestamp: str


class ItemRef(BaseModel):
    usuario_id: int
    practica_id: int
    modo: Literal["manual", "predictive"] = "manual"


class Feedback(BaseModel):
    usuario_id: int
    practica_id: int
    util: bool
    modo: Literal["manual", "predictive"] = "predictive"


class Config(BaseModel):
    usuario_id: int
    sensibilidad: Literal["exploratorio", "equilibrado", "preciso"] = "equilibrado"
    personalizacion: bool = True


class PracticaIn(BaseModel):
    titulo: str
    empresa: str
    ciudad: str
    modalidad: str
    duracion_meses: int = Field(3, ge=1, le=24)
    requisitos_clave: str
    beneficios: str = ""
    por_que_interesa: str = ""
    tipo_practica: str
    descripcion: str = ""
    responsabilidades: List[str] = []


class PerfilIn(BaseModel):
    nombre: str
    programa: str = "Ingeniería en Informática"
    mencion: str = ""
    ano: str = "3"
    especialidad: str
    habilidades: List[str] = []
    intereses: List[str] = []
    modalidad_preferida: str = ""
    duracion_min_max_meses: str = "3-6"


async def log_interaccion(usuario_id: int, tipo: str, modo: str, practica_id=None, detalle=None):
    doc = {
        "id": str(uuid.uuid4()), "usuario_id": usuario_id, "practica_id": practica_id,
        "tipo_interaccion": tipo, "modo": modo, "detalle": detalle, "timestamp": now_iso(),
    }
    await db.interacciones_usuario.insert_one(dict(doc))
    return doc


async def get_interacciones(usuario_id: int) -> List[dict]:
    docs = await db.interacciones_usuario.find({"usuario_id": usuario_id}, {"_id": 0}).sort("timestamp", 1).to_list(5000)
    return docs


async def get_config(usuario_id: int) -> dict:
    doc = await db.config_usuario.find_one({"usuario_id": usuario_id}, {"_id": 0})
    if not doc:
        doc = {"usuario_id": usuario_id, "sensibilidad": "equilibrado", "personalizacion": True,
               "actualizado": now_iso()}
        await db.config_usuario.insert_one(dict(doc))
    return doc


def perfil_por_id(usuario_id: int) -> dict:
    for p in PERFILES_CACHE:
        if p["id"] == usuario_id:
            return p
    raise HTTPException(404, "Perfil no encontrado")


def practica_por_id(pid: int) -> dict:
    for p in PRACTICAS_CACHE:
        if p["id"] == pid:
            return p
    raise HTTPException(404, "Práctica no encontrada")


# ---------------- Catálogo ----------------
@api.get("/")
async def root():
    return {"app": "UniPrácticas AI", "status": "ok"}


@api.get("/profiles")
async def profiles():
    return PERFILES_CACHE


class AtributosPerfilIn(BaseModel):
    habilidades: List[str] = []
    intereses: List[str] = []


@api.put("/profiles/{usuario_id}/attributes")
async def actualizar_atributos_perfil(usuario_id: int, body: AtributosPerfilIn):
    perfil_por_id(usuario_id)
    limpio = {
        "habilidades": [h.strip() for h in body.habilidades if h.strip()][:20],
        "intereses": [i.strip() for i in body.intereses if i.strip()][:20],
    }
    await db.perfiles.update_one({"id": usuario_id}, {"$set": limpio})
    await reload_cache()
    return perfil_por_id(usuario_id)


@api.get("/facets")
async def facets():
    return {
        "ciudades": ["Santiago de Chile", "Valparaíso", "Viña del Mar", "Rancagua"],
        "modalidades": ["Presencial", "Híbrido", "Remoto", "Remoto parcial"],
        "duraciones": ["1-3", "4-6", "6+"],
        "tipos": sorted({p["tipo_practica"] for p in PRACTICAS_CACHE}),
    }


@api.get("/practices")
async def practices(q: Optional[str] = None, ciudad: Optional[str] = None,
                    modalidad: Optional[str] = None, duracion: Optional[str] = None,
                    tipo_practica: Optional[str] = None):
    filtros = {"q": q, "ciudad": ciudad, "modalidad": modalidad, "duracion": duracion,
               "tipo_practica": tipo_practica}
    res = [p for p in PRACTICAS_CACHE if _pasa_filtros(p, filtros)]
    return sorted(res, key=lambda p: p["id"])


@api.get("/practices/{practica_id}")
async def practice_detail(practica_id: int, usuario_id: int = 1, modo: str = "manual"):
    p = dict(practica_por_id(practica_id))
    perfil = perfil_por_id(usuario_id)
    interacciones = await get_interacciones(usuario_id)
    cfg = await get_config(usuario_id)
    f = recomendador.features(perfil, p, recomendador.behavior(interacciones)[0] if cfg["personalizacion"] else None)
    p["explicaciones"] = recomendador.explicar(perfil, f, p, interacciones)
    p["senales"] = recomendador.senales(f, interacciones)
    relacionadas = [
        r for r in recomendador.recomendar(perfil, interacciones, cfg["sensibilidad"], cfg["personalizacion"])
        if r["id"] != practica_id and (r["tipo_practica"] == p["tipo_practica"] or r["ciudad"] == p["ciudad"])
    ][:3]
    p["relacionadas"] = [{k: r[k] for k in ("id", "titulo", "empresa", "ciudad", "modalidad", "duracion", "tipo_practica")} for r in relacionadas]
    return p


@api.get("/recommendations/{usuario_id}")
async def recommendations(usuario_id: int, q: Optional[str] = None, ciudad: Optional[str] = None,
                          modalidad: Optional[str] = None, duracion: Optional[str] = None,
                          tipo_practica: Optional[str] = None, limit: Optional[int] = None):
    perfil = perfil_por_id(usuario_id)
    interacciones = await get_interacciones(usuario_id)
    cfg = await get_config(usuario_id)
    filtros = {"q": q, "ciudad": ciudad, "modalidad": modalidad, "duracion": duracion,
               "tipo_practica": tipo_practica}
    items = recomendador.recomendar(perfil, interacciones, cfg["sensibilidad"], cfg["personalizacion"],
                                    filtros=filtros, limit=limit)
    return {
        "modo_modelo": items[0]["fuente_modelo"] if items else "contenido",
        "interacciones_consideradas": len(interacciones),
        "ultima_actualizacion": interacciones[-1]["timestamp"] if interacciones else None,
        "items": items,
    }


# ---------------- Interacciones ----------------
@api.post("/interactions", response_model=InteraccionOut)
async def create_interaction(body: Interaccion):
    if body.tipo_interaccion not in TIPOS_INTERACCION:
        raise HTTPException(400, "Tipo de interacción no válido")
    return await log_interaccion(body.usuario_id, body.tipo_interaccion, body.modo, body.practica_id, body.detalle)


@api.get("/interactions/{usuario_id}")
async def list_interactions(usuario_id: int):
    docs = await get_interacciones(usuario_id)
    resumen = {}
    for d in docs:
        resumen[d["tipo_interaccion"]] = resumen.get(d["tipo_interaccion"], 0) + 1
    return {"total": len(docs), "resumen": resumen, "items": docs[-200:]}


@api.post("/feedback")
async def feedback(body: Feedback):
    tipo = "feedback_positive" if body.util else "feedback_negative"
    doc = await log_interaccion(body.usuario_id, tipo, body.modo, body.practica_id)
    return {"ok": True, "interaccion": doc}


# ---------------- Guardadas / Comparación / Postulaciones ----------------
async def _add_item(coleccion: str, body: ItemRef, tipo_interaccion: str):
    practica_por_id(body.practica_id)
    existing = await db[coleccion].find_one({"usuario_id": body.usuario_id, "practica_id": body.practica_id}, {"_id": 0})
    if existing:
        return existing
    doc = {"id": str(uuid.uuid4()), "usuario_id": body.usuario_id, "practica_id": body.practica_id,
           "fecha": now_iso(), "modo": body.modo}
    if coleccion == "postulaciones":
        doc["estado"] = "Postulada"
    await db[coleccion].insert_one(dict(doc))
    await log_interaccion(body.usuario_id, tipo_interaccion, body.modo, body.practica_id)
    return doc


async def _list_items(coleccion: str, usuario_id: int):
    docs = await db[coleccion].find({"usuario_id": usuario_id}, {"_id": 0}).sort("fecha", 1).to_list(500)
    out = []
    for d in docs:
        p = next((x for x in PRACTICAS_CACHE if x["id"] == d["practica_id"]), None)
        if p:
            out.append({**d, "practica": p})
    return out


@api.post("/saved")
async def add_saved(body: ItemRef):
    return await _add_item("guardadas", body, "save")


@api.get("/saved/{usuario_id}")
async def list_saved(usuario_id: int):
    return await _list_items("guardadas", usuario_id)


@api.delete("/saved/{item_id}")
async def del_saved(item_id: str):
    doc = await db.guardadas.find_one({"id": item_id}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "No encontrado")
    await db.guardadas.delete_one({"id": item_id})
    await log_interaccion(doc["usuario_id"], "unsave", doc.get("modo", "manual"), doc["practica_id"])
    return {"ok": True}


@api.post("/compare")
async def add_compare(body: ItemRef):
    count = await db.comparaciones.count_documents({"usuario_id": body.usuario_id})
    existing = await db.comparaciones.find_one({"usuario_id": body.usuario_id, "practica_id": body.practica_id})
    if count >= 3 and not existing:
        raise HTTPException(400, "Puedes comparar hasta 3 prácticas")
    return await _add_item("comparaciones", body, "compare")


@api.get("/compare/{usuario_id}")
async def list_compare(usuario_id: int):
    return await _list_items("comparaciones", usuario_id)


@api.delete("/compare/{item_id}")
async def del_compare(item_id: str):
    doc = await db.comparaciones.find_one({"id": item_id}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "No encontrado")
    await db.comparaciones.delete_one({"id": item_id})
    await log_interaccion(doc["usuario_id"], "uncompare", doc.get("modo", "manual"), doc["practica_id"])
    return {"ok": True}


@api.post("/applications")
async def add_application(body: ItemRef):
    return await _add_item("postulaciones", body, "apply")


@api.get("/applications/{usuario_id}")
async def list_applications(usuario_id: int):
    return await _list_items("postulaciones", usuario_id)


@api.delete("/applications/{item_id}")
async def del_application(item_id: str):
    await db.postulaciones.delete_one({"id": item_id})
    return {"ok": True}


# ---------------- Perfil / señales / configuración ----------------
@api.get("/profile/{usuario_id}/signals")
async def profile_signals(usuario_id: int):
    perfil = perfil_por_id(usuario_id)
    interacciones = await get_interacciones(usuario_id)
    cfg = await get_config(usuario_id)
    aprendizajes = recomendador.aprendizajes(perfil, interacciones)
    return {
        "perfil": perfil,
        "aprendizajes": aprendizajes,
        "configuracion": cfg,
        "interacciones_consideradas": len(interacciones),
        "ultima_actualizacion": interacciones[-1]["timestamp"] if interacciones else None,
    }


@api.get("/settings/{usuario_id}")
async def get_settings(usuario_id: int):
    return await get_config(usuario_id)


@api.put("/settings")
async def put_settings(body: Config):
    doc = {"usuario_id": body.usuario_id, "sensibilidad": body.sensibilidad,
           "personalizacion": body.personalizacion, "actualizado": now_iso()}
    await db.config_usuario.update_one({"usuario_id": body.usuario_id}, {"$set": doc}, upsert=True)
    return doc


@api.get("/metrics/{usuario_id}")
async def metrics(usuario_id: int):
    docs = await get_interacciones(usuario_id)
    por_modo = {"manual": 0, "predictive": 0}
    por_tipo = {}
    for d in docs:
        por_modo[d.get("modo", "manual")] = por_modo.get(d.get("modo", "manual"), 0) + 1
        por_tipo[d["tipo_interaccion"]] = por_tipo.get(d["tipo_interaccion"], 0) + 1
    return {"total_interacciones": len(docs), "por_modo": por_modo, "por_tipo": por_tipo,
            "practicas_exploradas": len({d["practica_id"] for d in docs if d.get("practica_id")})}


@api.post("/reset/{usuario_id}")
async def reset_usuario(usuario_id: int):
    for col in ("interacciones_usuario", "guardadas", "comparaciones", "postulaciones"):
        await db[col].delete_many({"usuario_id": usuario_id})
    await db.config_usuario.delete_one({"usuario_id": usuario_id})
    return {"ok": True}


# ---------------- Administración de prácticas y perfiles ----------------
def _duracion_texto(meses: int) -> str:
    return f"{meses} mes" if meses == 1 else f"{meses} meses"


@api.post("/admin/practices")
async def crear_practica(body: PracticaIn):
    nuevo_id = max([p["id"] for p in PRACTICAS_CACHE], default=0) + 1
    doc = body.model_dump()
    doc["id"] = nuevo_id
    doc["duracion"] = _duracion_texto(body.duracion_meses)
    await db.practicas.insert_one(dict(doc))
    await reload_cache()
    return doc


@api.put("/admin/practices/{practica_id}")
async def editar_practica(practica_id: int, body: PracticaIn):
    practica_por_id(practica_id)
    doc = body.model_dump()
    doc["duracion"] = _duracion_texto(body.duracion_meses)
    await db.practicas.update_one({"id": practica_id}, {"$set": doc})
    await reload_cache()
    return {**doc, "id": practica_id}


@api.delete("/admin/practices/{practica_id}")
async def borrar_practica(practica_id: int):
    practica_por_id(practica_id)
    if len(PRACTICAS_CACHE) <= 1:
        raise HTTPException(400, "Debe existir al menos una práctica")
    await db.practicas.delete_one({"id": practica_id})
    for col in ("guardadas", "comparaciones", "postulaciones"):
        await db[col].delete_many({"practica_id": practica_id})
    await reload_cache()
    return {"ok": True}


@api.post("/admin/profiles")
async def crear_perfil(body: PerfilIn):
    nuevo_id = max([p["id"] for p in PERFILES_CACHE], default=0) + 1
    doc = _perfil_doc(body)
    doc["id"] = nuevo_id
    await db.perfiles.insert_one(dict(doc))
    await reload_cache()
    return doc


@api.put("/admin/profiles/{perfil_id}")
async def editar_perfil(perfil_id: int, body: PerfilIn):
    perfil_por_id(perfil_id)
    doc = _perfil_doc(body)
    await db.perfiles.update_one({"id": perfil_id}, {"$set": doc})
    await reload_cache()
    return {**doc, "id": perfil_id}


@api.delete("/admin/profiles/{perfil_id}")
async def borrar_perfil(perfil_id: int):
    perfil_por_id(perfil_id)
    if len(PERFILES_CACHE) <= 1:
        raise HTTPException(400, "Debe existir al menos un perfil")
    await db.perfiles.delete_one({"id": perfil_id})
    for col in ("interacciones_usuario", "guardadas", "comparaciones", "postulaciones", "config_usuario"):
        await db[col].delete_many({"usuario_id": perfil_id})
    await reload_cache()
    return {"ok": True}


def _perfil_doc(body: PerfilIn) -> dict:
    d = body.model_dump()
    d.pop("modalidad_preferida", None)
    d.pop("duracion_min_max_meses", None)
    d["preferencias"] = {
        "modalidad": body.modalidad_preferida,
        "duracion_min_max_meses": body.duracion_min_max_meses,
    }
    return d


app.include_router(api)
app.include_router(test_mode.router)
test_mode.init(db, lambda: recomendador)
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def seed():
    for p in PRACTICAS:
        await db.practicas.update_one({"id": p["id"]}, {"$setOnInsert": dict(p)}, upsert=True)
    for p in PERFILES:
        await db.perfiles.update_one({"id": p["id"]}, {"$setOnInsert": dict(p)}, upsert=True)
    await db.interacciones_usuario.create_index("usuario_id")
    await reload_cache()


@app.on_event("shutdown")
async def shutdown():
    client.close()
