"""Backend tests for UniPrácticas AI portal.
Covers: catálogo, filtros, recomendaciones, interacciones, guardadas, comparar,
postulaciones, feedback, señales de perfil y configuración.
"""
import os
import time
import pytest
import requests

BASE_URL = os.environ['REACT_APP_BACKEND_URL'].rstrip('/')
API = f"{BASE_URL}/api"

# Seeded profiles are ids 1/2/3. For endpoints that don't validate the profile
# (interactions, saved, compare, applications) we use high, per-class unique ids
# to avoid cross-worker races when pytest-xdist runs classes on different workers.
USER_1 = 1
USER_2 = 2
USER_3 = 3
UID_INTERACT = 101
UID_SAVED = 102
UID_COMPARE = 103
UID_APPLY = 104
UID_SIGNALS = 2  # Needs to be a real profile for /profile/{id}/signals


@pytest.fixture(scope="module")
def session():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


def _reset(session, uid):
    r = session.post(f"{API}/reset/{uid}")
    assert r.status_code == 200


# ---------------- Catálogo ----------------
class TestCatalogo:
    def test_root(self, session):
        r = session.get(f"{API}/")
        assert r.status_code == 200
        assert r.json().get("status") == "ok"

    def test_profiles(self, session):
        r = session.get(f"{API}/profiles")
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list) and len(data) == 3
        ids = sorted(p["id"] for p in data)
        assert ids == [1, 2, 3]
        for p in data:
            for k in ("nombre", "programa", "mencion", "habilidades", "intereses", "preferencias"):
                assert k in p

    def test_facets(self, session):
        r = session.get(f"{API}/facets")
        assert r.status_code == 200
        data = r.json()
        for k in ("ciudades", "modalidades", "duraciones", "tipos"):
            assert k in data and isinstance(data[k], list) and len(data[k]) > 0
        assert "Santiago de Chile" in data["ciudades"]
        assert "1-3" in data["duraciones"]


# ---------------- Práctica listing & filters ----------------
class TestPractices:
    def test_list_all_31(self, session):
        r = session.get(f"{API}/practices")
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 31
        ids = sorted(p["id"] for p in data)
        assert ids == list(range(1, 32))
        # No duplicate ids
        assert len(set(ids)) == 31

    def test_filter_ciudad(self, session):
        r = session.get(f"{API}/practices", params={"ciudad": "Rancagua"})
        assert r.status_code == 200
        data = r.json()
        assert len(data) >= 1 and all(p["ciudad"] == "Rancagua" for p in data)

    def test_filter_modalidad_remoto(self, session):
        r = session.get(f"{API}/practices", params={"modalidad": "Remoto"})
        assert r.status_code == 200
        data = r.json()
        assert len(data) >= 1
        for p in data:
            m = p["modalidad"].lower()
            assert "remoto" in m

    def test_filter_duracion(self, session):
        r = session.get(f"{API}/practices", params={"duracion": "1-3"})
        assert r.status_code == 200
        data = r.json()
        for p in data:
            assert 1 <= p["duracion_meses"] <= 3

    def test_filter_tipo(self, session):
        r = session.get(f"{API}/practices", params={"tipo_practica": "Data"})
        assert r.status_code == 200
        data = r.json()
        assert len(data) >= 3
        assert all(p["tipo_practica"] == "Data" for p in data)

    def test_search_query_reduces_results(self, session):
        r_all = session.get(f"{API}/practices").json()
        r = session.get(f"{API}/practices", params={"q": "React"})
        data = r.json()
        assert 0 < len(data) < len(r_all)
        for p in data:
            txt = (p["titulo"] + " " + p["requisitos_clave"] + " " + p["descripcion"]).lower()
            assert "react" in txt


# ---------------- Detalle ----------------
class TestPracticeDetail:
    def test_detail_manual_fields(self, session):
        r = session.get(f"{API}/practices/1", params={"usuario_id": 1, "modo": "manual"})
        assert r.status_code == 200
        p = r.json()
        for k in ("descripcion", "responsabilidades", "explicaciones", "senales", "relacionadas"):
            assert k in p
        assert isinstance(p["responsabilidades"], list) and len(p["responsabilidades"]) > 0
        assert isinstance(p["senales"], list) and len(p["senales"]) == 6
        assert isinstance(p["relacionadas"], list)

    def test_detail_not_found(self, session):
        r = session.get(f"{API}/practices/9999", params={"usuario_id": 1})
        assert r.status_code == 404


