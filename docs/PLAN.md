# Plan director

El [documento de dirección del Observatorio](OBSERVATORIO.md) recoge la primera especialización de Academic Knowledge, el piloto con Ekain y los criterios para avanzar.

El [plan de adaptación](PLAN_ADAPTACION_OBSERVATORIO.md) fija la secuencia de entregas y define el primer incremento técnico.

La [estrategia tecnológica del Observatorio](TECHNOLOGY_STACK.md) documenta las prioridades de integración y cómo se comprobará cada tecnología.

## Principios acordados

- Corpus privado propio. La primera disciplina es sociología del deporte, no una restricción del motor.
- Procesar previamente, conservar resultados y añadir documentos de forma incremental.
- Cero APIs de pago obligatorias; las herramientas esenciales funcionan sin IA generativa. Hardware, electricidad y eventual alojamiento no son necesariamente gratuitos.
- Referencia a fragmentos originales verificables; diferenciar extracción, inferencia y validación humana.
- No convertir similitud semántica en evidencia, contradicción o influencia demostrada.
- Entregables funcionales en cada fase; avanzar solo tras verificar calidad.

## Producto

La navegación actual reúne Biblioteca, Proyectos, Conceptos y Análisis, con búsqueda global y configuración secundaria. El núcleo universal contiene documentos, autores, citas, conceptos, afirmaciones, estudios, evidencias, relaciones y proyectos. Las configuraciones disciplinares versionadas contienen vocabulario, metodologías, reglas de extracción y evaluación. Cada documento puede pertenecer a varios dominios y cada concepto puede tener definiciones no equivalentes.

## Funcionalidades de investigación aceptadas para planificar

El 7 de diciembre de 2026 el usuario pidió documentar y planificar seis ideas: mesa de evidencias para preguntar a la biblioteca, conexiones desde un párrafo, comparación de autores/enfoques, mapa de conceptos, esquema de argumento desde fragmentos y recuperación del contexto de una investigación.

El [plan de experiencia de investigación](EXPERIENCIA_INVESTIGACION.md) conserva las seis ideas, sus alcances y criterios de entrega. El usuario indicó iniciar el desarrollo y **Conectar con mi biblioteca dispone de una primera entrega experimental**: [funcionamiento y evaluación](CONEXIONES.md). También está disponible la primera entrega de [Retomar investigación](RETOMAR.md), con marcador explícito, próximos pasos manuales y accesos recientes. La base de E0 tiene fuentes verificables y un diagnóstico técnico con 20 selecciones; la anotación independiente de pertinencia sigue pendiente. El siguiente incremento propuesto es la mesa de evidencias sin generación obligatoria; comparador, esquemas y ampliaciones del mapa conservan sus propios criterios de entrega. La validación científica del corpus continúa como requisito transversal.

## Arquitectura

V0.1–0.5: Python CLI, pypdf, SQLite/FTS5, originales locales por SHA-256, bibliografía TEI versionada e índice vectorial exacto opcional. El almacenamiento está separado de la importación y de la interfaz. Es una decisión de viabilidad, no la selección definitiva de base de datos. V0.5 incorpora una interfaz HTTP/HTML/SVG local de una sola persona sin dependencias web adicionales, enlazada al núcleo Python. No hay dependencia de cloud; la arquitectura web definitiva se decidirá tras validar el piloto.

Evolución prevista: GROBID para metadatos, citas y referencias; Docling/OCR como alternativas evaluadas; PostgreSQL/pgvector para búsqueda híbrida y colaboración si la escala lo justifica; FastAPI y Next.js para la aplicación web; E5 multilingüe para embeddings locales; NetworkX y Cytoscape.js para grafos; PDF.js para visualización. Qwen pequeño vía Ollama es un candidato opcional, sujeto a evaluación. No se instalará un motor de grafos separado sin una necesidad medida.

Referencias: https://github.com/grobidOrg/grobid · https://github.com/docling-project/docling · https://github.com/pgvector/pgvector · https://github.com/huggingface/sentence-transformers · https://github.com/asreview/asreview · https://github.com/remram44/taguette · https://github.com/massimoaria/bibliometrix · https://github.com/Future-House/paper-qa · https://github.com/microsoft/graphrag

## Entregables y puertas de calidad

| Fase | Entregable | Criterio de avance |
|---|---|---|
| 00 | Viabilidad local | Probar 50 artículos representativos y medir tiempo, memoria y extracción. |
| 01 | Biblioteca | Importación, deduplicación, metadatos y acceso al original; errores por documento. |
| 02 | Búsqueda | Búsqueda textual y semántica, filtros y fragmentos con página; evaluación manual de 30 consultas. |
| 03 | Bibliometría | Resolución de referencias, redes de citas y autores, cocitación y cobertura del corpus. |
| 04 | Proyectos | Anotaciones, colecciones, evidencias, consultas reproducibles y exportación RIS/BibTeX. |
| 05 | Conocimiento | Ontología editable, conceptos, teorías, afirmaciones, estudios, evidencias y procedencia. |
| 06 | Analítica | Comparaciones contextualizadas, tendencias, análisis cualitativo y controversias candidatas. |
| 07 | IA opcional | Síntesis fundamentadas y nuevas hipótesis explícitamente no validadas. |
| 08 | Expansión | Añadir sociología general sin cambiar el núcleo; evaluar interoperabilidad y colaboración. |

