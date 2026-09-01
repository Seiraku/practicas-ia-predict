"""Modo Prueba / Evaluación Experimental: sesiones aisladas, tareas obligatorias, métricas y exportación."""
import csv
import io
import os
import uuid
from datetime import datetime, timezone
from typing import Optional, List, Literal

from fastapi import APIRouter, HTTPException, Header, Response
from pydantic import BaseModel

from data_seed import PERFIL_PRUEBA
from recommender import _pasa_filtros

router = APIRouter(prefix="/api/test")

_db = None
_get_reco = None


def init(db, get_reco):
    global _db, _get_reco
    _db = db
    _get_reco = get_reco


TAREAS = [
    {"numero": 1, "clave": "T1", "nombre": "Encontrar prácticas relevantes",
     "titulo": "Tarea 1: Encontrar prácticas relevantes",
     "instruccion": "Busca 3 prácticas profesionales relacionadas con UX/UI que sean relevantes para un estudiante de Ingeniería en Informática (Santiago de Chile, Valparaíso, Viña del Mar o Rancagua). Abre el detalle de las 3 prácticas y revisa, en cada una, si el trabajo realizado puede usarse para tu propio portafolio o si cubren gastos de transporte.",
     "ayuda": "Usa el buscador o los filtros, abre el detalle de las 3 prácticas y revisa sus beneficios."},
    {"numero": 2, "clave": "T2", "nombre": "Guardar 3 prácticas UX/UI",
     "titulo": "Tarea 2: Guardar 3 prácticas UX/UI",
     "instruccion": "Guarda 3 prácticas relacionadas con UX/UI para revisarlas posteriormente. No es necesario que sean las mismas que abriste antes.",
     "ayuda": "Usa el botón «Guardar» en la tarjeta o en el detalle de cada práctica."},
    {"numero": 3, "clave": "T3", "nombre": "Revisar y comparar alternativas",
     "titulo": "Tarea 3: Revisar y comparar las alternativas",
     "instruccion": "Revisa las 3 prácticas UX/UI que guardaste y utiliza la función de comparación para evaluar sus características principales.",
     "ayuda": "Agrega las 3 prácticas guardadas a la comparación y abre la pestaña «Comparación»."},
    {"numero": 4, "clave": "T4", "nombre": "Postular a las prácticas",
     "titulo": "Tarea 4: Postular a las prácticas",
     "instruccion": "Postula a las 3 prácticas UX/UI que guardaste.",
     "ayuda": "Usa el botón «Postular» en cada práctica."},
    {"numero": 5, "clave": "T5", "nombre": "Revisar oportunidades",
     "titulo": "Tarea 5: Revisar oportunidades",
     "instruccion": "Explora nuevamente las oportunidades disponibles y revisa al menos 3 prácticas que consideres relevantes para tu perfil.",
     "ayuda": "Abre el detalle de al menos 3 prácticas durante esta tarea."},
]

# Conjunto de prácticas relacionadas con UX/UI definido por el sistema.
UXUI_IDS = {3, 4, 7, 11, 12, 13, 19, 20, 21, 22, 23, 24, 25, 26}

CLICK_EVENTS = {
    "PRACTICE_SELECTED", "PRACTICE_VIEWED", "PRACTICE_SAVED", "PRACTICE_UNSAVED",
    "APPLICATION_STARTED", "COMPARE_ADDED", "COMPARE_REMOVED", "COMPARISON_VIEWED",
    "RECOMMENDATION_CLICKED", "AI_EXPLANATION_VIEWED", "TRANSPARENCY_VIEWED",
    "SEARCH", "FILTER_APPLIED", "FILTER_REMOVED", "CLICK",
}
RECOMMENDATION_EVENTS = {"RECOMMENDATION_VIEWED", "RECOMMENDATION_CLICKED",
                         "AI_EXPLANATION_VIEWED", "TRANSPARENCY_VIEWED"}


def now() -> datetime:
    return datetime.now(timezone.utc)


def iso() -> str:
    return now().isoformat()


def _parse(ts: Optional[str]) -> Optional[datetime]:
    return datetime.fromisoformat(ts) if ts else None


def _umbral_inactividad() -> int:
    return int(os.environ.get("INACTIVITY_THRESHOLD_SECONDS", "120"))