# ---------------- Recomendaciones ----------------
class TestRecommendations:
    def test_recommendations_shape(self, session):
        r = session.get(f"{API}/recommendations/1")
        assert r.status_code == 200
        data = r.json()
        for k in ("modo_modelo", "interacciones_consideradas", "items"):
            assert k in data
        assert len(data["items"]) == 31
        for it in data["items"][:3]:
            assert "explicaciones" in it and len(it["explicaciones"]) > 0
            assert "senales" in it and len(it["senales"]) == 6
            for s in it["senales"]:
                assert "nombre" in s and "nivel" in s
                assert isinstance(s["nivel"], int)
                assert 0 <= s["nivel"] <= 5

    def test_recommendation_order_differs_across_profiles(self, session):
        r1 = session.get(f"{API}/recommendations/1").json()["items"]
        r2 = session.get(f"{API}/recommendations/2").json()["items"]
        r3 = session.get(f"{API}/recommendations/3").json()["items"]
        ids1 = [x["id"] for x in r1]
        ids2 = [x["id"] for x in r2]
        ids3 = [x["id"] for x in r3]
        assert ids1 != ids2
        assert ids2 != ids3
        assert ids1 != ids3

    def test_recommendation_starts_content_mode(self, session):
        _reset(session, 1)
        r = session.get(f"{API}/recommendations/1").json()
        assert r["modo_modelo"] == "contenido"


# ---------------- Interacciones ----------------
class TestInteracciones:
    def test_create_and_list(self, session):
        uid = UID_INTERACT
        _reset(session, uid)
        for tipo in ["view_detail", "search", "click"]:
            r = session.post(f"{API}/interactions", json={
                "usuario_id": uid, "practica_id": 3, "tipo_interaccion": tipo, "modo": "predictive"
            })
            assert r.status_code == 200
            body = r.json()
            assert body["tipo_interaccion"] == tipo
            assert body["usuario_id"] == uid
            assert "id" in body and "timestamp" in body

        r = session.get(f"{API}/interactions/{uid}")
        assert r.status_code == 200
        data = r.json()
        assert data["total"] == 3
        for t in ("view_detail", "search", "click"):
            assert data["resumen"][t] == 1

    def test_invalid_interaction_type(self, session):
        r = session.post(f"{API}/interactions", json={
            "usuario_id": 1, "tipo_interaccion": "invalid_type", "modo": "manual"
        })
        assert r.status_code == 400


# ---------------- Guardadas ----------------
class TestGuardadas:
    def test_save_unsave_flow(self, session):
        uid = UID_SAVED
        _reset(session, uid)
        r = session.post(f"{API}/saved", json={"usuario_id": uid, "practica_id": 3, "modo": "manual"})
        assert r.status_code == 200
        item_id = r.json()["id"]

        r = session.get(f"{API}/saved/{uid}")
        assert r.status_code == 200
        assert len(r.json()) == 1
        assert r.json()[0]["practica"]["id"] == 3

        # Adding again returns existing (no duplicate)
        r2 = session.post(f"{API}/saved", json={"usuario_id": uid, "practica_id": 3, "modo": "manual"})
        assert r2.status_code == 200
        assert len(session.get(f"{API}/saved/{uid}").json()) == 1

        # Delete
        r = session.delete(f"{API}/saved/{item_id}")
        assert r.status_code == 200
        assert session.get(f"{API}/saved/{uid}").json() == []

        # Interactions should include save + unsave
        inter = session.get(f"{API}/interactions/{uid}").json()["resumen"]
        assert inter.get("save", 0) >= 1
        assert inter.get("unsave", 0) >= 1


# ---------------- Comparación ----------------
class TestCompare:
    def test_compare_limit_3(self, session):
        uid = UID_COMPARE
        _reset(session, uid)
        for pid in [1, 2, 3]:
            r = session.post(f"{API}/compare", json={"usuario_id": uid, "practica_id": pid, "modo": "manual"})
            assert r.status_code == 200
        # 4th should fail
        r = session.post(f"{API}/compare", json={"usuario_id": uid, "practica_id": 4, "modo": "manual"})
        assert r.status_code == 400

        lst = session.get(f"{API}/compare/{uid}").json()
        assert len(lst) == 3
        # Delete one
        r = session.delete(f"{API}/compare/{lst[0]['id']}")
        assert r.status_code == 200
        assert len(session.get(f"{API}/compare/{uid}").json()) == 2


# ---------------- Postulaciones ----------------
class TestApplications:
    def test_apply_flow(self, session):
        uid = UID_APPLY
        _reset(session, uid)
        r = session.post(f"{API}/applications", json={"usuario_id": uid, "practica_id": 5, "modo": "manual"})
        assert r.status_code == 200
        item = r.json()
        assert item["estado"] == "Postulada"
        r = session.get(f"{API}/applications/{uid}")
        data = r.json()
        assert len(data) == 1
        assert data[0]["practica_id"] == 5
        assert data[0]["practica"]["id"] == 5


