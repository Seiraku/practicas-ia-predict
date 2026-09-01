"""Tests for expanded catalog (31 practices, new UX/UI type + others).
Covers iteration_7 requirements: catalog integrity, facets, filter tipo UX/UI,
detail for new practices, deterministic and coherent recommendations by profile,
Modo Prueba UXUI_IDS recognition and full T1->T5 with new UX/UI ids (19,20,21),
admin listing/creation gives id 32.
"""
import os
import uuid
import pytest
import requests

BASE_URL = os.environ['REACT_APP_BACKEND_URL'].rstrip('/')
API = f"{BASE_URL}/api"
RESEARCH_CODE = "735044"

REQUIRED_FIELDS = ["titulo", "empresa", "ciudad", "modalidad", "duracion",
                   "duracion_meses", "requisitos_clave", "beneficios",
                   "por_que_interesa", "tipo_practica", "descripcion",
                   "responsabilidades"]
NEW_UXUI_IDS = list(range(19, 27))  # 19..26
NEW_OTHER_IDS = [27, 28, 29, 30, 31]


@pytest.fixture(scope="module")
def s():
    sess = requests.Session()
    sess.headers.update({"Content-Type": "application/json"})
    return sess


# -------- catalog integrity --------
class TestCatalog:
    def test_practices_count_31_no_dupes_all_fields(self, s):
        r = s.get(f"{API}/practices")
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 31
        ids = [p["id"] for p in data]
        assert sorted(ids) == list(range(1, 32))
        assert len(set(ids)) == 31
        for p in data:
            for k in REQUIRED_FIELDS:
                assert k in p and p[k] not in (None, "", []), f"missing {k} in id {p['id']}"
            assert isinstance(p["responsabilidades"], list) and len(p["responsabilidades"]) >= 1

    def test_facets_include_new_types(self, s):
        data = s.get(f"{API}/facets").json()
        for t in ("UX/UI", "Backend", "DevOps", "Infraestructura"):
            assert t in data["tipos"], f"missing tipo {t}"

    def test_filter_uxui_returns_8_new(self, s):
        data = s.get(f"{API}/practices", params={"tipo_practica": "UX/UI"}).json()
        ids = sorted(p["id"] for p in data)
        assert ids == NEW_UXUI_IDS, f"UX/UI filter returned {ids}"
        assert all(p["tipo_practica"] == "UX/UI" for p in data)

    def test_filters_still_work(self, s):
        r = s.get(f"{API}/practices", params={"ciudad": "Rancagua"}).json()
        assert len(r) >= 3 and all(p["ciudad"] == "Rancagua" for p in r)
        r = s.get(f"{API}/practices", params={"modalidad": "Remoto"}).json()
        assert all("remoto" in p["modalidad"].lower() for p in r)
        r = s.get(f"{API}/practices", params={"duracion": "1-3"}).json()
        assert all(1 <= p["duracion_meses"] <= 3 for p in r)


# -------- detail for new ids --------
class TestNewDetail:
    @pytest.mark.parametrize("pid", NEW_UXUI_IDS + NEW_OTHER_IDS)
    def test_detail_for_new(self, s, pid):
        r = s.get(f"{API}/practices/{pid}", params={"usuario_id": 1, "modo": "manual"})
        assert r.status_code == 200, f"id {pid} -> {r.status_code}"
        p = r.json()
        for k in ("descripcion", "responsabilidades", "explicaciones", "senales", "relacionadas"):
            assert k in p
        assert len(p["senales"]) == 6


# -------- recommendations coherence + determinism --------
class TestRecos:
    def test_deterministic(self, s):
        r1 = s.get(f"{API}/recommendations/1").json()["items"]
        r2 = s.get(f"{API}/recommendations/1").json()["items"]
        assert [x["id"] for x in r1] == [x["id"] for x in r2]

    def test_profile2_frontend_prioritises_react_uxui(self, s):
        # Profile 2 = Front-end. Top 10 should contain multiple UX/UI or Front-end
        top = s.get(f"{API}/recommendations/2").json()["items"][:10]
        types = [x["tipo_practica"] for x in top]
        assert sum(1 for t in types if t in ("UX/UI", "Front-end", "UX")) >= 4, types

    def test_profile3_devops_prioritises_infra(self, s):
        top = s.get(f"{API}/recommendations/3").json()["items"][:10]
        types = [x["tipo_practica"] for x in top]
        assert sum(1 for t in types if t in ("DevOps", "Infraestructura", "Soporte TI")) >= 3, types

    def test_profile1_data_prioritises_data(self, s):
        top = s.get(f"{API}/recommendations/1").json()["items"][:10]
        types = [x["tipo_practica"] for x in top]
        assert sum(1 for t in types if t == "Data") >= 3, types