async def _detectar_inactividad(s: dict) -> Optional[int]:
    """Si pasó más tiempo que el umbral sin actividad, lo registra y lo descuenta del tiempo útil."""
    ultima = _parse(s.get("last_activity")) or _parse(s["start_time"])
    gap = int((now() - ultima).total_seconds())
    if gap < _umbral_inactividad():
        return None
    tarea = s.get("current_task", 1)
    await _db.interaction_events.insert_one({
        "id": str(uuid.uuid4()), "session_id": s["id"], "participant_id": s["participant_id"],
        "task_number": tarea, "timestamp": iso(), "event_type": "INACTIVITY_DETECTED",
        "screen": "test_runner", "metadata": {"seconds": gap, "umbral": _umbral_inactividad()},
    })
    await _db.test_sessions.update_one({"id": s["id"]}, {"$inc": {"inactive_seconds": gap}})
    await _db.task_results.update_one({"session_id": s["id"], "task_number": tarea},
                                      {"$inc": {"inactive_seconds": gap, "inactivity_pauses": 1}})
    return gap


# ---------------- modelos ----------------
class SesionIn(BaseModel):
    participant_id: Optional[str] = None
    version: Optional[Literal["manual", "predictive"]] = None


class EventoIn(BaseModel):
    event_type: str
    screen: str = "test"
    metadata: dict = {}


class PracticaRef(BaseModel):
    practica_id: int
    origen: Optional[str] = None


# ---------------- helpers ----------------
async def _sesion(session_id: str) -> dict:
    s = await _db.test_sessions.find_one({"id": session_id}, {"_id": 0})
    if not s:
        raise HTTPException(404, "Sesión de prueba no encontrada")
    return s


async def _sesion_activa(session_id: str) -> dict:
    s = await _sesion(session_id)
    if s["status"] in ("completed", "abandoned"):
        raise HTTPException(400, "La sesión ya fue cerrada y no puede modificarse")
    return s


async def _tareas(session_id: str) -> List[dict]:
    return await _db.task_results.find({"session_id": session_id}, {"_id": 0}).sort("task_number", 1).to_list(20)


async def _log(session_id: str, participant_id: str, task_number: int, event_type: str,
               screen: str, metadata: dict):
    await _db.interaction_events.insert_one({
        "id": str(uuid.uuid4()), "session_id": session_id, "participant_id": participant_id,
        "task_number": task_number, "timestamp": iso(), "event_type": event_type,
        "screen": screen, "metadata": metadata or {},
    })
    inc = {}
    if event_type in CLICK_EVENTS:
        inc["clicks_count"] = 1
    if event_type in ("PAGE_VIEW", "NAVIGATION_BACK"):
        inc["navigation_count"] = 1
    if event_type in RECOMMENDATION_EVENTS:
        inc["recommendation_interactions"] = 1
    if event_type == "SEARCH":
        inc["searches_count"] = 1
    if event_type in ("FILTER_APPLIED", "FILTER_REMOVED"):
        inc["filters_count"] = 1
    if event_type == "PRACTICE_VIEWED":
        inc["viewed_count"] = 1
    if event_type == "COMPARISON_VIEWED":
        inc["comparisons_opened"] = 1
    update = {}
    if inc:
        update["$inc"] = inc
    if event_type == "FILTER_APPLIED" and metadata.get("filter"):
        update["$addToSet"] = {"used_filters": f"{metadata['filter']}={metadata.get('value', '')}"}
    if update:
        await _db.task_results.update_one({"session_id": session_id, "task_number": task_number}, update)


async def _interacciones_sesion(session_id: str) -> List[dict]:
    mapa = {
        "PRACTICE_SAVED": "save", "PRACTICE_SELECTED": "compare",
        "APPLICATION_STARTED": "apply", "PRACTICE_VIEWED": "view_detail",
        "RECOMMENDATION_CLICKED": "click",
    }
    evs = await _db.interaction_events.find(
        {"session_id": session_id, "event_type": {"$in": list(mapa)}}, {"_id": 0}
    ).sort("timestamp", 1).to_list(2000)
    return [
        {"practica_id": e["metadata"].get("practica_id"), "tipo_interaccion": mapa[e["event_type"]],
         "timestamp": e["timestamp"]}
        for e in evs if e["metadata"].get("practica_id")
    ]


async def _estado(s: dict) -> dict:
    tareas = await _tareas(s["id"])
    publica = {k: v for k, v in s.items() if k != "version"}
    return {
        "sesion": publica,
        "tareas_definicion": TAREAS,
        "tareas": tareas,
        "encontradas": s.get("found_practices", []),
        "vistas": s.get("viewed_practices", []),
        "guardadas": s.get("saved_practices", []),
        "comparacion": s.get("compared_practices", []),
        "postulaciones": s.get("applications", []),
        "explicaciones_activas": s["version"] == "predictive",
        "skip_after_seconds": SKIP_AFTER_SECONDS,
    }


