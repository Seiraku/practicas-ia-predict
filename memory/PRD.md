# PRD — UniPrácticas AI

## Problema original
Aplicación web full-stack en español para estudiantes de Ingeniería en Informática que buscan
prácticas profesionales. Objetivo experimental: comparar **búsqueda manual/tradicional** vs
**búsqueda con recomendación predictiva** sobre la misma base de prácticas y perfiles, registrando
todas las interacciones para un estudio de experiencia de usuario. Sin match score, sin fotografías
de ofertas, sin barra lateral derecha, sin APIs de IA externas ni GPU.

## Arquitectura
- Frontend: React + Tailwind + shadcn/ui + lucide-react (Outfit / Karla).
- Backend: FastAPI, rutas bajo `/api`.
- Persistencia: MongoDB (`practicas`, `perfiles`, `interacciones_usuario`, `guardadas`,
  `comparaciones`, `postulaciones`, `config_usuario`).
- IA local: scikit-learn — TF-IDF + cosine similarity + características estructuradas +
  Logistic Regression (`random_state=42`, determinista). Archivo `backend/recommender.py`.

## Personas
1. Perfil 1 — Ciencia de Datos (3º año, Python/SQL/visualización).
2. Perfil 2 — Front-end (4º año, HTML/CSS/JS/React/Git).
3. Perfil 3 — Infraestructura y DevOps (3º año, Linux/redes/scripting/Docker).

## Requisitos centrales (estáticos)
- Dos modos conmutables (manual / predictivo) sobre los mismos datos.
- Explicabilidad simple ("Recomendado porque…") + panel de transparencia con barras de señales.
- Registro de interacciones: search, view_detail, save, unsave, compare, uncompare, apply,
  feedback_positive, feedback_negative, filter, click, move_state, mode_change (con `modo`).
- Guardar, comparar (máx. 3), postular, feedback, configuración del algoritmo.

## Implementado (junio 2026)
- **Vista de sesión** en el panel del investigador (`GET /api/test/sessions/{id}/timeline`): recorrido
  paso a paso con segundo relativo, delta entre eventos, clics, navegación, errores y pausas
  resaltadas, más tiempos por tarea (total / activo / inactividad).
- **Aviso de inactividad**: latido cada 20 s, evento `INACTIVITY_DETECTED`, `inactive_seconds`
  acumulado por sesión y tarea, `active_seconds` = total − inactividad, aviso al participante y
  columnas de inactividad/tiempo activo en el panel y en los CSV.
- **Modo Prueba / Evaluación Experimental** (`/prueba`): sesiones aisladas por participante
  (`session_id` + código anónimo P001…), perfil experimental fijo, 5 tareas obligatorias validadas
  en servidor con mensajes específicos, cronómetro general y por tarea, registro de eventos
  (`interaction_events`) y postulación simulada. Panel de investigador (`/resultados`, protegido con
  `RESEARCH_ACCESS_CODE`) con resumen, métricas por tarea, comparación Manual vs Predictiva, tabla
  por participante y exportación CSV (resumen, por tarea, eventos) y JSON.
- Panel "Gestionar datos" (`/admin`): alta, edición y baja de prácticas y perfiles desde la UI, con
  recálculo inmediato del recomendador (`reload_cache`) y limpieza en cascada al eliminar.
- 31 prácticas (8 del CSV original + 23 adicionales de informática, 14 relacionadas con UX/UI) y 3 perfiles seedeados.
- Dashboard con bienvenida, resumen de perfil, KPIs y "Recomendaciones para ti".
- Explorar con pestañas Manual | Predictivas, buscador y 4 filtros funcionales.
- Detalle con descripción, responsabilidades, requisitos, beneficios, relacionadas,
  "¿Por qué es una buena opción para ti?", transparencia colapsable y feedback.
- Guardadas (tabla con fecha y acciones), Comparación objetiva hasta 3, Mis Postulaciones.
- Perfil con "Qué aprendió el sistema sobre ti" (confianza alta/media/baja), slider de
  sensibilidad (Exploratorio/Equilibrado/Preciso), toggle de personalización activa,
  última actualización del modelo, interacciones consideradas, registro experimental y reset.
- Acción "Mover a" (Guardadas / Comparación / Postulación) con interacción `move_state`.
- README con las 9 secciones de documentación solicitadas.
- Testing: backend 23/23 pruebas OK; flujos de frontend verificados end-to-end.

## Backlog priorizado
- P1: exportar interacciones a CSV para el análisis del experimento.
- P1: cronómetro por tarea (éxito/fracaso y tiempo de realización por tarea experimental).
- P2: modo oscuro y versión móvil optimizada.
- P2: estados de postulación editables (en revisión, entrevista, cerrada).

## Próximas tareas
1. Exportación CSV/JSON de `interacciones_usuario` por perfil y modo.
2. Registro de tareas experimentales con inicio/fin y resultado.
3. Estados de postulación editables.
