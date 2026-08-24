"""Backend tests for Modo Prueba / Evaluación Experimental."""
import os
import csv
import io
import json
import pytest
import requests

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', 'https://practicas-ia-predict.preview.emergentagent.com').rstrip('/')
API = f"{BASE_URL}/api"
RESEARCH_CODE = os.environ.get(
    "RESEARCH_ACCESS_CODE",
    next((l.split("=", 1)[1].strip().strip('"') for l in open("/app/backend/.env")
          if l.startswith("RESEARCH_ACCESS_CODE")), ""),
)


def _new(version=None, participant_id=None):
    body = {}
    if version:
        body["version"] = version
    if participant_id:
        body["participant_id"] = participant_id
    r = requests.post(f"{API}/test/sessions", json=body)
    assert r.status_code == 200, r.text
    return r.json()


class TestSessionCreation:
    def test_create_manual_session(self):
        st = _new(version="manual")
        s = st["sesion"]
        assert s["version"] == "manual"
        assert s["participant_id"].startswith("P")
        assert s["profile_id"] == 0
        assert s["current_task"] == 1
        assert s["status"] == "in_progress"
        assert len(st["tareas"]) == 5
        assert st["tareas"][0]["status"] == "in_progress"
        assert st["tareas"][0]["start_time"] is not None
        assert len(st["tareas_definicion"]) == 5

    def test_create_predictive_session(self):
        st = _new(version="predictive")
        assert st["sesion"]["version"] == "predictive"

    def test_custom_participant_id(self):
        st = _new(version="manual", participant_id="TEST_PX1")
        assert st["sesion"]["participant_id"] == "TEST_PX1"

    def test_get_session(self):
        st = _new(version="manual")
        r = requests.get(f"{API}/test/sessions/{st['sesion']['id']}")
        assert r.status_code == 200
        assert r.json()["sesion"]["id"] == st["sesion"]["id"]


class TestIsolation:
    def test_two_sessions_isolated(self):
        a = _new(version="manual")
        b = _new(version="manual")
        sid_a = a["sesion"]["id"]
        sid_b = b["sesion"]["id"]
        # select in A
        requests.post(f"{API}/test/sessions/{sid_a}/select", json={"practica_id": 1})
        # save in A
        requests.post(f"{API}/test/sessions/{sid_a}/saved", json={"practica_id": 2})
        # apply in A
        requests.post(f"{API}/test/sessions/{sid_a}/apply", json={"practica_id": 3})

        rb = requests.get(f"{API}/test/sessions/{sid_b}").json()
        assert rb["seleccionadas"] == []
        assert rb["guardadas"] == []
        assert rb["postulaciones"] == []

        ra = requests.get(f"{API}/test/sessions/{sid_a}").json()
        assert 1 in ra["seleccionadas"]
        assert 2 in ra["guardadas"]
        assert len(ra["postulaciones"]) == 1

    def test_does_not_affect_normal_portal(self):
        # snapshot normal
        saved_before = requests.get(f"{API}/saved/1").json()
        st = _new(version="manual")
        sid = st["sesion"]["id"]
        requests.post(f"{API}/test/sessions/{sid}/saved", json={"practica_id": 5})
        saved_after = requests.get(f"{API}/saved/1").json()
        assert len(saved_before) == len(saved_after)