# -------- Modo Prueba: UX/UI recognition --------
class TestModoPrueba:
    def _create(self, s, version="manual"):
        r = s.post(f"{API}/test/sessions", json={
            "participant_id": f"TEST_EXP-{uuid.uuid4().hex[:6]}",
            "version": version,
        })
        assert r.status_code == 200
        return r.json()

    def test_session_catalog_has_31(self, s):
        st = self._create(s)
        sid = st["sesion"]["id"]
        items = s.get(f"{API}/test/sessions/{sid}/practices").json()["items"]
        assert len(items) == 31

    def test_uxui_new_counts_as_found_others_dont(self, s):
        st = self._create(s)
        sid = st["sesion"]["id"]
        # Register a search event so T1's validator won't complain
        s.post(f"{API}/test/sessions/{sid}/events", json={
            "event_type": "SEARCH", "screen": "test_explorer",
            "metadata": {"q": "UX/UI"},
        })
        # UX/UI new: 19, 20, 21 -> should be counted as found
        for pid in [19, 20, 21]:
            s.post(f"{API}/test/sessions/{sid}/events", json={
                "event_type": "PRACTICE_VIEWED", "screen": "test_explorer",
                "metadata": {"practica_id": pid},
            })
        # Non UX/UI: 27, 28, 31 -> should NOT be counted
        for pid in [27, 28, 31]:
            s.post(f"{API}/test/sessions/{sid}/events", json={
                "event_type": "PRACTICE_VIEWED", "screen": "test_explorer",
                "metadata": {"practica_id": pid},
            })
        state = s.get(f"{API}/test/sessions/{sid}").json()
        assert set(state["encontradas"]) == {19, 20, 21}
        assert set(state["vistas"]) >= {19, 20, 21, 27, 28, 31}

    def test_full_flow_t1_to_finish_with_new_uxui(self, s):
        st = self._create(s)
        sid = st["sesion"]["id"]
        pids = [19, 20, 21]

        # T1: search + view details
        s.post(f"{API}/test/sessions/{sid}/events", json={
            "event_type": "SEARCH", "screen": "test_explorer", "metadata": {"q": "UX/UI"},
        })
        for pid in pids:
            s.post(f"{API}/test/sessions/{sid}/events", json={
                "event_type": "PRACTICE_VIEWED", "screen": "test_explorer",
                "metadata": {"practica_id": pid},
            })
        r = s.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 200, r.text
        assert r.json()["sesion"]["current_task"] == 2

        # T2: save all 3
        for pid in pids:
            s.post(f"{API}/test/sessions/{sid}/saved",
                   json={"practica_id": pid, "origen": "card"})
        r = s.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 200, r.text

        # T3: compare + open comparison
        for pid in pids:
            s.post(f"{API}/test/sessions/{sid}/compare",
                   json={"practica_id": pid, "origen": "card"})
        s.post(f"{API}/test/sessions/{sid}/events", json={
            "event_type": "COMPARISON_VIEWED", "screen": "test_comparison", "metadata": {},
        })
        r = s.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 200, r.text

        # T4: apply to 3
        for pid in pids:
            s.post(f"{API}/test/sessions/{sid}/apply",
                   json={"practica_id": pid, "origen": "detail"})
        r = s.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 200, r.text

        # T5: view 3 practices
        for pid in [22, 23, 24]:
            s.post(f"{API}/test/sessions/{sid}/events", json={
                "event_type": "PRACTICE_VIEWED", "screen": "test_explorer",
                "metadata": {"practica_id": pid},
            })
        r = s.post(f"{API}/test/sessions/{sid}/advance")
        assert r.status_code == 200, r.text

        # Finish
        r = s.post(f"{API}/test/sessions/{sid}/finish")
        assert r.status_code == 200, r.text
        final = r.json()
        assert final["sesion"]["completed"] is True


# -------- Admin still works with expanded catalog --------
class TestAdminExpanded:
    def test_admin_list_and_create_id_32(self, s):
        # list via /practices (admin panel uses same endpoint)
        r = s.get(f"{API}/practices")
        assert r.status_code == 200
        assert len(r.json()) == 31

        # create -> should get id 32
        payload = {
            "titulo": "TEST_EXP Practica Nueva", "empresa": "TEST",
            "ciudad": "Santiago de Chile", "modalidad": "Remoto",
            "duracion": "3 meses", "duracion_meses": 3,
            "requisitos_clave": "test", "beneficios": "test",
            "por_que_interesa": "test", "tipo_practica": "QA",
            "descripcion": "descripcion de prueba",
            "responsabilidades": ["hacer test"],
        }
        r = s.post(f"{API}/admin/practices", json=payload)
        assert r.status_code == 200, r.text
        created = r.json()
        assert created["id"] == 32
        new_id = created["id"]

        # cleanup
        d = s.delete(f"{API}/admin/practices/{new_id}")
        assert d.status_code == 200

        # verify back to 31
        assert len(s.get(f"{API}/practices").json()) == 31