# ---------------- sesiones ----------------
@router.post("/sessions")
async def crear_sesion(body: SesionIn):
    total = await _db.test_sessions.count_documents({})
    participant = body.participant_id or f"P{total + 1:03d}"
    if body.version:
        version = body.version
    else:
        manual = await _db.test_sessions.count_documents({"version": "manual"})
        pred = await _db.test_sessions.count_documents({"version": "predictive"})
        version = "manual" if manual <= pred else "predictive"

    session_id = str(uuid.uuid4())
    doc = {
        "id": session_id, "participant_id": participant, "version": version,
        "profile_id": PERFIL_PRUEBA["id"], "start_time": iso(), "end_time": None,
        "total_duration_seconds": None, "current_task": 1, "status": "in_progress",
        "completed": False, "selected_practices": [], "saved_practices": [], "applications": [],
        "found_practices": [], "viewed_practices": [], "compared_practices": [],
        "last_activity": iso(), "inactive_seconds": 0,
    }
    await _db.test_sessions.insert_one(dict(doc))
    tareas = []
    for t in TAREAS:
        tareas.append({
            "id": str(uuid.uuid4()), "session_id": session_id, "participant_id": participant,
            "task_number": t["numero"], "task_name": t["nombre"],
            "status": "in_progress" if t["numero"] == 1 else "pending",
            "start_time": iso() if t["numero"] == 1 else None, "end_time": None,
            "duration_seconds": None, "clicks_count": 0, "navigation_count": 0,
            "success": False, "error_attempts": 0, "selected_practices": [], "skipped": False,
            "used_filters": [], "recommendation_interactions": 0,
            "searches_count": 0, "filters_count": 0, "viewed_count": 0, "comparisons_opened": 0,
            "inactive_seconds": 0, "inactivity_pauses": 0, "active_seconds": None,
        })
    await _db.task_results.insert_many([dict(t) for t in tareas])
    await _log(session_id, participant, 1, "SESSION_STARTED", "test_intro", {"version": version})
    return await _estado(await _sesion(session_id))


@router.get("/sessions/{session_id}")
async def obtener_sesion(session_id: str):
    return await _estado(await _sesion(session_id))


@router.get("/profile")
async def perfil_prueba():
    return PERFIL_PRUEBA


@router.post("/sessions/{session_id}/events")
async def registrar_evento(session_id: str, body: EventoIn):
    s = await _sesion_activa(session_id)
    pausa = await _detectar_inactividad(s)
    await _log(session_id, s["participant_id"], s["current_task"], body.event_type, body.screen, body.metadata)
    cambios = {"$set": {"last_activity": iso()}}
    pid = body.metadata.get("practica_id")
    if body.event_type == "PRACTICE_VIEWED" and pid:
        cambios["$addToSet"] = {"viewed_practices": pid}
        encontradas = s.get("found_practices", [])
        if s["current_task"] == 1 and pid in UXUI_IDS and pid not in encontradas and len(encontradas) < 3:
            cambios["$push"] = {"found_practices": pid}
    await _db.test_sessions.update_one({"id": session_id}, cambios)
    return {"ok": True, "inactividad_detectada": pausa}


@router.post("/sessions/{session_id}/compare")
async def comparar(session_id: str, body: PracticaRef):
    s = await _sesion_activa(session_id)
    await _detectar_inactividad(s)
    actuales = list(s.get("compared_practices", []))
    if body.practica_id in actuales:
        actuales.remove(body.practica_id)
        evento = "COMPARE_REMOVED"
    else:
        if len(actuales) >= 3:
            raise HTTPException(400, "Puedes comparar hasta 3 prácticas a la vez")
        actuales.append(body.practica_id)
        evento = "COMPARE_ADDED"
    await _db.test_sessions.update_one({"id": session_id},
                                      {"$set": {"compared_practices": actuales, "last_activity": iso()}})
    await _log(session_id, s["participant_id"], s["current_task"], evento, "test_explorer",
               {"practica_id": body.practica_id})
    return await _estado(await _sesion(session_id))


@router.post("/sessions/{session_id}/heartbeat")
async def heartbeat(session_id: str):
    s = await _sesion_activa(session_id)
    pausa = await _detectar_inactividad(s)
    await _db.test_sessions.update_one({"id": session_id}, {"$set": {"last_activity": iso()}})
    return {"ok": True, "inactividad_detectada": pausa, "umbral_segundos": _umbral_inactividad()}


@router.get("/sessions/{session_id}/practices")
async def practicas_sesion(session_id: str, q: Optional[str] = None, ciudad: Optional[str] = None,
                           modalidad: Optional[str] = None, duracion: Optional[str] = None,
                           tipo_practica: Optional[str] = None):
    s = await _sesion(session_id)
    reco = _get_reco()
    filtros = {"q": q, "ciudad": ciudad, "modalidad": modalidad, "duracion": duracion,
               "tipo_practica": tipo_practica}
    if s["version"] == "predictive":
        interacciones = await _interacciones_sesion(session_id)
        items = reco.recomendar(PERFIL_PRUEBA, interacciones, "equilibrado", True, filtros=filtros)
    else:
        items = sorted([p for p in reco.practicas if _pasa_filtros(p, filtros)], key=lambda p: p["id"])
    return {"items": items, "explicaciones_activas": s["version"] == "predictive"}


