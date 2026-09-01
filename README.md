# UniPrácticas AI

Portal experimental de prácticas profesionales para estudiantes de Ingeniería en Informática.
Permite comparar **búsqueda manual** vs **recomendación predictiva** sobre la misma base de datos.

Stack: React + Tailwind (frontend) · FastAPI + scikit-learn (backend) · MongoDB (persistencia).

## 1. Cómo ejecutar el proyecto

Backend:
```bash
cd backend
pip install -r requirements.txt      # incluye scikit-learn
# variables en backend/.env: MONGO_URL, DB_NAME, CORS_ORIGINS
uvicorn server:app --host 0.0.0.0 --port 8001 --reload
```

Frontend:
```bash
cd frontend
yarn install
yarn start        # usa REACT_APP_BACKEND_URL desde frontend/.env
```

Los datos iniciales (8 prácticas del CSV + 23 adicionales de informática y 3 perfiles) están en
`backend/data_seed.py` y se cargan automáticamente en MongoDB al iniciar el backend (upsert por `id`,
sin sobrescribir lo editado desde el panel).

En este entorno los servicios corren con supervisor: `sudo supervisorctl restart backend frontend`.

## 2. Cómo funciona el recomendador

`backend/recommender.py` implementa un recomendador híbrido liviano (CPU, sin APIs externas):

1. **Capa de contenido**: se construye un texto por práctica (título, tipo, requisitos, descripción,
   responsabilidades, modalidad, ciudad, beneficios) y un texto de perfil (mención, especialidad,
   habilidades, intereses, preferencia de modalidad). Se vectorizan con **TF-IDF** y se calcula
   **similitud coseno**.
2. **Características estructuradas**: coincidencia de habilidades, de intereses, de modalidad,
   compatibilidad de duración y coincidencia de especialidad.
3. **Señal de comportamiento**: centroide TF-IDF de las prácticas con interacciones positivas
   (guardar, comparar, postular, feedback útil) y similitud coseno contra ese centroide.
4. **Capa predictiva**: con al menos 4 prácticas etiquetadas (positivas/negativas) se entrena una
   **Logistic Regression** (`random_state=42`) sobre el vector de características y su probabilidad
   se mezcla con el puntaje de contenido. Con poco historial se usa solo el fallback de contenido.
5. El **slider de sensibilidad** (Exploratorio / Equilibrado / Preciso) escala el peso de la
   similitud con el perfil; en modo exploratorio se bonifican prácticas menos similares.

Todo es determinista: mismos datos ⇒ mismo orden.

## 3. Variables que usa el modelo

`sim` (TF-IDF coseno perfil–práctica), `skill` (habilidades coincidentes / total),
`interest` (intereses coincidentes / total), `modalidad` (0/1), `duracion` (0/1 dentro del rango
preferido), `especialidad` (solapamiento de términos), `behavior` (similitud con historial positivo).
El feedback negativo penaliza directamente la práctica.

## 4. Cómo se almacenan las interacciones

Colección `interacciones_usuario`: `id, usuario_id, practica_id, tipo_interaccion, timestamp, modo, detalle`.
Tipos: `search, view_detail, save, unsave, compare, uncompare, apply, feedback_positive,
feedback_negative, filter, click, mode_change`. `modo` es `manual` o `predictive`.
Otras colecciones: `practicas`, `perfiles`, `guardadas`, `comparaciones`, `postulaciones`, `config_usuario`.

## 5. Cambiar entre modo Manual y Predictivo

Interruptor **Manual / Predictivo** en la barra superior, o las pestañas **Manual | Predictivas**
en la pantalla *Explorar prácticas*. El cambio se registra como interacción `mode_change`.

## 6. Cambiar el perfil del estudiante

Selector de perfil en la barra superior (Perfil 1 — Ciencia de Datos, Perfil 2 — Front-end,
Perfil 3 — Infraestructura/DevOps). Cada perfil tiene su propio historial de interacciones.

## 7. Cómo agregar nuevas prácticas

Opción recomendada: **barra superior → Gestionar datos → pestaña Prácticas → Nueva práctica**
(crear, editar y eliminar desde la interfaz; el recomendador se recalcula al guardar).

También puedes agregar un diccionario a `PRACTICAS` en `backend/data_seed.py` (con `id`,
`duracion_meses`, `descripcion` y `responsabilidades`) y reiniciar el backend con la colección
`practicas` vacía (`db.practicas.drop()`).

API: `POST /api/admin/practices`, `PUT /api/admin/practices/{id}`, `DELETE /api/admin/practices/{id}`.

## 8. Cómo agregar nuevos perfiles

Opción recomendada: **Gestionar datos → pestaña Perfiles → Nuevo perfil** (habilidades e intereses
separados por comas; duración preferida con formato `3-6`).

También puedes agregar una entrada a `PERFILES` en `backend/data_seed.py`.

API: `POST /api/admin/profiles`, `PUT /api/admin/profiles/{id}`, `DELETE /api/admin/profiles/{id}`.
Al eliminar un perfil se borra también su historial de interacciones, guardadas, comparaciones y
postulaciones. Siempre debe quedar al menos una práctica y un perfil.

## 9. Cómo consultar las interacciones registradas

- `GET /api/interactions/{usuario_id}` — listado y resumen por tipo.
- `GET /api/metrics/{usuario_id}` — totales por modo, por tipo y prácticas exploradas.
- Vista *Perfil → Registro experimental* muestra los mismos datos en la interfaz.
- Directo en MongoDB: `db.interacciones_usuario.find({usuario_id: 1})`.

## Modo Prueba (Evaluación Experimental)

