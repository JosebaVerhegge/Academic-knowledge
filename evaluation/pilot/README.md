# Corpus piloto — sociología del deporte

El [catálogo inicial](sports_sociology.json) contiene 13 publicaciones y cuatro enlaces de citación esperados comprobados en bibliografías de las revistas. La [ampliación](expansion.json) añade 41 publicaciones: **54 seleccionadas y 50 disponibles en local**. Es una selección intencional multilingüe, no una revisión sistemática ni una muestra representativa de toda la disciplina. Los enlaces esperados no son resultados del motor.

## Estado actual de la ampliación

Se incorporaron 25 artículos de Frontiers in Sports and Active Living, diez de Movimento y seis de Revista Española de Sociología, sobre sociología del deporte, género, inclusión, identidad, políticas y prácticas deportivas. Se excluyeron editoriales, correcciones y trabajos centrados exclusivamente en rendimiento o clínica. El catálogo conserva DOI, fuente oficial, idioma declarado, motivo de selección y enlaces de licencia cuando están disponibles; no autoriza redistribuir los PDF.

| Comprobación | Resultado observado |
|---|---|
| Corpus | 50 PDF distintos por SHA-256: los nueve iniciales y 41 nuevos. Los cuatro pendientes del catálogo inicial siguen pendientes. |
| Texto | 723 páginas físicas; 722 con texto y una realmente en blanco (página 16 de `10-22325-fes-res-2019-09`). |
| GROBID | 50/50 extracciones activas, 2.576 referencias y 3.400 menciones. Sin consolidación externa. |
| E5 | 723/723 páginas procesadas y 3.390 fragmentos con vectores después de corregir las cifras; la página en blanco no genera fragmentos. |
| Procesamiento de la ampliación | Importación, GROBID e índice de los 41 nuevos: 362,544 s, sin errores registrados. No incluye descargas ni curación posterior. |
| Metadatos asistidos | 50 años y 49 DOI presentes; Ramírez continúa sin DOI localizado. Revisión humana pendiente; completitud no equivale a precisión del extractor. |
| Preservación | Los nueve documentos iniciales, sus textos, versiones bibliográficas activas y vectores coinciden con la copia anterior a la ampliación. Integridad SQLite correcta y sin errores de claves foráneas. |
| Regresión | 123/123 pruebas superadas, incluidos recorridos e informes; fuentes sin cambios durante la ejecución. Registro actual en `artifacts/report-preview/regression.log`. |

La descarga cotejó mecánicamente título y DOI en 32 artículos, y título en otros nueve, que requieren confirmar su identidad manualmente. El enriquecimiento editorial crea versiones nuevas, mantiene originales y no sustituye una corrección ya existente al reejecutarse. Las búsquedas de apellidos y fechas en primeras páginas ayudan al contraste; no certifican autorías ni metadatos.

Se cotejaron dos discrepancias de Movimento con el volumen impreso: `10.22456/1982-8918.10496` corresponde a 2010 (Crossref indica 2009), y `10.22456/1982-8918.48257` a 2014 (Crossref indica 2015). En este último se conserva el título del PDF: «A sociologia pública no âmbito da produção e intervenção em esporte e lazer no Brasil».

**Corrección de cifras, 7 de diciembre de 2026:** se repararon los nombres explícitos de glifos numéricos de los tres PDF Frontiers con DOI terminados en `2022.978612`, `2022.920806` y `2022.916070`. Se modificaron 30 páginas, con 35 revisiones conservadas (cinco páginas necesitaron completar marcadores pegados a palabras), sin cambiar PDF, bibliografía ni evidencias. Los textos anteriores están en el historial; se reconstruyeron los vectores afectados y no quedan nombres `.tnum` en las páginas actuales. Responsable declarado: Codex, revisión humana pendiente. Tener texto no demuestra que tablas, cifras u orden de lectura sean correctos; la página física 16 ya comprobada en blanco sigue apareciendo como señal de página sin texto.

### Diagnóstico de recuperación

Los resultados de esta sección corresponden al corpus **anterior a la corrección de cifras**. Se conservan las etiquetas y resultados congelados originales. El ejecutor rechaza repetir la evaluación si las huellas de las páginas han cambiado; para una nueva medición hay que preparar otra versión del protocolo y las etiquetas, sin sobrescribir las anteriores. No se presentan estas cifras como un ranking medido después de la reparación.

Las [30 consultas](expansion_queries.json), en español, inglés y portugués, se fijaron a partir de títulos y resúmenes iniciales antes de ejecutar los rankings. Cada una tiene como objetivo la primera página física de un artículo conocido. Se conservan las huellas de etiquetas y páginas. **Son pruebas de localización de artículos conocidos, no juicios independientes de relevancia científica ni criterios de aceptación de V1.0.**

| Modo | Objetivo encontrado entre los diez primeros | MRR@10 | Mediana por consulta con modelo cargado |
|---|---:|---:|---:|
| Textual | 21/30 (70 %) | 0,589 | 0,0033 s |
| Semántico | 29/30 (96,7 %) | 0,779 | 0,1523 s |
| Híbrido | 29/30 (96,7 %) | 0,810 | 0,1579 s |