class TestValidationAndAdvance:
    def test_t1_requires_3_selections(self):
        st = _new(version="manual")
        sid = st["sesion"]["id"]
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 400
        assert "0 de 3" in r.json()["detail"]

    def test_t1_fourth_selection_blocked(self):
        st = _new(version="manual")
        sid = st["sesion"]["id"]
        for pid in [1, 2, 3]:
            requests.post(f"{API}/test/sessions/{sid}/select", json={"practica_id": pid})
        r = requests.post(f"{API}/test/sessions/{sid}/select", json={"practica_id": 4})
        assert r.status_code == 400

    def test_error_attempts_increment(self):
        st = _new(version="manual")
        sid = st["sesion"]["id"]
        requests.post(f"{API}/test/sessions/{sid}/advance")
        r = requests.get(f"{API}/test/sessions/{sid}").json()
        assert r["tareas"][0]["error_attempts"] >= 1

    def test_full_flow_5_tasks(self):
        st = _new(version="manual")
        sid = st["sesion"]["id"]
        # T1
        for pid in [1, 2, 3]:
            assert requests.post(f"{API}/test/sessions/{sid}/select", json={"practica_id": pid}).status_code == 200
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 200, r.text
        assert r.json()["sesion"]["current_task"] == 2
        # T2 requires SEARCH or FILTER_APPLIED
        r_bad = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r_bad.status_code == 400
        requests.post(f"{API}/test/sessions/{sid}/events",
                      json={"event_type": "FILTER_APPLIED", "metadata": {"filter": "ciudad", "value": "Santiago de Chile"}})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 200
        assert r.json()["sesion"]["current_task"] == 3
        # T3 needs PRACTICE_VIEWED
        assert requests.post(f"{API}/test/sessions/{sid}/advance").status_code == 400
        requests.post(f"{API}/test/sessions/{sid}/events",
                      json={"event_type": "PRACTICE_VIEWED", "metadata": {"practica_id": 1}})
        assert requests.post(f"{API}/test/sessions/{sid}/advance").status_code == 200
        # T4 needs saved
        assert requests.post(f"{API}/test/sessions/{sid}/advance").status_code == 400
        requests.post(f"{API}/test/sessions/{sid}/saved", json={"practica_id": 2})
        assert requests.post(f"{API}/test/sessions/{sid}/advance").status_code == 200
        # T5 needs application
        assert requests.post(f"{API}/test/sessions/{sid}/advance").status_code == 400
        requests.post(f"{API}/test/sessions/{sid}/apply", json={"practica_id": 3})
        r = requests.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 200
        assert r.json()["sesion"]["status"] == "ready_to_finish"

        r = requests.post(f"{API}/test/sessions/{sid}/finish")
        assert r.status_code == 200
        s = r.json()["sesion"]
        assert s["status"] == "completed"
        assert s["completed"] is True
        assert isinstance(s["total_duration_seconds"], (int, float))
        # tasks have durations
        for t in r.json()["tareas"]:
            assert t["success"] is True
            assert isinstance(t["duration_seconds"], (int, float))
            assert t["start_time"] and t["end_time"]

    def test_completed_cannot_be_modified(self):
        # reuse: create + finish one session quickly
        st = _new(version="manual")
        sid = st["sesion"]["id"]
        for pid in [1, 2, 3]:
            requests.post(f"{API}/test/sessions/{sid}/select", json={"practica_id": pid})
        requests.post(f"{API}/test/sessions/{sid}/advance")
        requests.post(f"{API}/test/sessions/{sid}/events",
                      json={"event_type": "SEARCH", "metadata": {"q": "data"}})
        requests.post(f"{API}/test/sessions/{sid}/advance")
        requests.post(f"{API}/test/sessions/{sid}/events",
                      json={"event_type": "PRACTICE_VIEWED", "metadata": {"practica_id": 1}})
        requests.post(f"{API}/test/sessions/{sid}/advance")
        requests.post(f"{API}/test/sessions/{sid}/saved", json={"practica_id": 2})
        requests.post(f"{API}/test/sessions/{sid}/advance")
        requests.post(f"{API}/test/sessions/{sid}/apply", json={"practica_id": 3})
        requests.post(f"{API}/test/sessions/{sid}/advance")
        requests.post(f"{API}/test/sessions/{sid}/finish")

        # now attempts must fail with 400
        r = requests.post(f"{API}/test/sessions/{sid}/select", json={"practica_id": 5})
        assert r.status_code == 400
        r = requests.post(f"{API}/test/sessions/{sid}/saved", json={"practica_id": 5})
        assert r.status_code == 400
        r = requests.post(f"{API}/test/sessions/{sid}/apply", json={"practica_id": 5})
        assert r.status_code == 400