Ruta del participante: **`/prueba`** · Panel del investigador: **`/resultados`**
(código de acceso en `backend/.env` → `RESEARCH_ACCESS_CODE`).

- Cada participante obtiene una **sesión aislada** (`session_id` UUID) identificada por su **ROL USM**
  (obligatorio en la pantalla inicial, se usa solo para cruzar la prueba con la encuesta SUS). Nada se
  comparte entre participantes: encontradas, guardadas, comparación, postulaciones, progreso y tiempos
  viven en la sesión.
- La sesión se guarda en `localStorage`, por lo que el participante puede cerrar el navegador y
  continuar la misma sesión.
- **Experimento ciego**: la condición (`manual` / `predictive`) se asigna automáticamente de forma
  equilibrada, se mantiene fija y **nunca se muestra al participante** (la API pública no expone el
  campo `version`, solo el flag `explicaciones_activas`). En el panel del investigador sí se ve.
- Las 5 tareas son idénticas en ambas condiciones: **T1** encontrar 3 prácticas UX/UI usando
  búsqueda/filtros, abrir su detalle y revisar si sirven para portafolio o si cubren gastos de
  transporte · **T2** guardar 3 prácticas UX/UI (no necesariamente las mismas) · **T3** agregar esas 3
  guardadas a la comparación y abrirla · **T4** postular a esas 3 · **T5** revisar al menos 3
  prácticas. No existe ningún "modo selección": Postular, Guardar y Comparar están directamente en la
  tarjeta y en el detalle.
- **Saltar tarea**: pasados 60 s (`SKIP_AFTER_SECONDS`) aparece el botón «Saltar esta tarea»; la tarea
  queda con `status="skipped"`, `success=false`, su tiempo registrado y un evento `TASK_SKIPPED`. Las
  tareas saltadas se muestran en el panel (columna *Saltadas* y marca «(saltada)») y en los CSV
  (`tareas_saltadas`, `skipped`).
- Al terminar se indica al participante realizar la **encuesta SUS** externa.
- El perfil académico es fijo (`Estudiante de Prueba`, no editable).
- **5 tareas obligatorias** con validación en el servidor; el botón "Siguiente tarea" solo avanza si
  se cumple la condición, y cada intento fallido se registra (`error_attempts` +
  evento `TASK_FAILED_ATTEMPT`) con el mensaje específico de lo que falta.
- Cronómetro general + cronómetro por tarea (`start_time`, `end_time`, `duration_seconds`),
  calculados en el backend en segundos.
- Eventos registrados: `PAGE_VIEW, SEARCH, FILTER_APPLIED, FILTER_REMOVED, RECOMMENDATION_VIEWED,
  RECOMMENDATION_CLICKED, AI_EXPLANATION_VIEWED, TRANSPARENCY_VIEWED, PRACTICE_SELECTED,
  PRACTICE_VIEWED, PRACTICE_SAVED, APPLICATION_STARTED, TASK_COMPLETED, TASK_FAILED_ATTEMPT,
  NAVIGATION_BACK, TEST_COMPLETED, TEST_ABANDONED`.
- Colecciones: `test_sessions`, `task_results`, `interaction_events`, `saved_practices_session`.
- **Aviso de inactividad**: el frontend envía un latido cada 20 s; si pasa más tiempo que
  `INACTIVITY_THRESHOLD_SECONDS` (por defecto 120 s) sin actividad, se registra un evento
  `INACTIVITY_DETECTED`, se acumula `inactive_seconds` en la sesión y en la tarea, y el participante
  ve un aviso indicando que ese tiempo no cuenta. Cada tarea guarda `duration_seconds`,
  `active_seconds` (= total − inactividad) e `inactivity_pauses`; la sesión guarda
  `total_duration_seconds` y `total_active_seconds`.
- **Vista de sesión**: en el panel, el botón "Ver recorrido" de cada participante abre el detalle
  paso a paso (`GET /api/test/sessions/{id}/timeline`): tarjetas de tiempo total/activo/inactividad,
  tabla de tareas con tiempos, clics, navegación, errores y filtros, y la lista cronológica de
  eventos con el segundo relativo, el delta entre pasos y las pausas resaltadas.
- Panel de resultados: resumen general, métricas por tarea, comparación Manual vs Predictiva y tabla
  por participante (P001 · Manual · T1…T5 · total · activo · inactividad). Descargas: **CSV resumen
  por participante**, **CSV por tarea**, **CSV de eventos** y **JSON completo**.

API del modo prueba: `POST /api/test/sessions`, `GET /api/test/sessions/{id}`,
`POST /api/test/sessions/{id}/events`, `GET /api/test/sessions/{id}/practices`,
`GET /api/test/sessions/{id}/practices/{pid}`, `POST .../select`, `POST .../saved`,
`DELETE .../saved/{pid}`, `POST .../apply`, `GET .../validate`, `POST .../advance`,
`POST .../finish`, `POST .../abandon`, `GET /api/test/results` (header `x-research-code`),
`GET /api/test/export/{summary|tasks|events}.csv?code=`, `GET /api/test/export/results.json?code=`.

## API principal

`GET /api/profiles` · `GET /api/practices` · `GET /api/practices/{id}` ·
`GET /api/recommendations/{usuario_id}` · `POST /api/interactions` ·
`POST /api/saved` · `DELETE /api/saved/{id}` · `POST /api/compare` · `DELETE /api/compare/{id}` ·
`POST /api/applications` · `POST /api/feedback` · `GET /api/profile/{id}/signals` ·
`GET|PUT /api/settings` · `GET /api/metrics/{id}` · `POST /api/reset/{id}`
