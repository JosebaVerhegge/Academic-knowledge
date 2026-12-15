# Conectar con mi biblioteca — primera entrega

Estado: E1 funcional en versión experimental, 7 de diciembre de 2026. La utilidad científica de las sugerencias sigue pendiente de revisión independiente.

## Uso

1. Abrir un artículo en **Lectura**.
2. Seleccionar una frase o un párrafo y pulsar **Conectar con mi biblioteca**.
3. Consultar hasta cinco pasajes relacionados en el panel lateral. Elegir biblioteca completa o colección del proyecto.
4. Pulsar **Leer en contexto** para abrir la página original de la sugerencia con el pasaje resaltado.
5. Elegir un proyecto y **Guardar fragmento** para conservar la fuente exacta. El artículo se incorpora a la colección cuando sea necesario.

Requiere E5 local cargado e índice disponible. No utiliza Ollama, generación de texto ni servicios externos. La selección puede tener hasta 4.000 caracteres; si supera el contexto del modelo se codifica en segmentos acotados, sin truncarla silenciosamente. La función asistida requiere JavaScript; la lectura y captura manual de evidencias mantienen su funcionamiento previo.

## Recuperación y fuentes

- El alcance se aplica antes de calcular similitudes. Se excluye el documento de partida y, cuando existe un DOI coincidente, otros PDF de esa publicación.
- Se recorren los vectores del modelo activo y se retienen tres candidatos por documento. La selección final muestra un pasaje por publicación identificada por DOI, o por documento cuando no hay DOI, hasta cinco resultados. La agrupación depende de los metadatos disponibles; no es una desambiguación global de publicaciones.
- Se descartan repeticiones exactas normalizadas y se favorece así la diversidad de fuentes. No se asigna automáticamente una relación de apoyo, contradicción o influencia.
- Se filtran pasajes cuyo contenido está dominado (80 % o más) por secciones bibliográficas detectadas mediante encabezados explícitos en la segunda mitad del documento. Los apéndices identificables reabren el contenido. Es un filtro conservador: no reconoce todas las bibliografías ni elimina esas secciones de los originales o índices.
- Cada pasaje conserva documento, página física, offsets, cita exacta y huella SHA-256 del texto. Antes de devolverlo se comprueban vigencia del texto, versión bibliográfica y alcance.
- Guardar comprueba origen y destino, y vuelve a comprobar la fuente de partida dentro de la transacción que incorpora la evidencia. La repetición de la misma acción devuelve el registro existente, sin duplicarlo ni modificar interpretaciones anteriores.
- Si una fuente cambia, se rechaza el guardado obsoleto. Un enlace de contexto antiguo muestra el aviso de cambio y permite leer la página actual, sin resaltar una posición como si siguiera vigente.

Los resultados son vecinos por similitud, no evidencia de que los autores estén de acuerdo. No se ha calibrado un umbral de abstención para afirmar que no existe ninguna conexión útil. La cobertura incompleta, la falta de índice, las colecciones vacías y los fallos muestran mensajes específicos. Las fuentes permanecen disponibles para revisión.

## Implementación

- `sources.py`: contrato inmutable de pasaje y comprobación de vigencia.
- `SemanticIndex.passage_candidates`: recuperación acotada al modelo y colección, segmentos de consulta y candidatos por documento.
- `connections.py`: exclusión de origen, diversidad, trazabilidad y guardado mediante el motor de evidencias existente.
- `POST /connections` y `POST /connections/save`: peticiones locales con token CSRF, origen y límites de cuerpo. Los fragmentos no se incluyen en la URL de búsqueda.
- Panel progresivo en el lector: cancela respuestas antiguas cuando cambia el alcance, mantiene el proyecto y presenta los contenidos como texto, sin interpretar HTML de los documentos.
- Los enlaces de contexto contienen identificadores, offsets y huella; no la cita. Las fuentes y revisiones existentes no se alteran al consultar conexiones.

No se añade ninguna dependencia ni migración de base de datos. No se crean afirmaciones, relaciones científicas ni revisiones automáticamente. Las operaciones de búsqueda son interactivas y síncronas; las tareas largas de generación quedan para E2.

## Evaluación registrada

El [protocolo de evaluación](../evaluation/connections/README.md) prepara 20 selecciones de documentos distintos sin consultar el ranking: 12 en español, cuatro en inglés y cuatro en portugués según los catálogos. Se conservan en `evaluation/private/connections/cases.json`, con fuentes y huella del corpus; todos los juicios siguen pendientes. La selección necesita curación humana antes de considerarse representativa del uso.

Diagnóstico técnico con E5 real, modelo ya cargado y biblioteca de 50 artículos: 20 consultas, mediana 0,316 s y p95 0,357 s. Todos los pasajes se comprobaron contra sus extracciones. El diagnóstico no calcula métricas de relevancia. Archivo privado: `evaluation/private/connections/diagnostic-v2.json`, política `connections/2`. La primera medición se conserva aparte como diagnóstico histórico anterior al filtro de referencias; no se sobrescribe.

Prueba de navegador con biblioteca sintética separada: seleccionar un texto repetido, recuperar conexiones, cambiar destino y alcance, colección vacía, guardar, reintentar sin duplicados, abrir el contexto resaltado y rechazar un guardado tras cambiar la fuente. Sin excepciones JavaScript y sin desbordamiento horizontal a 390 px. El modelo determinista de esa prueba no mide calidad semántica. Registro privado: `artifacts/connections-browser-report.json`.

Prueba de lectura sobre el piloto con E5 real: cinco resultados visibles, escritorio y 390 px, sin escrituras de evidencias ni excepciones JavaScript. Registro: `artifacts/connections-live-report.json`; capturas privadas `artifacts/connections-live-desktop.png` y `artifacts/connections-live-mobile.png`.

Regresión integrada final: **124/124 pruebas superadas**, incluidas ocho pruebas nuevas de conexiones. Cubren fuentes exactas, diversidad y DOI, alcance antes de ranking, límites del modelo, ausencia de índice, texto repetido y Unicode, cambios de fuente durante consulta/guardado, idempotencia, contexto obsoleto, bibliografía y apéndices, CSRF y origen. Registro privado: `artifacts/connections-regression.log`.

## Trabajo pendiente antes de ampliar

1. Revisar las 20 selecciones y anotar pasajes útiles, casos difíciles y negativos de forma independiente.
2. Medir Hit@5 con esos juicios y analizar falsos positivos, bibliografías no detectadas y fragmentos poco legibles.
3. Comprobar la utilidad del recorrido con el usuario, no solo su ejecución técnica.
4. E1b tiene una primera entrega de [retomar investigación](RETOMAR.md). Abordar E2 (mesa de evidencias) según el plan, reutilizando estas fuentes y recuperación.