class TestEventsAndCounters:
    def test_event_counters(self):
        st = _new(version="predictive")
        sid = st["sesion"]["id"]
        pid = st["sesion"]["participant_id"]
        # emit clicks (t1)
        requests.post(f"{API}/test/sessions/{sid}/events",
                      json={"event_type": "CLICK", "metadata": {}})
        requests.post(f"{API}/test/sessions/{sid}/events",
                      json={"event_type": "PAGE_VIEW", "metadata": {}})
        requests.post(f"{API}/test/sessions/{sid}/events",
                      json={"event_type": "AI_EXPLANATION_VIEWED", "metadata": {}})
        requests.post(f"{API}/test/sessions/{sid}/events",
                      json={"event_type": "FILTER_APPLIED", "metadata": {"filter": "modalidad", "value": "Remoto"}})
        st = requests.get(f"{API}/test/sessions/{sid}").json()
        t1 = st["tareas"][0]
        assert t1["clicks_count"] >= 2  # CLICK + FILTER_APPLIED + AI_EXPLANATION_VIEWED
        # navigation counted for PAGE_VIEW (session started already logged one PAGE_VIEW too)
        assert t1["navigation_count"] >= 1
        assert t1["recommendation_interactions"] >= 1
        assert any("modalidad" in f for f in t1["used_filters"])


class TestPracticesEndpoint:
    def test_manual_no_explanations(self):
        st = _new(version="manual")
        sid = st["sesion"]["id"]
        r = requests.get(f"{API}/test/sessions/{sid}/practices").json()
        assert r["version"] == "manual"
        assert len(r["items"]) == 18
        assert "explicaciones" not in r["items"][0]
        # detail
        d = requests.get(f"{API}/test/sessions/{sid}/practices/1").json()
        assert "explicaciones" not in d

    def test_predictive_has_explanations(self):
        st = _new(version="predictive")
        sid = st["sesion"]["id"]
        r = requests.get(f"{API}/test/sessions/{sid}/practices").json()
        assert r["version"] == "predictive"
        assert len(r["items"]) > 0
        d = requests.get(f"{API}/test/sessions/{sid}/practices/1").json()
        assert "explicaciones" in d
        assert "senales" in d


class TestResearcherPanel:
    def test_no_code_401(self):
        r = requests.get(f"{API}/test/results")
        assert r.status_code == 401

    def test_wrong_code_401(self):
        r = requests.get(f"{API}/test/results", headers={"x-research-code": "wrong"})
        assert r.status_code == 401

    def test_valid_code_returns_data(self):
        r = requests.get(f"{API}/test/results", headers={"x-research-code": RESEARCH_CODE})
        assert r.status_code == 200
        data = r.json()
        assert "resumen" in data
        assert "comparacion" in data
        assert "participantes" in data
        assert len(data["comparacion"]) == 2
        assert data["comparacion"][0]["version"] == "manual"
        assert data["comparacion"][1]["version"] == "predictive"


class TestExports:
    def test_exports_require_code(self):
        for path in ["summary.csv", "tasks.csv", "events.csv", "results.json"]:
            r = requests.get(f"{API}/test/export/{path}")
            assert r.status_code == 401, path

    def test_summary_csv_shape(self):
        r = requests.get(f"{API}/test/export/summary.csv?code={RESEARCH_CODE}")
        assert r.status_code == 200
        rows = list(csv.reader(io.StringIO(r.text)))
        assert rows[0] == ["participant_id", "version", "T1_s", "T2_s", "T3_s", "T4_s", "T5_s", "total_s",
                           "total_activo_s", "inactividad_s", "completada"]
        assert len(rows) >= 2  # at least one participant

    def test_tasks_csv(self):
        r = requests.get(f"{API}/test/export/tasks.csv?code={RESEARCH_CODE}")
        assert r.status_code == 200
        header = r.text.split("\n")[0]
        assert "participant_id" in header
        for col in ("active_seconds", "inactive_seconds", "inactivity_pauses"):
            assert col in header, f"{col} missing in tasks.csv header"

    def test_events_csv(self):
        r = requests.get(f"{API}/test/export/events.csv?code={RESEARCH_CODE}")
        assert r.status_code == 200

    def test_results_json(self):
        r = requests.get(f"{API}/test/export/results.json?code={RESEARCH_CODE}")
        assert r.status_code == 200
        data = r.json()
        assert "sesiones" in data
        assert "eventos" in data


class TestRegression:
    def test_portal_still_works(self):
        r = requests.get(f"{API}/practices")
        assert r.status_code == 200
        assert len(r.json()) == 18
        r = requests.get(f"{API}/profiles")
        assert r.status_code == 200
        assert len(r.json()) == 3