@router.get("/sessions/{session_id}/practices/{practica_id}")
async def detalle_sesion(session_id: str, practica_id: int):
    s = await _sesion(session_id)
    reco = _get_reco()
    p = next((x for x in reco.practicas if x["id"] == practica_id), None)
    if not p:
        raise HTTPException(404, "Práctica no encontrada")
    out = dict(p)
    if s["version"] == "predictive":
        interacciones = await _interacciones_sesion(session_id)
        centroide = reco.behavior(interacciones)[0]
        f = reco.features(PERFIL_PRUEBA, p, centroide)
        out["explicaciones"] = reco.explicar(PERFIL_PRUEBA, f, p, interacciones)
        out["senales"] = reco.senales(f, interacciones)
    return out


# ---------------- acciones de la prueba ----------------
@router.post("/sessions/{session_id}/select")
async def seleccionar(session_id: str, body: PracticaRef):
    s = await _sesion_activa(session_id)
    await _detectar_inactividad(s)
    sel = list(s.get("selected_practices", []))
    if body.practica_id in sel:
        sel.remove(body.practica_id)
        evento = "PRACTICE_UNSELECTED"
    else:
        if len(sel) >= 3:
            raise HTTPException(400, "Solo puedes seleccionar tres prácticas en esta tarea")
        sel.append(body.practica_id)
        evento = "PRACTICE_SELECTED"
    await _db.test_sessions.update_one({"id": session_id}, {"$set": {"selected_practices": sel, "last_activity": iso()}})
    await _db.task_results.update_one({"session_id": session_id, "task_number": s["current_task"]},
                                      {"$set": {"selected_practices": sel}})
    await _log(session_id, s["participant_id"], s["current_task"], evento, "test_explorer",
               {"practica_id": body.practica_id, "origen": body.origen})
    return {"seleccionadas": sel}


@router.post("/sessions/{session_id}/saved")
async def guardar(session_id: str, body: PracticaRef):
    s = await _sesion_activa(session_id)
    await _detectar_inactividad(s)
    await _db.test_sessions.update_one({"id": session_id}, {"$set": {"last_activity": iso()}})
    ya = await _db.saved_practices_session.find_one({"session_id": session_id, "practice_id": body.practica_id})
    if not ya:
        await _db.saved_practices_session.insert_one({
            "id": str(uuid.uuid4()), "session_id": session_id, "practice_id": body.practica_id,
            "timestamp": iso(), "origen": body.origen,
        })
        await _db.test_sessions.update_one({"id": session_id}, {"$addToSet": {"saved_practices": body.practica_id}})
    await _log(session_id, s["participant_id"], s["current_task"], "PRACTICE_SAVED", "test_explorer",
               {"practica_id": body.practica_id, "origen": body.origen})
    return await _estado(await _sesion(session_id))


@router.delete("/sessions/{session_id}/saved/{practica_id}")
async def quitar_guardada(session_id: str, practica_id: int):
    s = await _sesion_activa(session_id)
    await _db.saved_practices_session.delete_many({"session_id": session_id, "practice_id": practica_id})
    await _db.test_sessions.update_one({"id": session_id}, {"$pull": {"saved_practices": practica_id}})
    await _log(session_id, s["participant_id"], s["current_task"], "PRACTICE_UNSAVED", "test_explorer",
               {"practica_id": practica_id})
    return await _estado(await _sesion(session_id))


@router.post("/sessions/{session_id}/apply")
async def postular(session_id: str, body: PracticaRef):
    s = await _sesion_activa(session_id)
    await _detectar_inactividad(s)
    await _db.test_sessions.update_one({"id": session_id}, {"$set": {"last_activity": iso()}})
    s = await _sesion(session_id)
    apps = list(s.get("applications", []))
    if not any(a["practica_id"] == body.practica_id for a in apps):
        apps.append({"practica_id": body.practica_id, "origen": body.origen or "manual", "timestamp": iso()})
        await _db.test_sessions.update_one({"id": session_id}, {"$set": {"applications": apps}})
    await _log(session_id, s["participant_id"], s["current_task"], "APPLICATION_STARTED", "test_explorer",
               {"practica_id": body.practica_id, "origen": body.origen})
    return {"postulaciones": apps}