Objetivos piloto (no resultados medidos): >=95% de PDFs legibles procesados; >=95% de precisión de metadatos principales; >=95% de precisión en enlaces bibliográficos aceptados automáticamente; resultado relevante en top 10 de >=90% de consultas; 100% de afirmaciones aceptadas con fragmento de origen; cero duplicados exactos y APIs facturables obligatorias. Medir cada conjunto de pruebas y reportar denominadores. No declarar ausencia de investigación a partir de un corpus parcial.

## Estado y próximo trabajo

V0.1: núcleo CLI documental con seis pruebas sintéticas. V0.2: adaptador GROBID opcional y local, importación de TEI XML, metadatos bibliográficos, referencias y menciones de citas con contexto, historial de extracciones y enlaces candidatos entre documentos. Migración SQLite v1 a v2 comprobada. Las 14 pruebas locales son sintéticas; la interfaz HTTP de GROBID está simulada, no se ha probado el servicio real. Ninguna relación se considera validada por el mero resultado de un algoritmo.

V0.3: procesamiento bibliográfico por lotes reanudable; adaptador E5 local opcional, segmentación con offsets, indexación incremental por página/modelo, recuperación coseno y RRF, similitud documental y evaluación Hit@k, MRR@k y recuperación de páginas anotadas. Migraciones v1/v2 a v3. 23 pruebas locales superadas con fixtures y embeddings simulados, incluidas las 14 regresiones. No se han validado GROBID ni E5 reales, ni su escala o precisión. El cálculo de similitud es exacto y lineal en el piloto; una migración a pgvector se decidirá con mediciones.

V0.4: revisión humana de referencias con historial e invalidación al cambiar la extracción, grafo de citas conservador, grados, cocitación y acoplamiento bibliográfico internos, distribución anual y exportación JSON. 29 pruebas locales superadas (23 regresiones y 6 nuevas). [Corpus piloto](../evaluation/pilot/README.md): 13 publicaciones localizadas, cuatro citas publicadas como controles positivos. La descarga está bloqueada en el entorno; no se han importado los PDF reales.

V0.5: primera interfaz web local para biblioteca, importación individual, búsqueda, lector por página, revisión de referencias, grafo navegable y analítica. Sin dependencias web adicionales. Siete pruebas HTTP con adaptadores simulados pasadas; la prueba de integración y la suite de regresión se ejecutaron después en V0.6. Navegador real pendiente. La decisión de revisión incorpora versiones esperadas de origen/destino. El corpus permanece sin procesar.

V0.6: módulo Investigar con proyectos, colecciones, notas, evidencias textuales con offsets y huella de extracción, etiquetas, consultas guardadas y exportaciones JSON/RIS. Migración SQLite a v5. Suite completa: 44 pruebas superadas localmente, incluidas las 37 anteriores y 7 nuevas; flujo HTTP con SQLite real y PDF sintético. Las consultas guardadas son especificaciones, no resultados congelados. Pendientes: edición y archivo, filtros por colección y verificación visual.

V0.7: base de conocimiento manual, multidisciplinar, perfiles de vocabulario versionados, términos y variantes, definiciones y argumentos anclados en evidencias, relaciones conceptuales y argumentativas con historial de revisión. Migración aditiva a SQLite v6 y exportación JSON. Ocho pruebas aisladas de SQLite del motor superadas; prueba HTTP añadida, suite integrada pendiente. No implica extracción automática ni validación científica de los contenidos.

V0.8: analítica del conocimiento con matriz término/año, cobertura de publicaciones, estados de revisión, coocurrencia y comparación de conceptos con evidencia, más detección literal de etiquetas y variantes con offsets y ambigüedad explícita. Filtros por proyecto/disciplina, vistas web y exportación JSON; sin IA y sin nueva migración. Seis pruebas nuevas y ocho de V0.7 superadas en fixtures SQLite y vistas aisladas; prueba HTTP/CLI integrada añadida y pendiente. No se ha podido clonar el repositorio en el entorno local por restricciones DNS.

V0.9: múltiples evidencias por afirmación, historial de incorporación y retirada, revalidación de afirmaciones y dependencias, recuento separado de publicaciones primarias/complementarias. Adaptador Ollama local opcional, JSON estructurado con IDs de fuentes comprobados, huella del modelo y de la entrada, sin inserción automática de resultados. Migración aditiva a v7. 23 pruebas específicas superadas con fixtures y HTTP simulado (14 anteriores y 9 nuevas); pendiente integración completa y modelo real.

