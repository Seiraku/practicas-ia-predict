"""Backend tests for Modo Prueba / Evaluación Experimental.

Cubre el rediseño con:
- T1 exige búsqueda + 3 detalles UX/UI (portafolio o transporte).
- T2 exige guardar 3 UX/UI (no necesariamente las mismas de T1).
- T3/T4 operan sobre las 3 UX/UI guardadas.
- Endpoint /skip disponible tras 60 s.
- Se puede saltar cualquier tarea (incluida T5) y /finish acepta saltadas.
- Métricas y exports con columnas de tareas saltadas.
"""
import os
import csv
import io
import pytest
import requests
from datetime import datetime, timezone, timedelta

from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
load_dotenv("/app/frontend/.env")

BASE_URL = (os.environ.get('REACT_APP_BACKEND_URL') or
            next((l.split("=", 1)[1].strip().strip('"') for l in open("/app/frontend/.env")
                  if l.startswith("REACT_APP_BACKEND_URL")), "")).rstrip('/')
API = f"{BASE_URL}/api"
RESEARCH_CODE = os.environ.get(
    "RESEARCH_ACCESS_CODE",
    next((l.split("=", 1)[1].strip().strip('"') for l in open("/app/backend/.env")
          if l.startswith("RESEARCH_ACCESS_CODE")), ""),
)

_MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
_DB_NAME = os.environ.get("DB_NAME", "test_database")
_mongo = MongoClient(_MONGO_URL)[_DB_NAME]

UXUI_IDS = {3, 4, 7, 11, 12, 13, 19, 20, 21, 22, 23, 24, 25, 26}


_CREATED = []


# ---------------- helpers ----------------
def _new(version=None, participant_id=None):
    body = {}
    if version:
        body["version"] = version
    if participant_id:
        body["participant_id"] = participant_id
    r = requests.post(f"{API}/test/sessions", json=body)
    assert r.status_code == 200, r.text
    data = r.json()
    _CREATED.append(data["sesion"]["id"])
    return data


def _emit(sid, event_type, metadata=None):
    return requests.post(f"{API}/test/sessions/{sid}/events",
                         json={"event_type": event_type, "metadata": metadata or {}})


def _age_session(session_id, seconds_ago=300):
    old = (datetime.now(timezone.utc) - timedelta(seconds=seconds_ago)).isoformat()
    _mongo.test_sessions.update_one({"id": session_id}, {"$set": {"last_activity": old}})


def _age_task(session_id, task_number, seconds_ago=90):
    old = (datetime.now(timezone.utc) - timedelta(seconds=seconds_ago)).isoformat()
    _mongo.task_results.update_one(
        {"session_id": session_id, "task_number": task_number},
        {"$set": {"start_time": old}},
    )


HABILIDAD = "Investigación UX"
OBJETIVO = (19, 22, 25)  # UX/UI con "proyectos para portafolio"


def _agregar_habilidad(sid, valor=HABILIDAD):
    return requests.post(f"{API}/test/sessions/{sid}/profile",
                         json={"campo": "habilidades", "valor": valor, "accion": "add"})


def _complete_task_1(sid):
    r = _agregar_habilidad(sid)
    assert r.status_code == 200, r.text
    r = requests.post(f"{API}/test/sessions/{sid}/advance")
    assert r.status_code == 200, r.text
    return r.json()


def _marcar_y_completar_t2(sid, ids=OBJETIVO):
    for pid in ids:
        requests.post(f"{API}/test/sessions/{sid}/saved", json={"practica_id": pid})
    r = requests.post(f"{API}/test/sessions/{sid}/advance")
    assert r.status_code == 200, r.text
    return r.json()