# ---------------- validación y avance ----------------
def _uxui_guardadas(s: dict) -> list:
    """Prácticas UX/UI guardadas en la sesión (hasta 3, en orden de guardado)."""
    return [p for p in s.get("saved_practices", []) if p in UXUI_IDS][:3]


async def _validar(s: dict) -> Optional[str]:
    n = s["current_task"]
    session_id = s["id"]
    encontradas = s.get("found_practices", [])
    objetivo = _uxui_guardadas(s)
    if n == 1:
        busquedas = await _db.interaction_events.count_documents(
            {"session_id": session_id, "task_number": 1, "event_type": {"$in": ["SEARCH", "FILTER_APPLIED"]}})
        if busquedas == 0:
            return "Utiliza el buscador o los filtros para encontrar las prácticas antes de continuar."
        if len(encontradas) < 3:
            return (f"Debes abrir el detalle de 3 prácticas relacionadas con UX/UI y revisar sus beneficios "
                    f"(portafolio o gastos de transporte). Actualmente has revisado {len(encontradas)} de 3.")
    if n == 2:
        if len(objetivo) < 3:
            return (f"Para continuar debes guardar 3 prácticas relacionadas con UX/UI. "
                    f"Actualmente has guardado {len(objetivo)} de 3.")
    if n == 3:
        if len(objetivo) < 3:
            return "Primero guarda 3 prácticas relacionadas con UX/UI."
        comparadas = set(s.get("compared_practices", []))
        if not set(objetivo).issubset(comparadas):
            return "Agrega las 3 prácticas guardadas a la comparación para continuar."
        abiertas = await _db.interaction_events.count_documents(
            {"session_id": session_id, "task_number": 3, "event_type": "COMPARISON_VIEWED"})
        if abiertas == 0:
            return "Abre la comparación para revisar las características de las 3 prácticas."
    if n == 4:
        postuladas = {a["practica_id"] for a in s.get("applications", [])}
        if not objetivo or not set(objetivo).issubset(postuladas):
            faltan = len([p for p in objetivo if p not in postuladas]) or 3
            return (f"Para continuar debes completar la postulación a las 3 prácticas guardadas. "
                    f"Faltan {faltan}.")
    if n == 5:
        evs = await _db.interaction_events.find(
            {"session_id": session_id, "task_number": 5, "event_type": "PRACTICE_VIEWED"}, {"_id": 0}
        ).to_list(500)
        revisadas = {e["metadata"].get("practica_id") for e in evs if e["metadata"].get("practica_id")}
        if len(revisadas) < 3:
            return (f"Revisa al menos 3 prácticas para finalizar. "
                    f"Actualmente has revisado {len(revisadas)} de 3.")
    return None


@router.get("/sessions/{session_id}/validate")
async def validar_tarea(session_id: str):
    s = await _sesion(session_id)
    error = await _validar(s)
    return {"puede_avanzar": error is None, "mensaje": error}


async def _cerrar_tarea(session_id: str, n: int, saltada: bool):
    tarea = await _db.task_results.find_one({"session_id": session_id, "task_number": n}, {"_id": 0})
    inicio = _parse(tarea.get("start_time")) or now()
    fin = now()
    duracion = round((fin - inicio).total_seconds())
    inactivo = tarea.get("inactive_seconds", 0) or 0
    await _db.task_results.update_one({"session_id": session_id, "task_number": n}, {"$set": {
        "status": "skipped" if saltada else "completed", "success": not saltada, "skipped": saltada,
        "end_time": fin.isoformat(), "duration_seconds": duracion,
        "active_seconds": max(0, duracion - inactivo),
    }})
    return duracion


async def _abrir_siguiente(session_id: str, n: int):
    if n >= len(TAREAS):
        await _db.test_sessions.update_one({"id": session_id},
                                          {"$set": {"status": "ready_to_finish", "last_activity": iso()}})
    else:
        await _db.test_sessions.update_one({"id": session_id},
                                          {"$set": {"current_task": n + 1, "last_activity": iso()}})
        await _db.task_results.update_one({"session_id": session_id, "task_number": n + 1},
                                          {"$set": {"status": "in_progress", "start_time": iso()}})


SKIP_AFTER_SECONDS = 60


@router.post("/sessions/{session_id}/skip")
async def saltar_tarea(session_id: str):
    s = await _sesion_activa(session_id)
    await _detectar_inactividad(s)
    s = await _sesion(session_id)
    n = s["current_task"]
    tarea = await _db.task_results.find_one({"session_id": session_id, "task_number": n}, {"_id": 0})
    inicio = _parse(tarea.get("start_time")) or now()
    transcurrido = (now() - inicio).total_seconds()
    if transcurrido < SKIP_AFTER_SECONDS:
        raise HTTPException(400, f"Podrás saltar esta tarea después de {SKIP_AFTER_SECONDS} segundos.")
    await _cerrar_tarea(session_id, n, saltada=True)
    await _log(session_id, s["participant_id"], n, "TASK_SKIPPED", "test_runner",
               {"task": f"T{n}", "segundos_transcurridos": round(transcurrido)})
    await _abrir_siguiente(session_id, n)
    return await _estado(await _sesion(session_id))