El conjunto privado de resultados agrupados está preparado para revisión humana. Quedan pendientes 30 consultas con juicios independientes de investigadores, evaluar precisión de metadatos y referencias, y resolver los controles de citas. No se aceptaron enlaces ni afirmaciones automáticamente.

### Repetición y registros

Detener primero la interfaz con `scripts/stop-local.ps1` y mantener un único proceso escritor. Con GROBID local y E5 ya instalados:

```powershell
.\.venv\Scripts\python.exe evaluation/pilot/acquire.py evaluation/pilot/expansion.json
.\.venv\Scripts\python.exe evaluation/pilot/process_expansion.py --stage all
.\.venv\Scripts\python.exe evaluation/pilot/curate_expansion.py
.\scripts\start-local.ps1
```

La adquisición comprueba huella del catálogo, PDF completo, identidad y duplicados; conserva archivos existentes y manifiesto de procedencia. El procesamiento crea una copia completa antes de importar y reanuda sin sustituir bibliografía activa. La curación inicial requiere revisar las propuestas editoriales y conserva cualquier corrección anterior. No usar estos pasos para sobrescribir decisiones humanas. Los ajustes por fuentes primarias quedan en su historial versionado.

La evaluación se repite con `python evaluation/pilot/evaluate_expansion.py` cuando existen las etiquetas privadas congeladas y su protocolo; los catálogos públicos no contienen textos ni los juicios privados. En una instalación nueva hay que preparar y fijar etiquetas antes de evaluar.

Registros privados en `artifacts/corpus-expansion/`: `acquisition.json`, `processing-all.json`, `registry-curation.json`, `source-specific-corrections.json`, `title-encoding-correction.json`, `extraction-quality-issues.json`, `query-protocol.json`, `known-item-results.json`, `final-audit.json`, `regression.log` y `tested-files.json`. Etiquetas y resultados para revisión en `evaluation/private/`. Copia previa: `artifacts/backups/pilot-before-expansion-20261206-232826`. PDF, bibliotecas y artefactos quedan fuera de Git.

## Registro histórico: piloto inicial de nueve artículos

Actualización del 6 de diciembre de 2026: nueve PDF reales disponibles e importados en `data/pilot`. Se conservan fuera de Git en `corpus/pilot`; no se publican los originales ni sus textos. Algunas licencias son no comerciales o sin derivados: verificar las condiciones específicas antes de reutilizar o redistribuir.

| Comprobación técnica | Resultado observado |
|---|---|
| Documentos importados | 9 de los 13 seleccionados; ninguna duplicación exacta en esta importación. |
| Extracción textual | 145 de 145 páginas con texto no vacío; no demuestra corrección de todo el texto, tablas u orden de lectura. |
| GROBID real | 9/9 documentos procesados con 0.9.1 CRF, sin consolidación externa; 477 referencias y 637 menciones de citas extraídas. |
| Metadatos de GROBID antes de curación | Ninguno de los nueve registros tenía año; cuatro tenían algún DOI. Se observaron títulos incorrectos, bilingües concatenados, autores separados incorrectamente y un DOI truncado. Estas extracciones originales se conservan. |
| E5 real | multilingual-e5-small, 145/145 páginas indexadas; siete consultas del catálogo ejecutadas en modo textual, semántico e híbrido (21 ejecuciones). |
| Latencia de búsqueda | Mediana de siete ejecuciones: 0,006 s textual, 0,066 s semántica y 0,073 s híbrida, con modelo cargado. Carga inicial observada: 57,232 s. No es un benchmark de escala. |
| Ollama real | Qwen3 4B Q4_K_M en CPU, cinco propuestas en 54,639 s a partir de un fragmento real. Cero afirmaciones insertadas; propuestas pendientes de revisión. |

Los siete textos de consulta se usaron como pruebas técnicas; no se crearon juicios de relevancia a partir del ranking. **No se ha medido Hit@10, precisión de metadatos ni precisión de referencias**. Tampoco se han revisado los cuatro controles positivos en este corpus parcial. Los objetivos de 50 artículos y 30 consultas independientes siguen pendientes.

Artículos presentes: ramirez-2011, piedra-2019, moscoso-piedra-2019, donoso-2023, flores-amaru-2022, martinez-2021, santana-2019, costa-2015 y damanik-2025. Pendientes: soria-2021 y stendardi-2022 (acceso a PDF sin resolver), donoso-2021 (el repositorio devuelve HTML en vez del PDF) y ramalho-2025 (enlace de descarga devuelve 404). El estado `selected_not_imported` del catálogo describe su selección inicial; el estado de ejecución se registra aquí y en la biblioteca, sin usar el catálogo como salida del motor.

