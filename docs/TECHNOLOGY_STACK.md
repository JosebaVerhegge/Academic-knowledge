# Estrategia tecnológica de Academic Knowledge para el Observatorio

**15 de diciembre de 2026 · Decisiones de diseño y tecnologías candidatas para el piloto.**

## Alcance y punto de partida

El primer entregable técnico será conciliar un lote pequeño de catálogo y PDF, auditar las coincidencias y recorrer una respuesta sobre educación antidopaje hasta la página original. Al repetir la consulta con otro periodo deben cambiar de forma verificable la selección y la cobertura. Los criterios científicos y el alcance del piloto se recogen en el [documento de dirección](OBSERVATORIO.md).

La aplicación seguirá usando Python, SQLite, FTS5, la búsqueda híbrida existente y el sistema de evidencias y revisiones. E5 y Ollama seguirán siendo opciones locales para recuperación semántica y generación asistida. Las nuevas dependencias tendrán una función concreta y se incorporarán por módulo. El piloto tendrá un presupuesto adicional de **0 €** y podrá consultar el corpus sin conexión después de la instalación inicial. El equipo de referencia tiene **16 GB de RAM**.

El proyecto declara Python 3.11 como mínimo y el entorno de este equipo usa Python 3.14.0. Al evaluar dependencias se comprobarán Python 3.11, 3.12 y el entorno efectivo del piloto en Windows. Se fijará la versión tras las pruebas de compatibilidad y reproducción. La [documentación del piloto actual](../evaluation/pilot/README.md) registra el uso previo de GROBID, E5 y Ollama. Quedan por medir su precisión y consumo sobre el corpus del observatorio.

## Prioridad de integración

| Componente y decisión | Uso concreto | Comprobación para avanzar |
|---|---|---|
| **GROBID · consolidar en el piloto.** [Documentación oficial](https://grobid.readthedocs.io/en/latest/Coordinates-in-PDF/) | Reutilizar el servicio local, el adaptador y el TEI versionado. Recuperar metadatos, afiliaciones, bibliografías y contexto de citas. Conservar la página cuando la extracción permita localizarla. | Contrastar metadatos y referencias con una muestra revisada, abrir pasajes en el PDF y registrar campos faltantes, errores, cobertura, tiempo y memoria. |
| **OpenPyXL · incorporar para la importación.** [Documentación oficial](https://openpyxl.readthedocs.io/en/stable/tutorial.html) | Leer el catálogo y la plantilla con un mapeo explícito de hojas y columnas. Mostrar un diagnóstico con procedencia por fila antes de persistir cambios. | Probar filas incompletas, IDs huérfanos y duplicados, categorías desconocidas y reintentos. Confirmar el mapeo definitivo al examinar el catálogo original. |
| **RapidFuzz · evaluar en conciliación.** [Documentación oficial](https://rapidfuzz.github.io/RapidFuzz/) | Proponer coincidencias para registros sin DOI o con títulos discrepantes. Partir de la normalización de DOI y títulos que ya usa el repositorio. Mantener la decisión humana para casos ambiguos. | Comparar con el emparejamiento existente sobre pares revisados. Contar coincidencias correctas adicionales, falsos candidatos y registros pendientes antes de fijar umbrales. |
| **spaCy · evaluar en una prueba con Prospéro.** [Reglas de coincidencia](https://spacy.io/usage/rule-based-matching) · [Segmentación](https://spacy.io/api/sentencizer) | Probar diccionarios, reglas de coincidencia y segmentación sin cargar un modelo estadístico. Guardar la regla, la versión y los offsets de cada hallazgo. | Aplicar un diccionario real a los mismos textos en ambos entornos. Comparar concordancias, omisiones, falsos positivos y límites de oración. Ampliar idiomas y reglas según los resultados. |
| **NetworkX · evaluar para métricas y exportación.** [Versión 3.6.1](https://pypi.org/project/networkx/3.6.1/) · [Formato Pajek](https://networkx.org/documentation/stable/reference/readwrite/generated/networkx.readwrite.pajek.write_pajek.html) | Aprovechar las redes de citación y los cálculos de cocitación y acoplamiento existentes. Usar NetworkX cuando aporte una métrica o una exportación concreta. La versión 3.6.1 admite Python 3.11 y 3.12 y es una candidata para la prueba. | Abrir una red exportada en Pajek y cotejar nodos, dirección, pesos y etiquetas. Conservar los filtros, el periodo y la definición de pesos junto a la exportación. |

El piloto se apoyará en la biblioteca, el lector y la búsqueda actuales. PDF.js y Cytoscape.js se evaluarán cuando el uso del piloto identifique necesidades concretas de navegación por pasajes o exploración de redes. Si se incorporan, sus recursos se servirán localmente.

## Interoperabilidad y actualización

- **Prospéro.** Obtener con Ekain el diccionario original, el formato, la versión del programa y una salida de referencia. Conservar el original y versionar la conversión. Registrar reglas sin equivalencia. Comparar ocurrencias y publicaciones por separado, con la misma unidad de segmentación en ambos entornos. El equipo científico valorará el alcance de la equivalencia según los resultados. [Recursos de Prospéro](https://prosperologie.org/documentation/)
- **Pajek.** Definir el significado de nodos, aristas y pesos para cada red. La primera verificación usará una red pequeña con enlaces dirigidos, pesos y nombres con diacríticos. La aplicación conservará el contexto de la red y la trazabilidad de sus enlaces.
- **Descubrimiento documental.** Evaluar OpenAlex mediante PyAlex y Crossref mediante Habanero en una fase posterior. Mantener este proceso fuera de las consultas científicas cerradas. Usar consultas de descubrimiento autorizadas, caché y límites de consumo dentro de las modalidades gratuitas. Cada resultado será una propuesta de incorporación revisable. [Acceso y cuotas de OpenAlex](https://help.openalex.org/api/authentication/)
- **Referencias de diseño.** OpenAlex2Pajek puede orientar exportaciones, QualCoder e INCEpTION pueden orientar codificación y revisión, y PaperQA puede aportar ideas de evaluación de respuestas. ASReview es una referencia para priorizar cribado. SciCite sirve para estudiar funciones de citas. La adecuación a la taxonomía sociológica de Ekain exige evidencia propia.

## Verificación y decisiones pendientes

1. Registrar el entorno de partida y ejecutar la regresión antes de cambiar dependencias o esquemas. Verificar los cambios sobre una copia de la biblioteca.
2. Comprobar licencia, versión, mantenimiento y compatibilidad por componente, incluidos modelos, diccionarios y datos. La revisión local no identificó un archivo de licencia del proyecto. La decisión sobre la licencia de Academic Knowledge queda pendiente de Joseba.
3. Medir GROBID por lotes y el recorrido de consulta en el equipo de referencia. Registrar tiempo, pico de memoria, fallos y cobertura. Probar primero extracción e indexación por etapas y medir el uso simultáneo cuando corresponda.
4. Verificar el recorrido de importación, conciliación y consulta con un lote de prueba y después con la muestra real autorizada. Mantener la búsqueda textual disponible durante las pruebas de generación.

La revisión actual compara el código y la documentación con las tecnologías propuestas. Las mediciones nuevas, la selección de versiones y los ensayos con Prospéro y Pajek quedan pendientes.