@router.post("/sessions/{session_id}/advance")
async def avanzar(session_id: str):
    s = await _sesion_activa(session_id)
    await _detectar_inactividad(s)
    s = await _sesion(session_id)
    n = s["current_task"]
    error = await _validar(s)
    if error:
        await _db.task_results.update_one({"session_id": session_id, "task_number": n}, {"$inc": {"error_attempts": 1}})
        await _log(session_id, s["participant_id"], n, "TASK_FAILED_ATTEMPT", "test_runner", {"mensaje": error})
        raise HTTPException(400, error)

    await _cerrar_tarea(session_id, n, saltada=False)
    await _log(session_id, s["participant_id"], n, "TASK_COMPLETED", "test_runner", {"task": f"T{n}"})
    await _abrir_siguiente(session_id, n)
    return await _estado(await _sesion(session_id))


@router.post("/sessions/{session_id}/finish")
async def finalizar(session_id: str):
    s = await _sesion(session_id)
    if s["completed"]:
        return await _estado(s)
    await _detectar_inactividad(s)
    s = await _sesion(session_id)
    pendientes = await _db.task_results.count_documents(
        {"session_id": session_id, "status": {"$nin": ["completed", "skipped"]}})
    if pendientes:
        raise HTTPException(400, "Debes completar correctamente la tarea actual antes de continuar.")
    inicio = _parse(s["start_time"])
    fin = now()
    duracion = round((fin - inicio).total_seconds())
    inactivo = s.get("inactive_seconds", 0) or 0
    await _db.test_sessions.update_one({"id": session_id}, {"$set": {
        "status": "completed", "completed": True, "end_time": fin.isoformat(),
        "total_duration_seconds": duracion, "total_active_seconds": max(0, duracion - inactivo),
    }})
    await _log(session_id, s["participant_id"], len(TAREAS), "TEST_COMPLETED", "test_finish", {})
    return await _estado(await _sesion(session_id))


@router.post("/sessions/{session_id}/abandon")
async def abandonar(session_id: str):
    s = await _sesion_activa(session_id)
    await _db.test_sessions.update_one({"id": session_id}, {"$set": {"status": "abandoned", "end_time": iso()}})
    await _log(session_id, s["participant_id"], s["current_task"], "TEST_ABANDONED", "test_runner", {})
    return {"ok": True}


# ---------------- panel de investigador ----------------
def _check_code(code: Optional[str]):
    esperado = os.environ.get("RESEARCH_ACCESS_CODE")
    if not code or code != esperado:
        raise HTTPException(401, "Código de investigador inválido")


def _prom(valores):
    vals = [v for v in valores if v is not None]
    return round(sum(vals) / len(vals), 1) if vals else 0


async def _dataset():
    sesiones = await _db.test_sessions.find({}, {"_id": 0}).sort("start_time", 1).to_list(2000)
    tareas = await _db.task_results.find({}, {"_id": 0}).to_list(20000)
    por_sesion = {}
    for t in tareas:
        por_sesion.setdefault(t["session_id"], []).append(t)
    for v in por_sesion.values():
        v.sort(key=lambda x: x["task_number"])
    return sesiones, por_sesion


def _resumen(sesiones, por_sesion):
    completas = [s for s in sesiones if s["completed"]]
    tareas_todas = [t for s in sesiones for t in por_sesion.get(s["id"], [])]
    por_tarea = []
    for t in TAREAS:
        subset = [x for x in tareas_todas if x["task_number"] == t["numero"]]
        exitos = [x for x in subset if x["success"]]
        por_tarea.append({
            "tarea": t["clave"], "nombre": t["nombre"],
            "intentos": len(subset),
            "saltadas": len([x for x in subset if x.get("skipped")]),
            "tiempo_promedio": _prom([x["duration_seconds"] for x in exitos]),
            "tiempo_activo_promedio": _prom([x.get("active_seconds") for x in exitos]),
            "inactividad_promedio": _prom([x.get("inactive_seconds", 0) for x in subset]),
            "tasa_exito": round(len(exitos) / len(subset) * 100, 1) if subset else 0,
            "errores_promedio": _prom([x["error_attempts"] for x in subset]),
            "clics_promedio": _prom([x["clicks_count"] for x in subset]),
        })
    return {
        "participantes": len(sesiones),
        "completadas": len(completas),
        "incompletas": len(sesiones) - len(completas),
        "tiempo_total_promedio": _prom([s["total_duration_seconds"] for s in completas]),
        "tiempo_activo_promedio": _prom([s.get("total_active_seconds") for s in completas]),
        "por_tarea": por_tarea,
    }