# ---------------- Session creation & CEGADO ----------------
class TestSessionCreationAndBlinding:
    def test_create_session_no_version_exposed(self):
        st = _new(version="manual", participant_id="TEST_BLIND1")
        s = st["sesion"]
        assert "version" not in s, "GET /sessions must NOT expose 'version'"
        assert s["participant_id"] == "TEST_BLIND1"
        assert s["current_task"] == 1
        assert s["status"] == "in_progress"
        assert len(st["tareas"]) == 4
        assert st["tareas"][0]["status"] == "in_progress"
        assert st["explicaciones_activas"] is False
        assert st["skip_after_seconds"] == 60
        # perfil aislado por sesión, sin la habilidad objetivo
        assert HABILIDAD not in st["perfil"]["habilidades"]

    def test_task_texts_are_updated(self):
        st = _new(version="manual", participant_id="TEST_TXT1")
        defs = {t["clave"]: t for t in st["tareas_definicion"]}
        assert "investigación ux" in defs["T1"]["instruccion"].lower()
        t2i = defs["T2"]["instruccion"].lower()
        assert "me interesa" in t2i and "portafolio" in t2i
        assert "me interesa" in defs["T3"]["instruccion"].lower()
        assert "2 de las 3" in defs["T4"]["instruccion"].lower()

    def test_predictive_flag_only(self):
        st = _new(version="predictive", participant_id="TEST_BLIND2")
        assert "version" not in st["sesion"]
        assert st["explicaciones_activas"] is True

    def test_get_session_no_version(self):
        st = _new(version="manual", participant_id="TEST_BLIND3")
        r = requests.get(f"{API}/test/sessions/{st['sesion']['id']}").json()
        assert "version" not in r["sesion"]
        assert r["skip_after_seconds"] == 60

    def test_practices_endpoint_no_version(self):
        st = _new(version="predictive", participant_id="TEST_BLIND4")
        sid = st["sesion"]["id"]
        r = requests.get(f"{API}/test/sessions/{sid}/practices").json()
        assert "version" not in r
        assert r["explicaciones_activas"] is True
        assert len(r["items"]) > 0


# ---------------- Task 1: editar el perfil ----------------
class TestTask1:
    def test_requires_target_skill(self):
        st = _new(version="manual", participant_id="TEST_T1A")
        sid = st["sesion"]["id"]
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        assert "investigación ux" in r.json()["detail"].lower()

    def test_other_skill_does_not_complete(self):
        st = _new(version="manual", participant_id="TEST_T1B")
        sid = st["sesion"]["id"]
        assert _agregar_habilidad(sid, "Motion design").status_code == 200
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400

    def test_completes_after_adding_skill(self):
        st = _new(version="manual", participant_id="TEST_T1C")
        sid = st["sesion"]["id"]
        _complete_task_1(sid)
        s = requests.get(f"{API}/test/sessions/{sid}").json()
        assert s["sesion"]["current_task"] == 2
        assert HABILIDAD in s["perfil"]["habilidades"]

    def test_profile_edits_are_logged_and_removable(self):
        st = _new(version="manual", participant_id="TEST_T1D")
        sid = st["sesion"]["id"]
        _agregar_habilidad(sid, "Design ops")
        r = requests.post(f"{API}/test/sessions/{sid}/profile",
                          json={"campo": "habilidades", "valor": "Design ops", "accion": "remove"})
        assert r.status_code == 200
        assert "Design ops" not in r.json()["perfil"]["habilidades"]
        evs = _mongo.interaction_events.count_documents(
            {"session_id": sid, "event_type": {"$in": ["PROFILE_SKILL_ADDED", "PROFILE_SKILL_REMOVED"]}})
        assert evs == 2

    def test_duplicate_skill_rejected(self):
        st = _new(version="manual", participant_id="TEST_T1E")
        sid = st["sesion"]["id"]
        _agregar_habilidad(sid)
        r = _agregar_habilidad(sid)
        assert r.status_code == 400