Prioridad: validar el piloto con artículos reales y servicios locales, ampliar la revisión del código y comprobar los recorridos de interfaz aún no cubiertos. La regresión integrada y el recorrido principal en Chrome ya se ejecutaron en la consolidación descrita a continuación. Siguientes incrementos: edición/archivo trazable de proyectos y curación, filtros de búsqueda por colección, explorador gráfico conceptual y flujo de revisión/importación de propuestas; no procesar automáticamente el corpus hasta medir el modelo local. La extracción asistida de conceptos debe producir candidatos, nunca conocimiento validado automáticamente, y solo utilizar modelos locales opcionales. Ejecutar el piloto con GROBID y E5 reales, 50 artículos representativos y 30 consultas anotadas antes de declarar alcanzados los criterios científicos. Mantener el grafo interno como primer alcance, incorporar obras externas y desambiguación de autores tras validar los enlaces.

## Consolidación local — 6 de diciembre de 2026

Primera ejecución de la suite completa sobre el repositorio integrado V0.9 en este equipo. Entorno aislado `.venv`: Windows, Python 3.14.0, SQLite 3.50.4, pypdf 5.9.0 y defusedxml 0.7.1. Instalación editable correcta y `pip check` sin dependencias incompatibles. No se instalaron modelos ni servicios de pago.

| Comprobación | Resultado y alcance |
|---|---|
| Suite original | 70/70 pruebas superadas, incluidas las integraciones V0.7–0.9. |
| Suite ampliada | 74/74 pruebas superadas después de la corrección web. |
| Migraciones | Esquemas 0–7 reconstruidos en fixtures, comparados con el esquema actual completo; preservación de página y búsqueda, integridad SQLite y claves foráneas. Incluye apertura repetida. |
| Versión futura | Rechazo explícito sin modificar los bytes de la base. |
| Copia y restauración | Copia completa con conexiones cerradas; restauración en otra carpeta, comparación de todos los archivos y de proyectos, notas, consultas, afirmaciones, evidencias complementarias, revisiones e historial bibliográfico. PDF verificado por SHA-256; búsqueda e integridad comprobadas. |
| Navegador | Chrome 158: importar PDF → buscar → crear proyecto → guardar dos evidencias → crear concepto/afirmación → aceptar → adjuntar fuente → reabrir revisión → aceptar de nuevo → exportar JSON → consultar analítica. Sin modificar cabeceras desde el cliente. |
| Interfaz | Captura de analítica en escritorio y comprobación de conocimiento a 390 px de ancho. No constituye una auditoría completa de accesibilidad o de todos los tamaños. |