# ---------------- Timeline + Inactividad ----------------
from datetime import datetime, timezone, timedelta
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
_MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
_DB_NAME = os.environ.get("DB_NAME", "test_database")
_mongo = MongoClient(_MONGO_URL)[_DB_NAME]


def _age_session(session_id: str, seconds_ago: int = 300):
    """Move last_activity backwards to simulate inactivity."""
    old = (datetime.now(timezone.utc) - timedelta(seconds=seconds_ago)).isoformat()
    _mongo.test_sessions.update_one({"id": session_id}, {"$set": {"last_activity": old}})


class TestTimelineAuth:
    def test_timeline_no_code_401(self):
        st = _new(version="manual")
        r = requests.get(f"{API}/test/sessions/{st['sesion']['id']}/timeline")
        assert r.status_code == 401

    def test_timeline_wrong_code_401(self):
        st = _new(version="manual")
        r = requests.get(f"{API}/test/sessions/{st['sesion']['id']}/timeline",
                        headers={"x-research-code": "nope"})
        assert r.status_code == 401

    def test_timeline_valid_code_shape(self):
        st = _new(version="manual", participant_id="TEST_TL1")
        sid = st["sesion"]["id"]
        # emit some events
        requests.post(f"{API}/test/sessions/{sid}/select", json={"practica_id": 1})
        requests.post(f"{API}/test/sessions/{sid}/events",
                      json={"event_type": "FILTER_APPLIED", "metadata": {"filter": "ciudad", "value": "Santiago"}})
        r = requests.get(f"{API}/test/sessions/{sid}/timeline",
                        headers={"x-research-code": RESEARCH_CODE})
        assert r.status_code == 200
        data = r.json()
        assert "sesion" in data and "tareas" in data and "pasos" in data
        assert "total_eventos" in data and "pausas" in data and "umbral_inactividad" in data
        assert data["umbral_inactividad"] == 120
        assert data["total_eventos"] == len(data["pasos"])
        assert data["total_eventos"] >= 3  # SESSION_STARTED + PRACTICE_SELECTED + FILTER_APPLIED
        # chronological order
        stamps = [p["timestamp"] for p in data["pasos"]]
        assert stamps == sorted(stamps)
        # step fields
        for p in data["pasos"]:
            assert "segundo_relativo" in p and "delta_segundos" in p and "es_inactividad" in p
        # first event is SESSION_STARTED
        assert data["pasos"][0]["event_type"] == "SESSION_STARTED"
        # No pausas yet
        assert data["pausas"] == []
        # tareas has 5
        assert len(data["tareas"]) == 5


class TestInactivityDetection:
    def test_heartbeat_no_pause(self):
        st = _new(version="manual")
        sid = st["sesion"]["id"]
        r = requests.post(f"{API}/test/sessions/{sid}/heartbeat")
        assert r.status_code == 200
        data = r.json()
        assert data["ok"] is True
        assert data["inactividad_detectada"] is None
        assert data["umbral_segundos"] == 120

    def test_heartbeat_detects_pause(self):
        st = _new(version="manual", participant_id="TEST_INA1")
        sid = st["sesion"]["id"]
        _age_session(sid, 300)
        r = requests.post(f"{API}/test/sessions/{sid}/heartbeat")
        assert r.status_code == 200
        data = r.json()
        gap = data["inactividad_detectada"]
        assert isinstance(gap, int) and gap >= 120
        # Session now has inactive_seconds >= gap
        s = requests.get(f"{API}/test/sessions/{sid}").json()["sesion"]
        assert s["inactive_seconds"] >= gap

    def test_pause_not_double_counted(self):
        st = _new(version="manual", participant_id="TEST_INA2")
        sid = st["sesion"]["id"]
        _age_session(sid, 300)
        r1 = requests.post(f"{API}/test/sessions/{sid}/heartbeat").json()
        first_gap = r1["inactividad_detectada"]
        assert first_gap is not None and first_gap >= 120
        # Immediate second heartbeat: last_activity was reset, so no new pause
        r2 = requests.post(f"{API}/test/sessions/{sid}/heartbeat").json()
        assert r2["inactividad_detectada"] is None
        # inactive_seconds should not have grown much (only first pause)
        s = requests.get(f"{API}/test/sessions/{sid}").json()["sesion"]
        # tolerate the small delta between heartbeats
        assert s["inactive_seconds"] <= first_gap + 5

    def test_inactivity_via_events_endpoint(self):
        st = _new(version="manual", participant_id="TEST_INA3")
        sid = st["sesion"]["id"]
        _age_session(sid, 250)
        r = requests.post(f"{API}/test/sessions/{sid}/events",
                          json={"event_type": "CLICK", "metadata": {}}).json()
        assert r["ok"] is True
        assert isinstance(r["inactividad_detectada"], int) and r["inactividad_detectada"] >= 120
        # task_results has inactivity_pauses incremented
        s = requests.get(f"{API}/test/sessions/{sid}").json()
        t1 = s["tareas"][0]
        assert t1["inactivity_pauses"] >= 1
        assert t1["inactive_seconds"] >= 120

    def test_timeline_shows_inactivity_step(self):
        st = _new(version="manual", participant_id="TEST_INA4")
        sid = st["sesion"]["id"]
        _age_session(sid, 200)
        requests.post(f"{API}/test/sessions/{sid}/heartbeat")
        tl = requests.get(f"{API}/test/sessions/{sid}/timeline",
                          headers={"x-research-code": RESEARCH_CODE}).json()
        assert len(tl["pausas"]) >= 1
        pause = tl["pausas"][0]
        assert pause["event_type"] == "INACTIVITY_DETECTED"
        assert pause["es_inactividad"] is True
        assert pause["metadata"]["seconds"] >= 120