# ---------------- Task 2: «Me interesa» con proyectos para portafolio ----------------
class TestTask2Interest:
    def test_practices_without_portfolio_do_not_count(self):
        st = _new(version="manual", participant_id="TEST_T2A")
        sid = st["sesion"]["id"]
        _complete_task_1(sid)
        for pid in (20, 21, 23):  # UX/UI sin proyectos para portafolio
            requests.post(f"{API}/test/sessions/{sid}/saved", json={"practica_id": pid})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        d = r.json()["detail"]
        assert "portafolio" in d and "0 de 3" in d

    def test_three_portfolio_practices_complete(self):
        st = _new(version="manual", participant_id="TEST_T2B")
        sid = st["sesion"]["id"]
        _complete_task_1(sid)
        _marcar_y_completar_t2(sid)
        s = requests.get(f"{API}/test/sessions/{sid}").json()
        assert s["sesion"]["current_task"] == 3
        assert set(s["guardadas"]) >= set(OBJETIVO)

    def test_predictive_reorders_similar_practices(self):
        st = _new(version="predictive", participant_id="TEST_T2C")
        sid = st["sesion"]["id"]
        _complete_task_1(sid)
        requests.post(f"{API}/test/sessions/{sid}/saved", json={"practica_id": 19})
        items = requests.get(f"{API}/test/sessions/{sid}/practices").json()["items"]
        similares = [i["id"] for i in items if i.get("similar_a_marcadas")]
        assert similares, "el modo predictivo debe marcar prácticas parecidas"
        # las parecidas quedan al inicio del listado
        primeros = [i["id"] for i in items[:len(similares)]]
        assert set(primeros) == set(similares)

    def test_manual_keeps_catalog_order(self):
        st = _new(version="manual", participant_id="TEST_T2D")
        sid = st["sesion"]["id"]
        _complete_task_1(sid)
        requests.post(f"{API}/test/sessions/{sid}/saved", json={"practica_id": 19})
        items = requests.get(f"{API}/test/sessions/{sid}/practices").json()["items"]
        ids = [i["id"] for i in items]
        assert ids == sorted(ids)
        assert all("similar_a_marcadas" not in i for i in items)


# ---------------- Task 3: comparar las marcadas ----------------
class TestTask3:
    def test_requires_3_in_comparison_and_view(self):
        st = _new(version="manual", participant_id="TEST_T3A")
        sid = st["sesion"]["id"]
        _complete_task_1(sid)
        _marcar_y_completar_t2(sid)
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        assert "comparación" in r.json()["detail"].lower()
        for pid in OBJETIVO:
            requests.post(f"{API}/test/sessions/{sid}/compare", json={"practica_id": pid})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        _emit(sid, "COMPARISON_VIEWED", {})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 200
        assert r.json()["sesion"]["current_task"] == 4


# ---------------- Task 4: postular a 2 de 3 ----------------
class TestTask4:
    def _to_t4(self, sid):
        _complete_task_1(sid)
        _marcar_y_completar_t2(sid)
        for pid in OBJETIVO:
            requests.post(f"{API}/test/sessions/{sid}/compare", json={"practica_id": pid})
        _emit(sid, "COMPARISON_VIEWED", {})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 200, r.text

    def test_requires_two_applications(self):
        st = _new(version="manual", participant_id="TEST_T4A")
        sid = st["sesion"]["id"]
        self._to_t4(sid)
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        assert "0 de 2" in r.json()["detail"]
        requests.post(f"{API}/test/sessions/{sid}/apply", json={"practica_id": OBJETIVO[0]})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        assert "1 de 2" in r.json()["detail"]
        requests.post(f"{API}/test/sessions/{sid}/apply", json={"practica_id": OBJETIVO[1]})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 200
        assert r.json()["sesion"]["status"] == "ready_to_finish"



