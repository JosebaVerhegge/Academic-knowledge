# Plan director

## Principios acordados

- Corpus privado propio. La primera disciplina es sociología del deporte, no una restricción del motor.
- Procesar previamente, conservar resultados y añadir documentos de forma incremental.
- Cero APIs de pago obligatorias; las herramientas esenciales funcionan sin IA generativa. Hardware, electricidad y eventual alojamiento no son necesariamente gratuitos.
- Referencia a fragmentos originales verificables; diferenciar extracción, inferencia y validación humana.
- No convertir similitud semántica en evidencia, contradicción o influencia demostrada.
- Entregables funcionales en cada fase; avanzar solo tras verificar calidad.

## Producto

Cinco módulos: Biblioteca, Buscar, Explorar, Analizar e Investigar. El núcleo universal contiene documentos, autores, citas, conceptos, afirmaciones, estudios, evidencias, relaciones y proyectos. Las configuraciones disciplinares versionadas contienen vocabulario, metodologías, reglas de extracción y evaluación. Cada documento puede pertenecer a varios dominios y cada concepto puede tener definiciones no equivalentes.

## Arquitectura

V0.1–0.3: Python CLI, pypdf, SQLite/FTS5, originales locales por SHA-256, bibliografía TEI versionada e índice vectorial exacto opcional. El almacenamiento está separado de la importación y de la interfaz. Es una decisión de viabilidad, no la selección definitiva de base de datos. No hay servidor ni dependencia de cloud.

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

Queda pendiente el corpus real, su volumen/idiomas y la capacidad del ordenador. Prioridad de validación: instalación y ejecución de GROBID y E5 reales, 50 artículos representativos y 30 consultas anotadas; medir calidad, latencia, memoria y cobertura. Siguiente incremento de software: revisión humana versionada de referencias, grafo bibliométrico conservador, métricas de citas y exportación. El grafo bibliográfico utilizará solo relaciones cuyo estado y procedencia puedan consultarse; los casos ambiguos no se promoverán automáticamente.

## Riesgos y límites

Privacidad y derechos: conservar permisos de acceso, no redistribuir PDFs sin autorización, mantener el corpus fuera de GitHub. No subir datos sensibles a modelos de terceros. Los PDF no fiables requieren aislamiento del proceso y límites de memoria/tiempo antes de ofrecer importación pública. Las copias de seguridad necesitan incluir originales y base, con prueba de restauración. Los resultados generados deben tener procedencia y estado independiente de revisión. No desplegar servicios de pago ni lanzar flujos de CI facturables sin control del presupuesto.
