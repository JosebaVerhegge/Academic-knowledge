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

Prioridad: ejecutar las pruebas integradas de V0.7–0.9 y comprobar el navegador antes de declarar estabilizada la aplicación. Siguientes incrementos: edición/archivo trazable de proyectos y curación, filtros de búsqueda por colección, explorador gráfico conceptual y flujo de revisión/importación de propuestas; no procesar automáticamente el corpus hasta medir el modelo local. La extracción asistida de conceptos debe producir candidatos, nunca conocimiento validado automáticamente, y solo utilizar modelos locales opcionales. Ejecutar el piloto con GROBID y E5 reales, 50 artículos representativos y 30 consultas anotadas antes de declarar alcanzados los criterios científicos. Mantener el grafo interno como primer alcance, incorporar obras externas y desambiguación de autores tras validar los enlaces.

## Riesgos y límites

Privacidad y derechos: conservar permisos de acceso, no redistribuir PDFs sin autorización, mantener el corpus fuera de GitHub. No subir datos sensibles a modelos de terceros. Los PDF no fiables requieren aislamiento del proceso y límites de memoria/tiempo antes de ofrecer importación pública. Las copias de seguridad necesitan incluir originales y base, con prueba de restauración. Los resultados generados deben tener procedencia y estado independiente de revisión. No desplegar servicios de pago ni lanzar flujos de CI facturables sin control del presupuesto.