def _por_version(sesiones, por_sesion, version):
    subset = [s for s in sesiones if s["version"] == version]
    tareas = [t for s in subset for t in por_sesion.get(s["id"], [])]
    completas = [s for s in subset if s["completed"]]
    tiempos = {}
    for t in TAREAS:
        st = [x for x in tareas if x["task_number"] == t["numero"] and x["success"]]
        tiempos[t["clave"]] = _prom([x["duration_seconds"] for x in st])
    return {
        "version": version,
        "participantes": len(subset),
        "completadas": len(completas),
        "tiempo_total_promedio": _prom([s["total_duration_seconds"] for s in completas]),
        "tiempo_activo_total_promedio": _prom([s.get("total_active_seconds") for s in completas]),
        "inactividad_promedio": _prom([s.get("inactive_seconds", 0) for s in subset]),
        "tiempo_por_tarea": tiempos,
        "tasa_exito": round(len([t for t in tareas if t["success"]]) / len(tareas) * 100, 1) if tareas else 0,
        "clics_promedio": _prom([t["clicks_count"] for t in tareas]),
        "navegaciones_promedio": _prom([t["navigation_count"] for t in tareas]),
        "errores_promedio": _prom([t["error_attempts"] for t in tareas]),
        "tareas_saltadas_total": len([t for t in tareas if t.get("skipped")]),
        "saltadas_promedio": _prom([len([t for t in por_sesion.get(s["id"], []) if t.get("skipped")]) for s in subset]),
        "filtros_promedio": _prom([len(t.get("used_filters", [])) for t in tareas]),
        "busquedas_promedio": _prom([t.get("searches_count", 0) for t in tareas]),
        "practicas_vistas_promedio": _prom([len(s.get("viewed_practices", [])) for s in subset]),
        "comparadas_promedio": _prom([len(s.get("compared_practices", [])) for s in subset]),
        "interacciones_recomendacion_promedio": _prom([t.get("recommendation_interactions", 0) for t in tareas]),
        "guardadas_promedio": _prom([len(s.get("saved_practices", [])) for s in subset]),
        "postulaciones_promedio": _prom([len(s.get("applications", [])) for s in subset]),
    }


def _tabla(sesiones, por_sesion):
    filas = []
    for s in sesiones:
        tareas = por_sesion.get(s["id"], [])
        fila = {
            "participant_id": s["participant_id"], "session_id": s["id"], "version": s["version"],
            "completada": s["completed"], "estado": s["status"],
            "inicio": s["start_time"], "fin": s.get("end_time"),
            "total_segundos": s.get("total_duration_seconds"),
            "total_activo_segundos": s.get("total_active_seconds"),
            "inactividad_segundos": s.get("inactive_seconds", 0),
            "session_id_corto": s["id"][:8],
            "vistas": len(s.get("viewed_practices", [])),
            "guardadas": len(s.get("saved_practices", [])),
            "comparadas": len(s.get("compared_practices", [])),
            "postuladas": len(s.get("applications", [])),
            "busquedas": sum(t.get("searches_count", 0) for t in tareas),
            "filtros": sum(t.get("filters_count", 0) for t in tareas),
            "errores": sum(t.get("error_attempts", 0) for t in tareas),
            "clics": sum(t.get("clicks_count", 0) for t in tareas),
            "tareas_completadas": len([t for t in tareas if t.get("success")]),
        }
        for t in TAREAS:
            tr = next((x for x in tareas if x["task_number"] == t["numero"]), None)
            fila[t["clave"]] = tr["duration_seconds"] if tr else None
            fila[f"{t['clave']}_saltada"] = bool(tr and tr.get("skipped"))
        fila["saltadas"] = len([t for t in tareas if t.get("skipped")])
        filas.append(fila)
    return filas


@router.get("/sessions/{session_id}/timeline")
async def recorrido(session_id: str, x_research_code: Optional[str] = Header(None)):
    _check_code(x_research_code)
    s = await _sesion(session_id)
    tareas = await _tareas(session_id)
    evs = await _db.interaction_events.find({"session_id": session_id}, {"_id": 0}).sort("timestamp", 1).to_list(20000)
    inicio = _parse(s["start_time"])
    pasos = []
    anterior = inicio
    for e in evs:
        ts = _parse(e["timestamp"])
        pasos.append({
            **e,
            "segundo_relativo": int((ts - inicio).total_seconds()),
            "delta_segundos": int((ts - anterior).total_seconds()),
            "es_inactividad": e["event_type"] == "INACTIVITY_DETECTED",
        })
        anterior = ts
    return {
        "sesion": s,
        "tareas": tareas,
        "pasos": pasos,
        "total_eventos": len(pasos),
        "pausas": [p for p in pasos if p["es_inactividad"]],
        "umbral_inactividad": _umbral_inactividad(),
    }


