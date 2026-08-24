"""Backend tests for Modo Prueba / Evaluación Experimental."""
import os
import csv
import io
import json
import pytest
import requests

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', 'https://practicas-ia-predict.preview.emergentagent.com').rstrip('/')
API = f"{BASE_URL}/api"
RESEARCH_CODE = "uniprac2026"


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
        assert rows[0] == ["participant_id", "version", "T1_s", "T2_s", "T3_s", "T4_s", "T5_s", "total_s", "completada"]
        assert len(rows) >= 2  # at least one participant

    def test_tasks_csv(self):
        r = requests.get(f"{API}/test/export/tasks.csv?code={RESEARCH_CODE}")
        assert r.status_code == 200
        assert "participant_id" in r.text.split("\n")[0]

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
