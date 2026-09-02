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


def _complete_task_1(sid, uxui_ids=(19, 20, 21)):
    _emit(sid, "SEARCH", {"q": "UX"})
    for pid in uxui_ids:
        _emit(sid, "PRACTICE_VIEWED", {"practica_id": pid})
    r = requests.post(f"{API}/test/sessions/{sid}/advance")
    assert r.status_code == 200, r.text
    return r.json()


def _save_and_complete_t2(sid, saved_ids=(22, 23, 24)):
    for pid in saved_ids:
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
        # skip_after_seconds included
        assert st["skip_after_seconds"] == 60

    def test_task_texts_are_updated(self):
        st = _new(version="manual", participant_id="TEST_TXT1")
        defs = {t["clave"]: t for t in st["tareas_definicion"]}
        # T1: instrucción incluye "detalle" + "portafolio" o "transporte"
        t1i = defs["T1"]["instruccion"].lower()
        assert "detalle" in t1i and ("portafolio" in t1i or "transporte" in t1i), t1i
        # T2: "No es necesario que sean las mismas"
        t2i = defs["T2"]["instruccion"].lower()
        assert "no es necesario" in t2i and "mismas" in t2i, t2i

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


# ---------------- Task 1: UX/UI discovery ----------------
class TestTask1:
    def test_requires_search_or_filter(self):
        st = _new(version="manual", participant_id="TEST_T1A")
        sid = st["sesion"]["id"]
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        d = r.json()["detail"].lower()
        assert "buscador" in d or "filtro" in d

    def test_requires_3_uxui_practices(self):
        st = _new(version="manual", participant_id="TEST_T1B")
        sid = st["sesion"]["id"]
        _emit(sid, "SEARCH", {"q": "UX"})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        assert "0 de 3" in r.json()["detail"]

    def test_non_uxui_practices_do_not_count(self):
        st = _new(version="manual", participant_id="TEST_T1C")
        sid = st["sesion"]["id"]
        _emit(sid, "SEARCH", {"q": "algo"})
        for pid in [1, 2, 5]:
            _emit(sid, "PRACTICE_VIEWED", {"practica_id": pid})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        assert "0 de 3" in r.json()["detail"]
        s = requests.get(f"{API}/test/sessions/{sid}").json()
        assert s["encontradas"] == []

    def test_completes_with_3_uxui(self):
        st = _new(version="manual", participant_id="TEST_T1E")
        sid = st["sesion"]["id"]
        _complete_task_1(sid, (19, 20, 21))
        s = requests.get(f"{API}/test/sessions/{sid}").json()
        assert s["sesion"]["current_task"] == 2
        assert set(s["encontradas"]) == {19, 20, 21}


# ---------------- Task 2: guardar 3 UX/UI (no necesariamente las mismas) ----------------
class TestTask2Flexible:
    def test_saving_non_uxui_does_not_complete(self):
        st = _new(version="manual", participant_id="TEST_T2A")
        sid = st["sesion"]["id"]
        _complete_task_1(sid, (19, 20, 21))
        for pid in [1, 5, 27]:  # ninguna UX/UI
            requests.post(f"{API}/test/sessions/{sid}/saved", json={"practica_id": pid})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        d = r.json()["detail"]
        assert "guardar 3 prácticas relacionadas con UX/UI" in d
        assert "0 de 3" in d

    def test_can_save_different_uxui_than_t1(self):
        """Abre 19,20,21 en T1 y guarda 22,23,24 en T2 → avanza."""
        st = _new(version="manual", participant_id="TEST_T2B")
        sid = st["sesion"]["id"]
        _complete_task_1(sid, (19, 20, 21))
        _save_and_complete_t2(sid, (22, 23, 24))
        s = requests.get(f"{API}/test/sessions/{sid}").json()
        assert s["sesion"]["current_task"] == 3
        assert set(s["guardadas"]) >= {22, 23, 24}


# ---------------- Task 3: comparar guardadas ----------------
class TestTask3:
    def test_requires_3_saved_in_comparison_and_view(self):
        st = _new(version="manual", participant_id="TEST_T3A")
        sid = st["sesion"]["id"]
        _complete_task_1(sid, (19, 20, 21))
        _save_and_complete_t2(sid, (22, 23, 24))  # guardadas ≠ T1
        # sin comparación
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        assert "guardadas" in r.json()["detail"].lower()
        # comparar sólo las guardadas
        for pid in (22, 23, 24):
            requests.post(f"{API}/test/sessions/{sid}/compare", json={"practica_id": pid})
        # falta COMPARISON_VIEWED
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        _emit(sid, "COMPARISON_VIEWED", {})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 200
        assert r.json()["sesion"]["current_task"] == 4


# ---------------- Task 4: postular guardadas ----------------
class TestTask4:
    def _to_t4(self, sid):
        _complete_task_1(sid, (19, 20, 21))
        _save_and_complete_t2(sid, (22, 23, 24))
        for pid in (22, 23, 24):
            requests.post(f"{API}/test/sessions/{sid}/compare", json={"practica_id": pid})
        _emit(sid, "COMPARISON_VIEWED", {})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 200

    def test_requires_apply_to_saved(self):
        st = _new(version="manual", participant_id="TEST_T4A")
        sid = st["sesion"]["id"]
        self._to_t4(sid)
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        assert "Faltan 3" in r.json()["detail"]
        requests.post(f"{API}/test/sessions/{sid}/apply", json={"practica_id": 22})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        assert "Faltan 2" in r.json()["detail"]
        requests.post(f"{API}/test/sessions/{sid}/apply", json={"practica_id": 23})
        requests.post(f"{API}/test/sessions/{sid}/apply", json={"practica_id": 24})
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
        _complete_task_1(sid, (19, 20, 21))
        _save_and_complete_t2(sid, (22, 23, 24))
        for pid in (22, 23, 24):
            requests.post(f"{API}/test/sessions/{sid}/compare", json={"practica_id": pid})
        _emit(sid, "COMPARISON_VIEWED", {})
        assert requests.post(f"{API}/test/sessions/{sid}/advance").status_code == 200
        for pid in (22, 23, 24):
            requests.post(f"{API}/test/sessions/{sid}/apply", json={"practica_id": pid})
        assert requests.post(f"{API}/test/sessions/{sid}/advance").status_code == 200
        r = requests.post(f"{API}/test/sessions/{sid}/finish")
        assert r.status_code == 200
        assert r.json()["sesion"]["completed"] is True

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