Registros privados de ejecución: `artifacts/pilot-import.json`, `artifacts/pilot-grobid.log`, `artifacts/pilot-bibliography.json`, `artifacts/pilot-links.json`, `artifacts/pilot-search.json` y `artifacts/pilot-proposals.json`. Contienen identificadores o fragmentos del corpus y no deben subirse a GitHub.

## Curación asistida del 6 de diciembre de 2026

Se creó una copia completa en `artifacts/backups/pilot-before-curation-20261206-230830` y nueve versiones bibliográficas derivadas (runs 10–18). Se cotejaron títulos, autoría y años con el texto extraído de las primeras páginas; los DOI se contrastaron con registros públicos de Crossref o la ficha editorial. Responsable declarado: **Codex (asistente; revisión humana pendiente)**. No se marcaron citas ni afirmaciones como aceptadas por un investigador.

| Resultado actual | Alcance |
|---|---|
| Años | 9/9 presentes; se usa el año del volumen impreso, no una fecha de recepción ni la publicación anticipada en línea. Donoso: volumen 2023, publicación en línea 2022; Martínez: volumen 2021, recepción/aceptación 2020. |
| DOI | 8/9 presentes; Ramírez queda sin DOI localizado, no se inventa uno. Se corrigió el DOI truncado de Damanik. |
| Títulos y autorías | Se corrigieron concatenaciones bilingües, títulos de plantilla, divisiones incorrectas de autores y afiliaciones tratadas como personas. |
| Preservación | Las nueve extracciones anteriores, 477 referencias y 637 menciones activas se conservan. Los textos de página y vectores se compararon antes/después y son idénticos. |
| Controles positivos | Dos detectados de los tres evaluables: Donoso→Flores y Donoso→Martínez, como coincidencias DOI sin revisión humana. Stendardi→Santana sigue sin poder evaluarse por faltar el PDF de origen. |

Donoso→Costa/Cardoso no se enlaza automáticamente: título y año coinciden, pero la referencia impresa usa Costa/Viera/Silva y la publicación de destino Cardoso/Vieira Sampaio/dos Santos. El filtro conservador rechaza el candidato al no compartir apellidos normalizados. La URL de la referencia apunta al mismo registro de revista 46404; queda para revisión humana, no se modifica la referencia para forzar una coincidencia. El resultado de estos tres controles no mide precisión ni exhaustividad global.

Otra discrepancia pendiente: el PDF de Flores–Amaru escribe **Yeni**, mientras la [ficha editorial](https://www.revistaretos.org/index.php/retos/article/view/89798) escribe **Yeny**. Se conserva la forma del PDF y se registra la diferencia en la nota de corrección. La [ficha de Martínez](https://www.revistaretos.org/index.php/retos/article/view/77883) permite contrastar sus cuatro autoras y DOI. Los registros de Crossref se guardan en `artifacts/curation-sources`; no se importaron ciegamente sus autorías (el de Santana incluía la universidad como autor).

Auditoría privada: `artifacts/pilot-curation.json`, `artifacts/curate-pilot.py` y `artifacts/pilot-citation-controls-after-curation.json`. Los datos corregidos sirven para trabajar con el piloto, pero no constituyen una evaluación independiente de precisión del extractor.

## Protocolo local

1. Abrir la fuente oficial de cada artículo, descargar el PDF permitido en una carpeta privada corpus/pilot/ y nombrarlo con el id del catálogo. Para el artículo de boxeo, usar una sola versión. Verificar correspondencia de título, edición y DOI antes de importar.
2. Crear una biblioteca de prueba aislada: `ak --library data/pilot init`, luego `ak --library data/pilot import corpus/pilot`. Guardar los resultados, anotar PDF sin texto y verificar páginas y metadatos contra el original.
3. Ejecutar `ak --library data/pilot enrich-pending` con GROBID local. Verificar autores, DOI, fechas y referencias. Para cada enlace esperado, buscar los identificadores de los dos documentos y comprobar si links lo identifica. Clasificar extracción fallida, enlace incorrecto, candidato, enlace DOI y revisión humana; nunca rellenar los resultados automáticamente desde este catálogo.
4. Revisar los cuatro enlaces esperados a partir de los PDF originales. Registrar la decisión con review-reference. Exportar `ak --library data/pilot graph` y `ak --library data/pilot graph --include-doi` y comparar.
5. Etiquetar páginas pertinentes para las consultas en español, inglés y portugués, sin utilizar resultados del buscador como único criterio. Ejecutar evaluate para los modos text, semantic e hybrid con los mismos juicios. Reportar denominadores, tiempos, cobertura y errores.
6. Ampliar a 50 artículos y 30 consultas antes de considerar validadas las fases de viabilidad y búsqueda. Los dos artículos de Donoso y coautores tienen temáticas y muestras potencialmente relacionadas: no asumir independencia de evidencias sin revisar el diseño original.

Las consultas del catálogo son propuestas, no juicios de relevancia. Los enlaces esperados constituyen controles positivos parciales, no una evaluación exhaustiva de precisión/recall. No generar métricas científicas a partir de esta selección bibliográfica sin ejecutar el protocolo.