@router.get("/results")
async def resultados(x_research_code: Optional[str] = Header(None)):
    _check_code(x_research_code)
    sesiones, por_sesion = await _dataset()
    return {
        "resumen": _resumen(sesiones, por_sesion),
        "comparacion": [_por_version(sesiones, por_sesion, "manual"),
                        _por_version(sesiones, por_sesion, "predictive")],
        "participantes": _tabla(sesiones, por_sesion),
        "tareas": TAREAS,
    }


@router.get("/export/tasks.csv")
async def export_tasks(code: Optional[str] = None):
    _check_code(code)
    sesiones, por_sesion = await _dataset()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["participant_id", "session_id", "version", "task", "success", "skipped", "duration_seconds",
                "active_seconds", "inactive_seconds", "inactivity_pauses",
                "clicks", "navigation_count", "searches", "filters_count", "practices_viewed",
                "comparisons_opened", "error_attempts", "filters_used", "recommendations_clicked"])
    for s in sesiones:
        for t in por_sesion.get(s["id"], []):
            w.writerow([s["participant_id"], s["id"], s["version"], f"T{t['task_number']}",
                        int(bool(t["success"])), int(bool(t.get("skipped"))),
                        "" if t.get("duration_seconds") is None else t["duration_seconds"],
                        "" if t.get("active_seconds") is None else t["active_seconds"],
                        t.get("inactive_seconds", 0), t.get("inactivity_pauses", 0),
                        t.get("clicks_count", 0), t.get("navigation_count", 0),
                        t.get("searches_count", 0), t.get("filters_count", 0),
                        t.get("viewed_count", 0), t.get("comparisons_opened", 0),
                        t.get("error_attempts", 0), "|".join(t.get("used_filters", [])),
                        t.get("recommendation_interactions", 0)])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=task_results.csv"})


@router.get("/export/summary.csv")
async def export_summary(code: Optional[str] = None):
    _check_code(code)
    sesiones, por_sesion = await _dataset()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["participant_id", "rol_usm", "session_id", "version", "T1_s", "T2_s", "T3_s", "T4_s", "T5_s",
                "total_s", "total_activo_s", "inactividad_s", "tareas_completadas", "tareas_saltadas",
                "errores", "clics", "busquedas", "filtros", "vistas", "guardadas", "comparadas",
                "postuladas", "completada"])
    for f in _tabla(sesiones, por_sesion):
        vals = ["" if f[k] is None else f[k] for k in ("T1", "T2", "T3", "T4", "T5")]
        w.writerow([f["participant_id"], f["participant_id"], f["session_id"],
                    "Manual" if f["version"] == "manual" else "Predictiva",
                    *vals,
                    "" if f["total_segundos"] is None else f["total_segundos"],
                    "" if f["total_activo_segundos"] is None else f["total_activo_segundos"],
                    f["inactividad_segundos"], f["tareas_completadas"], f["saltadas"],
                    f["errores"], f["clics"],
                    f["busquedas"], f["filtros"], f["vistas"], f["guardadas"], f["comparadas"],
                    f["postuladas"], int(bool(f["completada"]))])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=resumen_participantes.csv"})


@router.get("/export/events.csv")
async def export_events(code: Optional[str] = None):
    _check_code(code)
    evs = await _db.interaction_events.find({}, {"_id": 0}).sort("timestamp", 1).to_list(50000)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["session_id", "participant_id", "task_number", "timestamp", "event_type", "screen", "metadata"])
    for e in evs:
        w.writerow([e["session_id"], e.get("participant_id", ""), e.get("task_number"), e["timestamp"],
                    e["event_type"], e.get("screen", ""), str(e.get("metadata", {}))])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=interaction_events.csv"})


@router.get("/export/results.json")
async def export_json(code: Optional[str] = None):
    _check_code(code)
    sesiones, por_sesion = await _dataset()
    evs = await _db.interaction_events.find({}, {"_id": 0}).sort("timestamp", 1).to_list(50000)
    return {
        "resumen": _resumen(sesiones, por_sesion),
        "comparacion": [_por_version(sesiones, por_sesion, "manual"),
                        _por_version(sesiones, por_sesion, "predictive")],
        "sesiones": sesiones,
        "tareas": [t for v in por_sesion.values() for t in v],
        "eventos": evs,
    }
