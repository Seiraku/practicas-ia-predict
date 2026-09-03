# UniPrácticas AI — PRD

## Problema original
Plataforma full-stack (React + FastAPI + MongoDB) para estudiantes de Informática que buscan prácticas.
Dos modos para A/B testing: (1) Manual (buscar/filtrar), (2) Predictivo (recomendador local scikit-learn:
TF-IDF + Regresión Logística). Incluye "Modo Prueba" para investigación UX no moderada: sesiones aisladas,
condición ciega (blinding), registro de interacciones/tiempos y exportación CSV/JSON para el panel del investigador.

Idioma de comunicación con el usuario: **español**.

## Arquitectura
- backend: `server.py`, `recommender.py`, `test_mode.py`, `data_seed.py`
- frontend: páginas `Dashboard, Explorar, Detalle, Guardadas, Comparar, Postulaciones, Perfil, Admin, Prueba, Resultados`
- Mongo: `practicas`, `perfiles`, `interacciones_usuario`, `test_sessions`, `task_results`, `interaction_events`
- Código de investigador/admin: `735044` (RESEARCH_ACCESS_CODE en backend/.env)
- Sin integraciones de terceros (recomendador local).

## Implementado
- Portal completo: explorar, guardar, comparar, postular, recomendaciones y explicaciones (modo predictivo).
- Panel Admin de catálogo (31 prácticas, 8 UX/UI).
- Modo Prueba aislado y ciego, con heartbeat/inactividad y botón "Saltar tarea" tras 60 s.
- Panel de Resultados del investigador: resumen, comparación por versión, timeline y exports CSV/JSON.
- **2026-06 — Tarea 5 retirada del flujo**: el Modo Prueba consta de T1–T4. Se mantiene la fila T5 en
  `task_results` con `status="not_applicable"`, `duration_seconds=0`, `active_seconds=0`, no saltada y sin éxito,
  de modo que las tablas/exports conservan la columna T5 en 0 y no afecta el tiempo total ni promedios.
  Cambios: `TAREAS` (4), `TAREAS_TABLA`, helper `_activas()`, `/finish` ignora `not_applicable`,
  `_estado` devuelve solo tareas activas, texto de intro "4 tareas guiadas".
  Sesiones históricas se dejaron intactas por decisión del usuario.
- **2026-06 — Test flaky resuelto**: el fixture de limpieza de `tests/test_test_mode.py` borraba sesiones de otros
  workers de xdist; ahora solo borra las sesiones creadas por su propio worker. 23/23 tests en verde.

- **2026-06 — Perfil orientado a UX/UI**: en los 3 perfiles del portal y en `PERFIL_PRUEBA` se quitaron las
  habilidades ajenas a UX/UI. Ahora habilidades = UX/UI, Diseño UX, Diseño visual, Ingeniería de front-end,
  Figma, Prototipado, Accesibilidad; intereses = Front-end, Diseño UX, Investigación UX, UX/UI
  (`data_seed.py` + migración aplicada a la colección `perfiles`).

- **2026-06 — Modo Prueba rediseñado (4 tareas nuevas) + perfil editable**:
  - «Guardadas» renombrado a «Me interesa» en todo el Modo Prueba (botones, pestaña, contador, textos).
  - Perfil aislado por sesión (`test_sessions.perfil`) editable desde la pestaña «Mi perfil»
    (`POST /api/test/sessions/{id}/profile`, eventos PROFILE_SKILL_/PROFILE_INTEREST_ADDED|REMOVED).
    Alimenta las recomendaciones del modo predictivo.
  - T1: agregar la habilidad «Investigación UX» (quitada del perfil inicial de la prueba).
  - T2: marcar «Me interesa» en 1 práctica de diseño con «proyectos para portafolio» + 2 parecidas
    (IDs objetivo 7, 13, 19, 22, 25). En predictivo la lista se reordena y marca `similar_a_marcadas`.
  - T3: comparar las 3 marcadas. T4: postular a 2 de las 3.
  - Portal normal: `PUT /api/profiles/{id}/attributes` y edición de habilidades/intereses en `/perfil`
    (sin recálculo forzado de recomendaciones, solo persistencia).
  - Verificado: 27/27 pytest backend + E2E frontend (iteration_9.json, bug de copy en TestBar corregido).

## Backlog
- P1: Actualizar `README.md` (ejecución, Modo Prueba, panel de investigador, catálogo, exports).
- P2: Preguntar en una línea por qué se saltó una tarea.
- P2: Umbral de 60 s configurable desde el panel del investigador.
