# Retomar investigación

Primera entrega F6/E1b, versión 0.12.0. Funciona localmente sin modelo ni JavaScript.

## Uso

1. Añade el artículo a un proyecto y ábrelo desde su colección.
2. En la página donde quieras continuar, pulsa **Continuar desde aquí la próxima vez**, en el panel Punto de lectura. El panel indica el proyecto de destino.
3. Vuelve al proyecto. **Continuar lectura** abre el mismo artículo y página física del PDF.
4. En **Añadir próximo paso**, escribe una tarea o pregunta pendiente. Puedes completarla y reabrirla. Se muestran tres pendientes; los demás y los completados se despliegan cuando los necesitas.
5. **Fragmentos y notas recientes** ofrece accesos a las últimas cinco incorporaciones de esos tipos.

El punto se cambia deliberadamente mediante el botón. Abrir un artículo, navegar, buscar conexiones o cambiar el selector de otro formulario no lo sustituye. Se conserva un punto por proyecto; el marcador del lector muestra su proyecto explícitamente. Solo se puede marcar un artículo que ya pertenezca a ese proyecto. Un cambio de destino se hace abriendo el artículo con el contexto del otro proyecto.

Si la extracción de texto cambia, el proyecto avisa y permite abrir la página actual. Dos pestañas no pueden sustituir silenciosamente un punto cambiado: la que conserve una revisión anterior debe recargarse. Un reintento idéntico es idempotente.

Los próximos pasos los escribe el investigador. No se generan tareas, resúmenes ni compromisos. Los cambios completar/reabrir conservan historial. Archivar el proyecto impide nuevas escrituras; restaurarlo conserva el contexto.

## Persistencia y verificación

SQLite v10 añade `reading_positions`, `project_tasks` y `project_task_events`; los datos se incluyen en la exportación JSON del proyecto y en la copia completa de la biblioteca. Los borradores de formularios permanecen separados en la pestaña del navegador. La migración 0–9 → 10 es transaccional.

Regresión integrada: **136/136 pruebas**, con migración desde cada versión admitida, restauración de copia con marcador/tareas, aislamiento por proyecto, reintentos, concurrencia, fuente modificada, archivo, CSRF y exportación. Registro privado: `artifacts/resume-regression.log`.

Navegador con biblioteca sintética: marcador, pendientes, completar/reabrir, proyecto distinto, formulario sin JavaScript y selecciones exactas con CRLF, CR y Unicode. Sin excepciones JavaScript ni desbordamiento horizontal a 390 px. Registro privado: `artifacts/resume-browser-report.json`. Estas pruebas técnicas no miden usabilidad con participantes ni relevancia científica.

Antes de migrar el piloto se guardó una copia completa, verificando los 51 archivos. La actualización preservó el contenido de las 32 tablas anteriores, los 50 documentos y las 723 páginas, con integridad y claves foráneas correctas. Registro privado: `artifacts/resume-migration-report.json`.

Queda para otro incremento el registro automático de lectura con interacción e intervalo visible; esta entrega usa un botón explícito para evitar aperturas accidentales. La lista reciente reúne fragmentos y notas, sin presentar una cronología completa de todas las operaciones del proyecto.