class TestActiveSecondsAndMetrics:
    def _run_full(self, aging=False):
        st = _new(version="manual", participant_id="TEST_ACT1" if not aging else "TEST_ACT2")
        sid = st["sesion"]["id"]
        for pid in [1, 2, 3]:
            requests.post(f"{API}/test/sessions/{sid}/select", json={"practica_id": pid})
        if aging:
            _age_session(sid, 200)
        requests.post(f"{API}/test/sessions/{sid}/advance")
        requests.post(f"{API}/test/sessions/{sid}/events",
                      json={"event_type": "SEARCH", "metadata": {"q": "x"}})
        requests.post(f"{API}/test/sessions/{sid}/advance")
        requests.post(f"{API}/test/sessions/{sid}/events",
                      json={"event_type": "PRACTICE_VIEWED", "metadata": {"practica_id": 1}})
        requests.post(f"{API}/test/sessions/{sid}/advance")
        requests.post(f"{API}/test/sessions/{sid}/saved", json={"practica_id": 2})
        requests.post(f"{API}/test/sessions/{sid}/advance")
        requests.post(f"{API}/test/sessions/{sid}/apply", json={"practica_id": 3})
        requests.post(f"{API}/test/sessions/{sid}/advance")
        r = requests.post(f"{API}/test/sessions/{sid}/finish")
        assert r.status_code == 200
        return r.json()

    def test_active_seconds_never_negative(self):
        data = self._run_full(aging=True)
        s = data["sesion"]
        assert s["total_duration_seconds"] is not None
        assert s["total_active_seconds"] is not None
        assert s["total_active_seconds"] >= 0
        for t in data["tareas"]:
            assert t["duration_seconds"] is not None
            # active_seconds set on completion
            assert t.get("active_seconds") is not None
            assert t["active_seconds"] >= 0
            assert t["active_seconds"] <= t["duration_seconds"]

    def test_results_has_new_metrics(self):
        # ensure at least one completed session exists
        self._run_full(aging=False)
        r = requests.get(f"{API}/test/results", headers={"x-research-code": RESEARCH_CODE})
        assert r.status_code == 200
        data = r.json()
        assert "tiempo_activo_promedio" in data["resumen"]
        for pt in data["resumen"]["por_tarea"]:
            assert "tiempo_activo_promedio" in pt
            assert "inactividad_promedio" in pt
        for c in data["comparacion"]:
            assert "tiempo_activo_total_promedio" in c
            assert "inactividad_promedio" in c
        # participantes rows
        assert len(data["participantes"]) >= 1
        p0 = data["participantes"][0]
        for key in ("total_activo_segundos", "inactividad_segundos", "session_id"):
            assert key in p0