# ---------------- Skip endpoint ----------------
class TestSkip:
    def test_skip_too_early_returns_400(self):
        st = _new(version="manual", participant_id="TEST_SKIP1")
        sid = st["sesion"]["id"]
        r = requests.post(f"{API}/test/sessions/{sid}/skip")
        assert r.status_code == 400
        assert "60 segundos" in r.json()["detail"]

    def test_skip_after_60s_advances(self):
        st = _new(version="manual", participant_id="TEST_SKIP2")
        sid = st["sesion"]["id"]
        _age_task(sid, 1, seconds_ago=90)
        r = requests.post(f"{API}/test/sessions/{sid}/skip")
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["sesion"]["current_task"] == 2
        # tarea 1 marcada como skipped
        t1 = next(t for t in data["tareas"] if t["task_number"] == 1)
        assert t1["status"] == "skipped"
        assert t1["skipped"] is True
        assert t1["success"] is False
        assert t1["duration_seconds"] is not None
        assert t1["active_seconds"] is not None
        # evento TASK_SKIPPED registrado
        ev = _mongo.interaction_events.count_documents(
            {"session_id": sid, "event_type": "TASK_SKIPPED", "task_number": 1})
        assert ev >= 1

    def test_skip_t4_leads_to_ready_and_finish_ok(self):
        st = _new(version="manual", participant_id="TEST_SKIP5")
        sid = st["sesion"]["id"]
        # saltar todas las tareas del flujo (T1 a T4)
        for n in (1, 2, 3, 4):
            _age_task(sid, n, seconds_ago=90)
            r = requests.post(f"{API}/test/sessions/{sid}/skip")
            assert r.status_code == 200, f"skip T{n} failed: {r.text}"
        assert r.json()["sesion"]["status"] == "ready_to_finish"
        # finalizar aun con tareas saltadas
        r = requests.post(f"{API}/test/sessions/{sid}/finish")
        assert r.status_code == 200, r.text
        s = r.json()["sesion"]
        assert s["completed"] is True
        assert s["status"] == "completed"
        # todas las tareas quedaron skipped
        for t in r.json()["tareas"]:
            assert t["skipped"] is True
            assert t["status"] == "skipped"


# ---------------- Metrics with skipped ----------------
class TestResultsWithSkipped:
    def test_results_include_skipped_columns(self):
        # crear una sesión con al menos una saltada
        st = _new(version="manual", participant_id="TEST_METR1")
        sid = st["sesion"]["id"]
        _age_task(sid, 1, seconds_ago=90)
        requests.post(f"{API}/test/sessions/{sid}/skip")
        r = requests.get(f"{API}/test/results", headers={"x-research-code": RESEARCH_CODE})
        assert r.status_code == 200
        data = r.json()
        # por_tarea con "saltadas"
        for row in data["resumen"]["por_tarea"]:
            assert "saltadas" in row
        # comparación por versión con tareas_saltadas_total y saltadas_promedio
        for c in data["comparacion"]:
            assert "tareas_saltadas_total" in c
            assert "saltadas_promedio" in c
        # participantes con saltadas y T1_saltada..T5_saltada
        fila = next((p for p in data["participantes"] if p["participant_id"] == "TEST_METR1"), None)
        assert fila is not None
        assert "saltadas" in fila and fila["saltadas"] >= 1
        for k in ("T1_saltada", "T2_saltada", "T3_saltada", "T4_saltada", "T5_saltada"):
            assert k in fila
        assert fila["T1_saltada"] is True

    def test_summary_csv_has_tareas_saltadas(self):
        r = requests.get(f"{API}/test/export/summary.csv?code={RESEARCH_CODE}")
        assert r.status_code == 200
        header = next(csv.reader(io.StringIO(r.text)))
        assert "tareas_saltadas" in header

    def test_tasks_csv_has_skipped(self):
        r = requests.get(f"{API}/test/export/tasks.csv?code={RESEARCH_CODE}")
        assert r.status_code == 200
        header = next(csv.reader(io.StringIO(r.text)))
        assert "skipped" in header


