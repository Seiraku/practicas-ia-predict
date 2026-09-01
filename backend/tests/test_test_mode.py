"""Backend tests for Modo Prueba / Evaluación Experimental (rediseño ciego)."""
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

UXUI_IDS = {3, 4, 7, 11, 12, 13}


# ---------------- helpers ----------------
def _new(version=None, participant_id=None):
    body = {}
    if version:
        body["version"] = version
    if participant_id:
        body["participant_id"] = participant_id
    r = requests.post(f"{API}/test/sessions", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def _emit(sid, event_type, metadata=None):
    return requests.post(f"{API}/test/sessions/{sid}/events",
                         json={"event_type": event_type, "metadata": metadata or {}})


def _age_session(session_id, seconds_ago=300):
    old = (datetime.now(timezone.utc) - timedelta(seconds=seconds_ago)).isoformat()
    _mongo.test_sessions.update_one({"id": session_id}, {"$set": {"last_activity": old}})


def _complete_task_1(sid, uxui_ids=(3, 12, 13)):
    _emit(sid, "SEARCH", {"q": "UX"})
    for pid in uxui_ids:
        _emit(sid, "PRACTICE_VIEWED", {"practica_id": pid})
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
        assert s["profile_id"] == 0
        assert s["current_task"] == 1
        assert s["status"] == "in_progress"
        assert len(st["tareas"]) == 5
        assert st["tareas"][0]["status"] == "in_progress"
        assert st["explicaciones_activas"] is False  # manual

    def test_predictive_flag_only(self):
        st = _new(version="predictive", participant_id="TEST_BLIND2")
        assert "version" not in st["sesion"]
        assert st["explicaciones_activas"] is True

    def test_get_session_no_version(self):
        st = _new(version="manual", participant_id="TEST_BLIND3")
        r = requests.get(f"{API}/test/sessions/{st['sesion']['id']}").json()
        assert "version" not in r["sesion"]

    def test_practices_endpoint_no_version(self):
        st = _new(version="predictive", participant_id="TEST_BLIND4")
        sid = st["sesion"]["id"]
        r = requests.get(f"{API}/test/sessions/{sid}/practices").json()
        assert "version" not in r, "practices response must NOT contain 'version'"
        assert r["explicaciones_activas"] is True
        assert len(r["items"]) > 0

    def test_auto_balancing_when_no_version_given(self):
        # server assigns version automatically -- should not fail
        st = _new(participant_id="TEST_AUTO1")
        assert "version" not in st["sesion"]


# ---------------- Task 1: UX/UI discovery ----------------
class TestTask1:
    def test_requires_search_or_filter(self):
        st = _new(version="manual", participant_id="TEST_T1A")
        sid = st["sesion"]["id"]
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        assert "buscador" in r.json()["detail"].lower() or "filtro" in r.json()["detail"].lower()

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
        for pid in [1, 2, 5]:  # NOT in UXUI_IDS
            _emit(sid, "PRACTICE_VIEWED", {"practica_id": pid})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        assert "0 de 3" in r.json()["detail"]
        s = requests.get(f"{API}/test/sessions/{sid}").json()
        assert s["encontradas"] == []

    def test_found_practices_in_order_max_3(self):
        st = _new(version="manual", participant_id="TEST_T1D")
        sid = st["sesion"]["id"]
        _emit(sid, "FILTER_APPLIED", {"filter": "ciudad", "value": "Santiago de Chile"})
        for pid in [12, 3, 13, 11]:  # 4 UX/UI, only first 3 kept
            _emit(sid, "PRACTICE_VIEWED", {"practica_id": pid})
        s = requests.get(f"{API}/test/sessions/{sid}").json()
        assert s["encontradas"] == [12, 3, 13]

    def test_completes_with_3_uxui(self):
        st = _new(version="manual", participant_id="TEST_T1E")
        sid = st["sesion"]["id"]
        _complete_task_1(sid, (3, 12, 13))
        s = requests.get(f"{API}/test/sessions/{sid}").json()
        assert s["sesion"]["current_task"] == 2
        assert set(s["encontradas"]) == {3, 12, 13}


# ---------------- Task 2: save the found ones ----------------
class TestTask2:
    def test_saving_others_does_not_complete(self):
        st = _new(version="manual", participant_id="TEST_T2A")
        sid = st["sesion"]["id"]
        _complete_task_1(sid, (3, 12, 13))
        # save unrelated
        for pid in [1, 2, 5]:
            requests.post(f"{API}/test/sessions/{sid}/saved", json={"practica_id": pid})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        assert "guardar" in r.json()["detail"].lower()

    def test_saving_found_completes(self):
        st = _new(version="manual", participant_id="TEST_T2B")
        sid = st["sesion"]["id"]
        _complete_task_1(sid, (3, 12, 13))
        for pid in (3, 12, 13):
            requests.post(f"{API}/test/sessions/{sid}/saved", json={"practica_id": pid})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 200
        assert r.json()["sesion"]["current_task"] == 3


# ---------------- Task 3: compare ----------------
class TestTask3:
    def test_compare_endpoint_toggles_and_limits_to_3(self):
        st = _new(version="manual", participant_id="TEST_T3A")
        sid = st["sesion"]["id"]
        for pid in [3, 12, 13]:
            r = requests.post(f"{API}/test/sessions/{sid}/compare", json={"practica_id": pid})
            assert r.status_code == 200
        # 4th must fail
        r = requests.post(f"{API}/test/sessions/{sid}/compare", json={"practica_id": 4})
        assert r.status_code == 400
        # remove one -> add another OK
        r = requests.post(f"{API}/test/sessions/{sid}/compare", json={"practica_id": 3})
        assert r.status_code == 200
        s = r.json()
        assert 3 not in s["comparacion"]

    def test_requires_3_found_in_comparison_and_view(self):
        st = _new(version="manual", participant_id="TEST_T3B")
        sid = st["sesion"]["id"]
        _complete_task_1(sid, (3, 12, 13))
        for pid in (3, 12, 13):
            requests.post(f"{API}/test/sessions/{sid}/saved", json={"practica_id": pid})
        requests.post(f"{API}/test/sessions/{sid}/advance")  # -> T3
        # advance without comparison
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        assert "comparación" in r.json()["detail"].lower()
        # add 3 to comparison
        for pid in (3, 12, 13):
            requests.post(f"{API}/test/sessions/{sid}/compare", json={"practica_id": pid})
        # still needs COMPARISON_VIEWED
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        assert "abre" in r.json()["detail"].lower() or "comparación" in r.json()["detail"].lower()
        _emit(sid, "COMPARISON_VIEWED", {})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 200
        assert r.json()["sesion"]["current_task"] == 4

    def test_compare_events_count_as_clicks(self):
        st = _new(version="manual", participant_id="TEST_T3C")
        sid = st["sesion"]["id"]
        requests.post(f"{API}/test/sessions/{sid}/compare", json={"practica_id": 3})
        requests.post(f"{API}/test/sessions/{sid}/compare", json={"practica_id": 12})
        _emit(sid, "COMPARISON_VIEWED", {})
        s = requests.get(f"{API}/test/sessions/{sid}").json()
        t1 = s["tareas"][0]
        assert t1["clicks_count"] >= 3  # 2 COMPARE_ADDED + 1 COMPARISON_VIEWED
        assert t1["comparisons_opened"] >= 1


# ---------------- Task 4: apply ----------------
class TestTask4:
    def test_requires_apply_to_found(self):
        st = _new(version="manual", participant_id="TEST_T4A")
        sid = st["sesion"]["id"]
        _complete_task_1(sid, (3, 12, 13))
        for pid in (3, 12, 13):
            requests.post(f"{API}/test/sessions/{sid}/saved", json={"practica_id": pid})
        requests.post(f"{API}/test/sessions/{sid}/advance")  # T3
        for pid in (3, 12, 13):
            requests.post(f"{API}/test/sessions/{sid}/compare", json={"practica_id": pid})
        _emit(sid, "COMPARISON_VIEWED", {})
        requests.post(f"{API}/test/sessions/{sid}/advance")  # T4
        # advance without apply
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        assert "Faltan 3" in r.json()["detail"]
        # partial
        requests.post(f"{API}/test/sessions/{sid}/apply", json={"practica_id": 3})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        assert "Faltan 2" in r.json()["detail"]
        # complete
        requests.post(f"{API}/test/sessions/{sid}/apply", json={"practica_id": 12})
        requests.post(f"{API}/test/sessions/{sid}/apply", json={"practica_id": 13})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 200
        assert r.json()["sesion"]["current_task"] == 5


# ---------------- Task 5: revise ----------------
class TestTask5AndFinish:
    def _advance_to_t5(self, sid):
        _complete_task_1(sid, (3, 12, 13))
        for pid in (3, 12, 13):
            requests.post(f"{API}/test/sessions/{sid}/saved", json={"practica_id": pid})
        requests.post(f"{API}/test/sessions/{sid}/advance")  # T3
        for pid in (3, 12, 13):
            requests.post(f"{API}/test/sessions/{sid}/compare", json={"practica_id": pid})
        _emit(sid, "COMPARISON_VIEWED", {})
        requests.post(f"{API}/test/sessions/{sid}/advance")  # T4
        for pid in (3, 12, 13):
            requests.post(f"{API}/test/sessions/{sid}/apply", json={"practica_id": pid})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")  # T5
        assert r.status_code == 200

    def test_t5_requires_3_practice_views_in_task5(self):
        st = _new(version="manual", participant_id="TEST_T5A")
        sid = st["sesion"]["id"]
        self._advance_to_t5(sid)
        # advance without views
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        assert "0 de 3" in r.json()["detail"]
        # views done in T5 (any practice)
        for pid in [1, 2, 5]:
            _emit(sid, "PRACTICE_VIEWED", {"practica_id": pid})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 200
        assert r.json()["sesion"]["status"] == "ready_to_finish"

        # finish
        r = requests.post(f"{API}/test/sessions/{sid}/finish")
        assert r.status_code == 200
        s = r.json()["sesion"]
        assert s["completed"] is True
        assert s["status"] == "completed"
        assert isinstance(s["total_duration_seconds"], (int, float))


# ---------------- Counters ----------------
class TestCounters:
    def test_new_counters_increment(self):
        st = _new(version="manual", participant_id="TEST_CNT1")
        sid = st["sesion"]["id"]
        _emit(sid, "SEARCH", {"q": "x"})
        _emit(sid, "SEARCH", {"q": "y"})
        _emit(sid, "FILTER_APPLIED", {"filter": "ciudad", "value": "Santiago"})
        _emit(sid, "PRACTICE_VIEWED", {"practica_id": 3})
        _emit(sid, "PRACTICE_VIEWED", {"practica_id": 12})
        _emit(sid, "COMPARISON_VIEWED", {})
        s = requests.get(f"{API}/test/sessions/{sid}").json()
        t1 = s["tareas"][0]
        assert t1["searches_count"] >= 2
        assert t1["filters_count"] >= 1
        assert t1["viewed_count"] >= 2
        assert t1["comparisons_opened"] >= 1


# ---------------- Isolation ----------------
class TestIsolation:
    def test_two_sessions_isolated(self):
        a = _new(version="manual", participant_id="TEST_ISOA")
        b = _new(version="manual", participant_id="TEST_ISOB")
        sa, sb = a["sesion"]["id"], b["sesion"]["id"]
        # in A: search, view UX/UI, save, compare, apply
        _emit(sa, "SEARCH", {"q": "UX"})
        _emit(sa, "PRACTICE_VIEWED", {"practica_id": 3})
        requests.post(f"{API}/test/sessions/{sa}/saved", json={"practica_id": 3})
        requests.post(f"{API}/test/sessions/{sa}/compare", json={"practica_id": 3})
        requests.post(f"{API}/test/sessions/{sa}/apply", json={"practica_id": 3})
        # B should be empty
        rb = requests.get(f"{API}/test/sessions/{sb}").json()
        assert rb["encontradas"] == []
        assert rb["guardadas"] == []
        assert rb["comparacion"] == []
        assert rb["postulaciones"] == []
        ra = requests.get(f"{API}/test/sessions/{sa}").json()
        assert 3 in ra["encontradas"] and 3 in ra["guardadas"]
        assert 3 in ra["comparacion"] and len(ra["postulaciones"]) == 1


# ---------------- Researcher panel & exports ----------------
class TestResearcherPanel:
    def test_results_requires_code(self):
        r = requests.get(f"{API}/test/results")
        assert r.status_code == 401

    def test_results_shape_shows_version(self):
        r = requests.get(f"{API}/test/results", headers={"x-research-code": RESEARCH_CODE})
        assert r.status_code == 200
        data = r.json()
        assert "resumen" in data and "comparacion" in data and "participantes" in data
        # Researcher DOES see the version
        assert len(data["comparacion"]) == 2
        assert data["comparacion"][0]["version"] == "manual"
        if data["participantes"]:
            assert "version" in data["participantes"][0]


class TestExports:
    def test_exports_require_code(self):
        for p in ["summary.csv", "tasks.csv", "events.csv", "results.json"]:
            r = requests.get(f"{API}/test/export/{p}")
            assert r.status_code == 401, p

    def test_summary_csv_new_columns(self):
        r = requests.get(f"{API}/test/export/summary.csv?code={RESEARCH_CODE}")
        assert r.status_code == 200
        rows = list(csv.reader(io.StringIO(r.text)))
        header = rows[0]
        expected = ["participant_id", "rol_usm", "session_id", "version",
                    "T1_s", "T2_s", "T3_s", "T4_s", "T5_s",
                    "total_s", "total_activo_s", "inactividad_s",
                    "tareas_completadas", "errores", "clics",
                    "busquedas", "filtros", "vistas", "guardadas",
                    "comparadas", "postuladas", "completada"]
        assert header == expected, f"got {header}"

    def test_tasks_csv_new_columns(self):
        r = requests.get(f"{API}/test/export/tasks.csv?code={RESEARCH_CODE}")
        assert r.status_code == 200
        header = r.text.split("\n")[0]
        for col in ("searches", "filters_count", "practices_viewed", "comparisons_opened"):
            assert col in header, f"{col} missing in tasks.csv header: {header}"

    def test_events_csv(self):
        r = requests.get(f"{API}/test/export/events.csv?code={RESEARCH_CODE}")
        assert r.status_code == 200

    def test_results_json(self):
        r = requests.get(f"{API}/test/export/results.json?code={RESEARCH_CODE}")
        assert r.status_code == 200


# ---------------- Regression ----------------
class TestRegression:
    def test_portal_still_works(self):
        r = requests.get(f"{API}/practices")
        assert r.status_code == 200 and len(r.json()) == 18
        r = requests.get(f"{API}/profiles")
        assert r.status_code == 200 and len(r.json()) == 3


# ---------------- Inactivity (regression from iteration 4) ----------------
class TestInactivity:
    def test_heartbeat_detects_pause(self):
        st = _new(version="manual", participant_id="TEST_INA1")
        sid = st["sesion"]["id"]
        _age_session(sid, 300)
        r = requests.post(f"{API}/test/sessions/{sid}/heartbeat").json()
        assert isinstance(r["inactividad_detectada"], int) and r["inactividad_detectada"] >= 120

    def test_timeline_shape(self):
        st = _new(version="manual", participant_id="TEST_TL1")
        sid = st["sesion"]["id"]
        _emit(sid, "SEARCH", {"q": "x"})
        r = requests.get(f"{API}/test/sessions/{sid}/timeline",
                        headers={"x-research-code": RESEARCH_CODE})
        assert r.status_code == 200
        data = r.json()
        assert "sesion" in data and "tareas" in data and "pasos" in data
        assert data["umbral_inactividad"] == 120