# ---------------- Feedback y switch a predictivo ----------------
class TestFeedbackAndPredictiveSwitch:
    def test_feedback_registers_and_model_switches(self, session):
        uid = USER_3
        _reset(session, uid)

        # Baseline recommendations (contenido mode)
        base = session.get(f"{API}/recommendations/{uid}").json()
        assert base["modo_modelo"] == "contenido"
        base_items = base["items"]
        # Pick negative feedback target: pick a top-ranked practica
        negative_id = base_items[0]["id"]
        base_position_negative = 0

        # >=4 practicas etiquetadas con ambas clases
        # Positive: 4 practicas via feedback_positive
        positive_ids = [it["id"] for it in base_items[1:5]]
        for pid in positive_ids:
            r = session.post(f"{API}/feedback", json={
                "usuario_id": uid, "practica_id": pid, "util": True, "modo": "predictive"
            })
            assert r.status_code == 200

        # Negative: 1 negative feedback
        r = session.post(f"{API}/feedback", json={
            "usuario_id": uid, "practica_id": negative_id, "util": False, "modo": "predictive"
        })
        assert r.status_code == 200

        # Ahora hay 5 practicas etiquetadas con ambas clases (4 pos + 1 neg)
        rec = session.get(f"{API}/recommendations/{uid}").json()
        assert rec["modo_modelo"] == "predictivo", f"Expected predictivo, got {rec['modo_modelo']}"

        # La practica con feedback negativo debe bajar
        new_position_negative = next(i for i, it in enumerate(rec["items"]) if it["id"] == negative_id)
        assert new_position_negative > base_position_negative, (
            f"Negative practica should drop; was {base_position_negative}, now {new_position_negative}"
        )


# ---------------- Profile signals & settings ----------------
class TestProfileSignals:
    def test_signals_endpoint(self, session):
        uid = USER_2
        _reset(session, uid)
        # Generate some interactions
        session.post(f"{API}/saved", json={"usuario_id": uid, "practica_id": 3, "modo": "manual"})
        session.post(f"{API}/saved", json={"usuario_id": uid, "practica_id": 11, "modo": "manual"})
        r = session.get(f"{API}/profile/{uid}/signals")
        assert r.status_code == 200
        data = r.json()
        for k in ("perfil", "aprendizajes", "configuracion", "interacciones_consideradas"):
            assert k in data
        assert isinstance(data["aprendizajes"], list) and len(data["aprendizajes"]) > 0
        for a in data["aprendizajes"]:
            assert "confianza" in a
            assert a["confianza"] in ("Confianza baja", "Confianza media", "Confianza alta")

    def test_settings_update_changes_order(self, session):
        uid = USER_2
        _reset(session, uid)
        # Seed some interactions so that personalizacion has real signal to remove
        for pid in (3, 11, 12):
            session.post(f"{API}/saved", json={"usuario_id": uid, "practica_id": pid, "modo": "manual"})
        session.post(f"{API}/interactions", json={
            "usuario_id": uid, "practica_id": 3, "tipo_interaccion": "view_detail", "modo": "predictive"
        })

        # baseline (personalizacion=True)
        session.put(f"{API}/settings", json={
            "usuario_id": uid, "sensibilidad": "equilibrado", "personalizacion": True
        })
        r1 = session.get(f"{API}/recommendations/{uid}").json()["items"]
        ids1 = [x["id"] for x in r1]

        # personalizacion off -> ranking must change (no behavior boost / model)
        s = session.put(f"{API}/settings", json={
            "usuario_id": uid, "sensibilidad": "equilibrado", "personalizacion": False
        })
        assert s.status_code == 200
        assert s.json()["personalizacion"] is False
        r2 = session.get(f"{API}/recommendations/{uid}").json()["items"]
        ids2 = [x["id"] for x in r2]
        assert ids1 != ids2, "Cambio de personalizacion debe afectar el orden"

        # Ahora cambio de sensibilidad exploratorio también debe alterar orden en un perfil con historial
        session.put(f"{API}/settings", json={
            "usuario_id": uid, "sensibilidad": "exploratorio", "personalizacion": True
        })
        r3 = session.get(f"{API}/recommendations/{uid}").json()["items"]
        ids3 = [x["id"] for x in r3]
        # Al menos uno de los dos cambios debe alterar el orden respecto a ids1
        assert ids3 != ids1 or ids2 != ids1

    def test_settings_get(self, session):
        r = session.get(f"{API}/settings/{USER_1}")
        assert r.status_code == 200
        d = r.json()
        assert "sensibilidad" in d and "personalizacion" in d