Fallo encontrado: la aplicación enviaba `Referrer-Policy: no-referrer`. En formularios HTML, Chrome enviaba `Origin: null` y la comprobación estricta del servidor devolvía 403 incluso al importar desde la propia biblioteca. Se cambió a `same-origin`, manteniendo el rechazo de orígenes nulos/externos y los tokens CSRF. El comportamiento está documentado en [MDN: efecto de Referrer-Policy sobre Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy#effect_on_the_origin_header). La corrección se verificó con formularios reales y se añadió cobertura HTTP para origen local, nulo y externo.

Las pruebas nuevas están en `tests/test_storage_lifecycle.py` y `tests/test_web.py`. Los registros locales están en `artifacts/baseline.log` y `artifacts/regression.log`; las capturas en `artifacts/knowledge-analytics-desktop.png` y `artifacts/knowledge-mobile.png`. Biblioteca sintética separada: `data/validation`. Artefactos, biblioteca y capturas del navegador quedan excluidos de Git.

Para repetir en PowerShell desde la raíz:

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\ak.exe --library data/validation web
```

Para una copia manual, detener primero el servidor y cualquier proceso que use la biblioteca, copiar **toda** su carpeta a un destino nuevo y restaurarla en otra carpeta nueva. Abrir la restauración mediante `ak --library RUTA_RESTAURADA`, comprobar documentos, búsqueda, evidencias y acceso a los originales. Copiar solo `library.sqlite3` no conserva los originales ni las extracciones TEI. La prueba automatizada valida este procedimiento con datos sintéticos, no la recuperación de una biblioteca privada real.

Al cerrar esta primera ronda seguían pendientes: revisión integral del resto del código, instalaciones con otras versiones de Python compatibles, otras plataformas/navegadores, visualización PDF completa, bibliotecas históricas reales, fallos de disco/interrupciones durante migraciones, rendimiento, corpus real, OCR y ejecución real de GROBID/E5/Ollama. La activación posterior se registra a continuación. Los objetivos de 50 artículos y 30 consultas siguen sin medirse. Esta consolidación no declara completada la V1.0.

## Activación de componentes y primer piloto real

El 6 de diciembre de 2026 se activaron los componentes opcionales en el equipo Windows de desarrollo y se inició el [piloto real](../evaluation/pilot/README.md). La validación científica y el cierre de V1.0 permanecen pendientes.

| Componente | Configuración comprobada |
|---|---|
| Aplicación | `http://127.0.0.1:8765`, biblioteca `data/pilot`; script de arranque `scripts/start-local.ps1`. |
| GROBID | `grobid/grobid:0.9.1-crf`, huella de imagen `sha256:223957791ac2bbe48609dcc58a689b16b60baeae13a8734ef440ae6bfb38f4cd`; API local en 8070. |
| Red GROBID | Contenedor `academic-knowledge-grobid` en red interna `academic-knowledge-local`, sin acceso exterior. `academic-knowledge-grobid-access` usa socat como puente al único destino GROBID y publica solo `127.0.0.1:8070`. Imagen socat `sha256:0e7fa20211dba39c1759e602901c4b0121a17ab626cdce7f2c001ad73a5f6771`. |
| E5 | `intfloat/multilingual-e5-small`, revisión `614241f622f53c4eeff9890bdc4f31cfecc418b3`, safetensors local, CPU, sin descargas durante la búsqueda; índice completo de 145 páginas. |
| Dependencias semánticas | sentence-transformers 5.7.0, transformers 5.26.0 y torch 2.15.0; `pip check` correcto. |
| Ollama | Versión 0.40.21 portable, instalada en `runtimes/ollama`; `OLLAMA_NO_CLOUD=1`, escucha en `127.0.0.1:11434`, modelos en `models/ollama`. |
| Qwen3 | GGUF oficial `Qwen/Qwen3-4B-GGUF`, revisión `bc640142c66e1fdd12af0bd68f40445458f3869b`; SHA-256 `7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5`. Registrado como `qwen3:4b` con CPU (`num_gpu=0`), cuatro hilos y contexto 8192. |
| Cortafuegos | Reglas activas `AcademicKnowledge-Ollama-Offline` y `AcademicKnowledge-OllamaRunner-Offline`, limitadas a los ejecutables de este proyecto. Bloquean destinos fuera de loopback; la API local sigue operativa. |

El registro oficial de Ollama no pudo descargar los pesos por fallos de conexión al almacenamiento de distribución. Se descargó el GGUF oficial de Hugging Face, se verificó contra su SHA-256 y se reutilizó mediante enlace físico en el almacén de Ollama para evitar duplicar 2,5 GB. El paquete Windows de Ollama también se verificó contra su lista oficial de huellas; se conservó el registro y se eliminó únicamente el ZIP de instalación ya extraído. Fuentes: [GROBID Docker](https://grobid.readthedocs.io/en/latest/Grobid-docker/), [E5](https://huggingface.co/intfloat/multilingual-e5-small), [Qwen3 GGUF](https://huggingface.co/Qwen/Qwen3-4B-GGUF), [Ollama Windows](https://docs.ollama.com/windows).

La GPU RTX 3060 se detectó, pero la generación falló con `CUDA error: device kernel image is invalid`. Se mantuvo el controlador instalado y se verificó la generación en CPU. No se ha validado aceleración GPU. GROBID utiliza un límite de 4 GB y dos CPU, la configuración con la que procesó los nueve documentos. Un ajuste posterior a 3 GB no superó la prueba de extracción y se descartó. Durante las comprobaciones también falló el motor WSL de Docker con `SIGBUS`; se reinició Docker Desktop y se recuperaron los contenedores del proyecto, conservando la biblioteca. Después se reextrajo donoso-2023 correctamente en 15,156 s (104.121 bytes de TEI), sin sustituir sus registros bibliográficos; resultado en `artifacts/grobid-recovery.json`. Los servicios no se configuraron como aplicación pública ni se modificaron las configuraciones de los contenedores de otros proyectos.

El primer flujo real de Ollama utilizó una evidencia de página 1 de donoso-2023 en un proyecto marcado como validación técnica. El adaptador devolvió cinco propuestas, conservó la procedencia y dejó el número de afirmaciones en cero antes y después. No se aceptaron afirmaciones automáticamente. La generación asistida y el enriquecimiento bibliográfico siguen siendo comandos CLI; su activación no incorpora esas acciones a los formularios web.

Para reiniciar en este equipo, abrir Docker Desktop y ejecutar `scripts/start-local.ps1` desde PowerShell. El script comprueba los componentes instalados, exige ambas reglas de salida activas de Ollama y su alcance, inicia los contenedores del proyecto, comprueba los servicios y abre la interfaz con E5 en segundo plano. Guarda PID, instante de arranque y registros en `artifacts/web-PUERTO.*`. `scripts/stop-local.ps1` detiene únicamente la interfaz registrada tras comprobar su identidad; los auxiliares permanecen activos. Con `start-local.ps1 -Foreground`, Ctrl+C detiene la interfaz. La configuración inicial del cortafuegos queda reproducida en `scripts/configure-local-firewall.ps1`, que requiere Administrador y no modifica otros programas.

La suite completa sigue pasando con las dependencias semánticas: 74/74. Los resultados sobre el corpus real son comprobaciones técnicas y exponen problemas de calidad bibliográfica, no acreditan precisión del 95 % ni relevancia del 90 %. El siguiente trabajo es curación bibliográfica trazable, revisión de controles de citas y juicios independientes de relevancia, además de ampliar el corpus.

Revisión posterior del arranque: GROBID y Ollama seguían activos, pero la interfaz había terminado con la sesión que la inició. Se cambió el arranque por defecto a un proceso independiente, con espera de disponibilidad y registros propios; se verificó HTTP 200 después de finalizar el lanzador y la biblioteca se abrió en Chrome. También se corrigió la comprobación incompleta del aislamiento: ahora exige las dos reglas en ActiveStore, los ejecutables correctos, perfiles activos y cobertura de destinos/puertos. Las pruebas con respuestas simuladas rechazaron un runner sin regla y una regla con destinos incompletos, sin modificar el cortafuegos real. Se comprobó el arranque/parada de una interfaz temporal en 8767 manteniendo 8765 operativa; la parada rechaza registros antiguos para evitar actuar sobre un PID reutilizado. Suite de regresión repetida: 74/74, registro privado `artifacts/review-regression.log`. Integridad SQLite correcta y sin errores de claves foráneas. Continúan pendientes los años de los nueve registros bibliográficos y la verificación de sus DOI y autores.

## Corrección bibliográfica desde el lector — 6 de diciembre de 2026

Se incorpora el formulario web sobre el motor de corrección versionada existente: selección explícita de campos, responsable, justificación, control de versión activa e historial de títulos/años y motivos. No modifica los PDF ni elimina las extracciones anteriores. La autoría se introduce como nombre y apellidos separados; solo se escriben los campos marcados. Requiere extracción bibliográfica previa y no incorpora validación automática de metadatos.

Verificación: 84/84 pruebas de la suite completa superadas, incluidas tres integraciones HTTP nuevas con SQLite real para corrección parcial, autoría/DOI, borrado explícito, conservación de originales, historial, escape HTML, CSRF, datos inválidos y versiones obsoletas. En Chrome se comprobó lector → formulario → cambio de año → nueva versión con justificación e historial, con biblioteca sintética separada en `artifacts/metadata-browser-validation`. Esta comprobación no corrige ni valida los artículos de `data/pilot`. El proceso web ya iniciado necesita reiniciarse para cargar la funcionalidad nueva.

## Curación bibliográfica versionada

El 6 de diciembre de 2026 se añadió curación explícita de título, autores, año, DOI y revista mediante `metadata-correct` y el editor del lector (`/metadata`). Cada corrección genera un TEI derivado con procedencia `supplied_tei`, responsable declarado, justificación, cambios, versión previa y SHA-256 del TEI de origen. Se conserva el registro anterior íntegro. El parser pasa a `tei/2` para reconocer la procedencia; el esquema SQLite continúa en v7. Las declaraciones de responsable no equivalen a identidad autenticada ni revisión científica.

La operación exige la versión activa esperada y vuelve a comprobarla dentro de la transacción de escritura; rechaza formularios o parches obsoletos. Los cambios de versión invalidan las revisiones bibliográficas dependientes. Biblioteca, búsqueda textual, semántica e híbrida muestran el título bibliográfico activo, sin cambiar el PDF, sus textos ni los vectores.

Se aplicaron nueve correcciones asistidas al piloto después de una copia completa: nueve años presentes y ocho DOI, con originales y referencias conservados. Se dejó explícita la revisión humana pendiente y la discrepancia Yeni/Yeny. Dos de tres controles positivos evaluables se detectan por DOI; Donoso→Costa/Cardoso requiere revisión por apellidos discrepantes. No se aceptaron enlaces ni afirmaciones automáticamente. Detalles y fuentes en el [registro del piloto](../evaluation/pilot/README.md#curación-asistida-del-6-de-diciembre-de-2026).

Verificación final integrada: 88/88 pruebas superadas, incluidas correcciones y borrados explícitos, conservación de originales/referencias, carrera entre preparación y escritura, rechazo de procedencia de otro PDF, invalidación de revisiones, títulos semánticos sin reindexar, protección CSRF, campos seleccionados, historial y escape de HTML. También se comprobó en Chrome la biblioteca corregida, el lector de Martínez (cuatro autoras y 2021), su editor con ambas versiones y la búsqueda híbrida con cobertura 145/145. No se modificaron datos del piloto mediante la prueba visual del formulario. Registro privado de regresión: `artifacts/curation-regression.log`; huellas de los archivos probados en `artifacts/curation-tested-files.json`, sin cambios durante la ejecución.

Siguiente prioridad: revisión humana de los metadatos y del tercer control, completar los cuatro PDF pendientes y preparar juicios independientes para evaluar relevancia. Los objetivos de V1.0 siguen pendientes; la completitud de campos después de curación no mide la precisión del extractor original.

## Facilidad de uso del lector — 6 de diciembre de 2026

Se añade búsqueda directa desde Biblioteca, salto a página física, texto de lectura más amplio, enlace para saltar al contenido con teclado y selección asistida de fragmentos. El guardado desde el lector devuelve al mismo documento y página con confirmación; conserva el proyecto al navegar. Al existir un único proyecto se selecciona sin un paso adicional. Los errores de coincidencia, duplicado o cambio de página conservan cita, interpretación y etiqueta; los mensajes explican cómo continuar. El guardado de evidencia incorpora el artículo a la colección, sin exigir añadirlo antes. El proyecto se mantiene al abrir artículos desde su colección. No cambia el esquema ni se añaden dependencias.

Un script local fijo, servido como JavaScript y autorizado por `script-src 'self'`, prepara la cita y sincroniza los selectores de proyecto; las fuentes siguen escapándose y se conservan los controles de origen y CSRF. La lectura y la captura manual no requieren JavaScript. La selección pertenece al texto extraído de la página, no al visor PDF externo. Las citas repetidas requieren ampliar contexto; los borradores se conservan en la respuesta del formulario, no se guardan automáticamente entre sesiones.

Verificación: 88/88 pruebas de regresión superadas, incluidas tres nuevas integraciones HTTP del recorrido con SQLite real. En Chrome se comprobó selección → preparación → guardado → confirmación → página siguiente con el mismo proyecto y se verificó la evidencia en SQLite. Biblioteca sintética separada: `artifacts/reader-usability-validation`; registro de pruebas: `artifacts/usability-regression.log`. Sin errores de consola en el recorrido. La revisión a 390 px detectó desbordamiento de un identificador largo y motivó su ajuste de línea; no constituye una auditoría completa de accesibilidad. La biblioteca piloto no recibe las evidencias de estas pruebas.

## Ampliación local del corpus a 50 artículos

Se completó la ampliación de nueve a 50 PDF, seleccionando 41 trabajos adicionales de sociología del deporte en Frontiers, Movimento y Revista Española de Sociología. El catálogo combinado contiene 54 candidatos: los cuatro pendientes iniciales se conservan como tales. Esta selección intencional permite ampliar el piloto; no acredita representatividad disciplinar.

Resultado: 723 páginas físicas procesadas (722 con texto y una realmente en blanco), 50 bibliografías GROBID activas, 2.576 referencias, 3.400 menciones y 3.401 fragmentos E5. El lote nuevo se procesó sin errores en 362,544 s, excluidas descarga y curación. Se conservaron los nueve documentos iniciales, versiones activas, textos y vectores; integridad y claves foráneas correctas. Las correcciones asistidas dejan 50 años y 49 DOI, con revisión humana pendiente. Tres PDF tienen cifras mal extraídas como nombres de glifos: hay que contrastarlas con el original.

Se fijaron 30 consultas de localización de artículos conocidos antes de ejecutar rankings: objetivo presente entre los diez primeros en 21/30 búsquedas textuales y 29/30 semánticas e híbridas. No son juicios independientes de relevancia ni permiten declarar cumplido el objetivo científico del 90 %. No se aceptaron enlaces ni afirmaciones automáticamente.

Regresión integrada: 101/101 pruebas, con huellas de fuentes estables durante la ejecución. Los scripts de adquisición, procesamiento reanudable, curación inicial y evaluación quedan en `evaluation/pilot`; documentos y registros privados permanecen excluidos de Git. Detalles, límites y repetición en el [estado del corpus](../evaluation/pilot/README.md). Próximo requisito para V1.0: revisión humana de metadatos y controles, resolver incidencias de extracción y evaluar 30 consultas con juicios independientes.

## Rediseño de la aplicación — 7 de diciembre de 2026

V0.10 reorganiza la interfaz alrededor de Biblioteca, Proyectos, Conceptos y Análisis, con búsqueda global y configuración secundaria. Se sustituyen las páginas extensas por vistas específicas: lectura con panel de trabajo, referencias paginadas de 20 en 20 y datos/historial aparte; proyectos con artículos, fragmentos, notas y afirmaciones; conceptos con lista y ficha; análisis con estados vacíos orientados a una siguiente acción. La biblioteca muestra los artículos antes de formularios y estadísticas. Los selectores utilizan metadatos bibliográficos vigentes.

La edición bibliográfica ofrece filas de autores y detección de campos modificados, conserva el control de versión y permite consultar el historial por separado. Los proyectos se pueden editar, archivar y restaurar mediante eventos, con revisión esperada y protección frente a escrituras sobre proyectos archivados. Las fuentes y revisiones anteriores se conservan. Los borradores de formularios se recuperan en la misma pestaña durante hasta ocho horas; la sesión del navegador no sustituye una copia de seguridad. Las búsquedas guardadas conservan filtros y ámbito original, diferenciando biblioteca completa y colección del proyecto. Guardar de nuevo la misma consulta/modo actualiza sus filtros.

Configuración concentra servicios locales y ayuda. La extracción bibliográfica desde un artículo es explícita y rechaza sustituir una extracción activa; la actualización del índice procesa los resultados del generador y comunica fallos parciales. Los activos se sirven localmente, con `script-src 'self'`, escape HTML, protección de origen y CSRF. La navegación móvil se recoge en un menú. La captura manual y los formularios principales siguen siendo utilizables sin JavaScript.

Esquema actual v9, compatible con el incremento de flujos de investigación desarrollado en el mismo repositorio. La migración reconstruye y comprueba las versiones 0–9; edición y archivo usan el historial introducido en v8. Antes de activar la revisión final se guardó una copia completa de la biblioteca detenida en `artifacts/backups/pilot-before-redesign-20261206-230202` (fecha UTC), con sus 51 archivos comparados byte a byte e integridad SQLite comprobada. El registro privado está en `artifacts/redesign-backup.json`.

Validación del rediseño: 108 pruebas completas superadas. Incluye vistas separadas, paginación de referencias, filtros antes de recuperar resultados, ámbito de consultas guardadas, archivo/restauración con historial, revisión obsoleta, bloqueo de modificaciones sobre proyectos archivados, copia/restauración con eventos, extracción explícita y errores de indexación. Registros privados: `artifacts/redesign-regression.log`.

En una sesión independiente de Chrome se verificó con datos sintéticos: biblioteca → lectura → selección → guardado → página siguiente conservando proyecto → consulta del fragmento; edición de autores y año mediante formulario real; recuperación de una nota sin guardar y limpieza del borrador completado; navegación móvil y siete vistas a 390 px sin desbordamiento horizontal. Sin excepciones de JavaScript. Capturas y registro privado: `artifacts/redesign-*.png` y `artifacts/redesign-browser-report.json`. Estas pruebas no validan científicamente el contenido ni constituyen una auditoría completa de accesibilidad.

## Recorridos de investigación y extracción — 7 de diciembre de 2026

Se incorporan tres mejoras para preparar V1.0, sin declarar cerrada la validación científica:

- Calidad de extracción desde Configuración y avisos en el lector: detección de páginas sin texto, caracteres ilegibles y glifos numéricos; vista previa y corrección con versión esperada, responsable y justificación. Se conservan ambos textos y el PDF. Los cambios invalidan vectores y evidencias dependientes, sin alterar sus citas ni offsets.
- Búsqueda en una colección de proyecto, con año, autor y revista. El conjunto permitido se aplica antes de limitar y ordenar resultados en los tres modos. Una colección vacía devuelve cero resultados; los filtros y el ámbito se conservan al guardar consultas.
- Generación local desde Proyecto → Propuestas de IA. Bandeja persistente con edición, descarte, incorporación como candidata y exportación JSON. Se conserva informe original, fuentes, huellas y decisiones. La incorporación es transaccional, bloquea fuentes obsoletas y formularios antiguos y no crea aceptación científica.

Migración aditiva a SQLite v9, comprobada desde todas las versiones 0–9 y con rechazo de versiones futuras. Antes de actualizar el piloto se guardó una copia completa en `artifacts/backups/pilot-before-v1-workflows-20261207-000026-089716`. Se repararon 30 páginas de tres PDF; cinco necesitaron una revisión adicional para marcadores pegados a palabras. Los originales y bibliografías se compararon con la copia; ninguna evidencia existente resultó afectada. Índice actual: 723/723 páginas y 3.390 fragmentos. No quedan nombres de glifos numéricos en los textos actuales. La única señal restante corresponde a una página previamente comprobada en blanco. La corrección no acredita revisión humana ni instala OCR.

Verificación: 108/108 pruebas de regresión; código estable durante la ejecución. En Chrome, sobre biblioteca sintética separada, Qwen3 real generó cinco propuestas; se comprobó edición, incorporación candidata, descarte, exportación y bloqueo tras cambiar la fuente. Cero aceptaciones científicas. En el piloto se comprobó la biblioteca de 50 artículos y que la búsqueda híbrida de proyecto devuelve solo artículos de su colección. Registros privados en `artifacts/v1-workflows/`: `regression.log`, `tested-files.json`, `pilot-update-initial.json`, `pilot-update.json` y `browser-validation.json`.

Los diagnósticos de recuperación anteriores a reparar el texto quedan como mediciones históricas. Sus etiquetas congeladas no se actualizan silenciosamente. Siguen pendientes la evaluación independiente, la calidad de tablas y orden de lectura, OCR para futuros documentos que lo necesiten y los controles bibliográficos humanos. La generación web es síncrona y requiere Ollama aislado explícitamente configurado; no incorpora ejecución de trabajos en segundo plano.

## Informe de investigación por proyecto — 7 de diciembre de 2026

Se añade Proyecto → Informe con una presentación editorial sobria, índice navegable, secciones numeradas y versiones para pantalla, móvil e impresión A4. El contenido organiza pregunta y alcance, conceptos usados, afirmaciones revisadas, pendientes, evidencias con interpretación separada, bibliografía, notas, búsquedas y descartes. Los enlaces E/R identifican fragmentos, publicaciones y páginas físicas; distinguen soporte primario y complementario. Las fuentes y revisiones obsoletas mantienen su estado. Las propuestas generadas pero no incorporadas se cuentan aparte, sin presentar su texto como una afirmación.

El informe utiliza una copia SQLite consistente en memoria y de solo lectura. Conserva metadatos bibliográficos activos, versiones y los historiales del proyecto; limita conceptos y afirmaciones a los usados en ese proyecto. No escribe en la biblioteca, no cambia el esquema v9 y no llama a modelos ni servicios externos. La exportación HTML es autónoma, sin scripts ni enlaces que requieran el servidor local; conserva referencias internas y DOI cuando existen. La vista de aplicación permite imprimir o guardar PDF; el JSON conserva la trazabilidad completa y una huella de contenido para distinguir instantáneas. No se genera una conclusión científica automática.

Regresión final: **123/123 pruebas superadas**, con código y configuración estables durante la ejecución. Se comprueban alcance, metadatos corregidos, fuentes complementarias, revisiones y dependencias obsoletas, contenido no incorporado de IA, proyecto vacío/archivado, lectura sin escrituras, consistencia ante una escritura externa entre lecturas, escape HTML, descargas y cabeceras HTTP. La revisión visual en Chrome utiliza una biblioteca sintética separada con estados de ejemplo, en escritorio y a 390 px, y un PDF de cinco páginas. Se descargaron HTML/JSON y se abrió el HTML sin conexión, sin peticiones HTTP ni enlaces que requieran el servidor local. En la aplicación real se comprobó Proyecto → Informe y su exportación JSON. Registros y ejemplos privados en `artifacts/report-preview/`; los artículos y afirmaciones reales no se usan como material de prueba visual.

## Mapa de conceptos y argumentos — 7 de diciembre de 2026

Se incorpora una vista de relaciones explícitas desde Conceptos, Proyectos y Análisis. Permite seleccionar ámbito, concepto central y mapa conceptual o argumentativo. La vista revisada es la predeterminada; las pendientes y las fuentes/dependencias obsoletas se incluyen únicamente al activar su filtro. Se distinguen por etiqueta y trazo. Los descartes y los extremos argumentativos descartados no forman parte del mapa. No se crean enlaces por similitud, coincidencia de palabras o coocurrencia.

La navegación conserva el contexto y abre una ficha con justificación, estado, atribución declarada, nota de revisión, evidencia primaria y complementarias, título bibliográfico activo y página de origen. El mapa de un concepto muestra conexiones inmediatas; el argumentativo muestra afirmaciones y los vínculos registrados entre ellas. Los conceptos son vocabulario, no afirmaciones con aceptación científica propia. El tamaño y la posición de los nodos son decisiones de presentación.

SVG local navegable, desplazamiento y zoom con controles y teclado, y una lista equivalente. En móvil la lista se presenta en tarjetas. El dibujo se limita a 13 nodos y 30 relaciones, con cobertura visible; la lista conserva todas las relaciones, paginadas de 20 en 20, y el JSON no aplica el límite del dibujo. El SVG descargado es una imagen autónoma con leyenda y sin scripts ni enlaces que requieran el servidor. Un mapa sin relaciones muestra un estado vacío útil, sin fabricar conexiones.

Lectura de una instantánea SQLite consistente, compartida con el informe mediante un adaptador de solo lectura; no hay migración nueva ni llamadas a modelos. Regresión integrada: **132/132 pruebas superadas**, con código estable durante la ejecución. Pruebas sobre revisiones, fuentes y dependencias modificadas, descarte de extremos, ámbito de proyecto, vecindad de un salto, texto HTML escapado, fuentes complementarias, metadatos activos, paginación, límites del SVG y exportación. En Chrome se comprobaron zoom, desplazamiento y restablecimiento por teclado, navegación de conceptos y afirmaciones, apertura de fuentes, tarjetas móviles a 390 px sin desbordamiento y descargas SVG/JSON. La revisión visual usa una copia sintética separada; el corpus real conserva sus registros y estados de revisión. Registros y capturas privados en `artifacts/map-preview/`.

## Riesgos y límites

Privacidad y derechos: conservar permisos de acceso, no redistribuir PDFs sin autorización, mantener el corpus fuera de GitHub. No subir datos sensibles a modelos de terceros. Los PDF no fiables requieren aislamiento del proceso y límites de memoria/tiempo antes de ofrecer importación pública. Las copias de seguridad necesitan incluir originales y base, con prueba de restauración. Los resultados generados deben tener procedencia y estado independiente de revisión. No desplegar servicios de pago ni lanzar flujos de CI facturables sin control del presupuesto.