# ---------------- Regression ----------------
class TestRegression:
    def test_portal_still_31_practices_3_profiles(self):
        r = requests.get(f"{API}/practices")
        assert r.status_code == 200
        assert len(r.json()) == 31, f"expected 31, got {len(r.json())}"
        r = requests.get(f"{API}/profiles")
        assert r.status_code == 200
        assert len(r.json()) == 3

    def test_full_happy_path_no_skip(self):
        st = _new(version="manual", participant_id="TEST_HAPPY")
        sid = st["sesion"]["id"]
        _complete_task_1(sid)
        _marcar_y_completar_t2(sid)
        for pid in OBJETIVO:
            requests.post(f"{API}/test/sessions/{sid}/compare", json={"practica_id": pid})
        _emit(sid, "COMPARISON_VIEWED", {})
        assert requests.post(f"{API}/test/sessions/{sid}/advance").status_code == 200
        for pid in OBJETIVO[:2]:
            requests.post(f"{API}/test/sessions/{sid}/apply", json={"practica_id": pid})
        assert requests.post(f"{API}/test/sessions/{sid}/advance").status_code == 200
        r = requests.post(f"{API}/test/sessions/{sid}/finish")
        assert r.status_code == 200
        assert r.json()["sesion"]["completed"] is True

    def test_portal_profile_attributes_editable(self):
        antes = next(p for p in requests.get(f"{API}/profiles").json() if p["id"] == 2)
        nuevas = list(antes["habilidades"]) + ["Design ops"]
        r = requests.put(f"{API}/profiles/2/attributes",
                         json={"habilidades": nuevas, "intereses": antes["intereses"]})
        assert r.status_code == 200, r.text
        assert "Design ops" in r.json()["habilidades"]
        # revertir
        requests.put(f"{API}/profiles/2/attributes",
                     json={"habilidades": antes["habilidades"], "intereses": antes["intereses"]})

    def test_t5_retirada_con_cero_segundos(self):
        st = _new(version="manual", participant_id="TEST_T5CERO")
        sid = st["sesion"]["id"]
        assert [t["task_number"] for t in st["tareas"]] == [1, 2, 3, 4]
        assert len(st["tareas_definicion"]) == 4
        r = requests.get(f"{API}/test/results", headers={"x-research-code": RESEARCH_CODE})
        fila = next(p for p in r.json()["participantes"] if p["participant_id"] == "TEST_T5CERO")
        assert fila["T5"] == 0
        assert fila["T5_saltada"] is False


# ---------------- Isolation ----------------
class TestIsolation:
    def test_two_sessions_isolated(self):
        a = _new(version="manual", participant_id="TEST_ISOA")
        b = _new(version="manual", participant_id="TEST_ISOB")
        sa, sb = a["sesion"]["id"], b["sesion"]["id"]
        _emit(sa, "SEARCH", {"q": "UX"})
        _emit(sa, "PRACTICE_VIEWED", {"practica_id": 3})
        requests.post(f"{API}/test/sessions/{sa}/saved", json={"practica_id": 3})
        rb = requests.get(f"{API}/test/sessions/{sb}").json()
        assert rb["encontradas"] == [] and rb["guardadas"] == []
        ra = requests.get(f"{API}/test/sessions/{sa}").json()
        assert 3 in ra["encontradas"] and 3 in ra["guardadas"]


# ---------------- Cleanup ----------------
@pytest.fixture(scope="session", autouse=True)
def _cleanup():
    yield
    # borrar solo las sesiones creadas por este worker
    sids = list(_CREATED)
    if sids:
        _mongo.test_sessions.delete_many({"id": {"$in": sids}})
        _mongo.task_results.delete_many({"session_id": {"$in": sids}})
        _mongo.interaction_events.delete_many({"session_id": {"$in": sids}})
        _mongo.saved_practices_session.delete_many({"session_id": {"$in": sids}})
