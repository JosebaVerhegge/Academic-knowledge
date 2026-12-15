# Plan de adaptación de Academic Knowledge al Observatorio

**15 de diciembre de 2026 · Plan de trabajo propuesto para el piloto local.**

La primera entrega útil será un recorrido completo sobre un lote pequeño. Se parte de un catálogo y unos PDF, se determina qué archivos corresponden a cada publicación y se consulta la selección resultante. Desde la respuesta sobre educación antidopaje se puede abrir el pasaje original, cambiar el intervalo de publicación y comprobar qué obras y evidencias entran o salen. Este recorrido concentra el trabajo de identidad bibliográfica, cobertura y trazabilidad que necesitarán los análisis posteriores.

El [documento de dirección](OBSERVATORIO.md) recoge los objetivos científicos y la revisión del Excel. La [estrategia tecnológica](TECHNOLOGY_STACK.md) explica qué herramientas se reutilizan y qué dependencias se evaluarán.

## Línea de partida comprobada

El 15 de diciembre se ejecutó `.venv/Scripts/python.exe -B -m unittest discover -s tests -q` en Windows con Python 3.14.0. Pasaron **136 pruebas**. El árbol de trabajo declara la versión 0.12.0 y contiene cambios locales sobre el commit `9655302`. El resultado corresponde a ese árbol de trabajo. Antes de iniciar la implementación conviene identificar la revisión que lo reproduce para que las comparaciones posteriores usen la misma línea de partida.

## Entregas y condiciones para avanzar

| Entrega | Resultado | Condición de avance |
|---|---|---|
| **0. Fijar el punto de partida** | Identificar la revisión local que contiene el lector, las búsquedas, las evidencias y la revisión. Registrar el entorno, el resultado de la suite y el estado de la biblioteca de prueba. | La línea de partida se puede reproducir. Si la suite falla, las incidencias se documentan y se comprueba su alcance antes de cambiar el almacenamiento. |
| **1. Diagnosticar y conciliar un lote** | Primero, un diagnóstico de importación sin escritura. Después, una incorporación confirmada que vincule publicaciones, archivos y corpus, con un informe de coincidencias, ausencias y conflictos. | El mismo lote repetido mantiene el recuento. Dos archivos de una misma obra cuentan como una publicación. Las coincidencias ambiguas quedan disponibles para revisión. |
| **2. Completar la demostración local** | Usar Biblioteca, búsqueda y lector para seleccionar corpus e intervalo, recuperar pasajes y guardar la consulta con su alcance y fuentes. La primera síntesis puede redactarse o revisarse manualmente. | Abrir pasajes en el PDF, repetir la consulta con otro intervalo y mostrar qué cambia en la selección. Cuando falte evidencia, el resultado identifica qué parte queda abierta. |
| **3. Validar con Ekain** | Contrastar 20–30 artículos autorizados, ajustar la guía de codificación y probar recuentos, interpretación y consultas sobre textos reales. | El equipo examina los desacuerdos y los resultados frente a la codificación de referencia, acuerda criterios de calidad y decide si ampliar el corpus. |
| **4. Ampliar según el piloto** | Contrastar diccionarios de Prospéro, verificar una red en Pajek y evaluar qué mejoras del lector y de la síntesis asistida merecen prioridad. Más adelante, probar el descubrimiento documental y la transferencia institucional. | Cada ampliación tiene una necesidad observada en el piloto, una prueba definida y recursos compatibles con el funcionamiento local. |

## Primer incremento de desarrollo

El primer incremento será **el diagnóstico de un lote de catálogo y PDF**. Actualmente la biblioteca identifica archivos por su hash, guarda sus páginas y admite metadatos bibliográficos versionados. La búsqueda ya acepta una selección de documentos. El diagnóstico puede aprovechar esas capacidades antes de diseñar una migración.

El diagnóstico está disponible en la CLI mediante [`ak catalog-diagnose`](../README.md#diagnóstico-de-catálogo-y-pdf). La comprobación con la plantilla de Ekain detectó la cabecera de la hoja `Publicaciones` en la fila 5 y cero registros. Al incluir la biblioteca piloto existente, el inventario leyó 50 PDF sin errores. Se verificaron las huellas SHA-256 del Excel y de la base antes y después. Pasaron **141 pruebas**, incluidas cinco del diagnóstico con datos de prueba. La evaluación de los emparejamientos sobre el corpus del observatorio requiere el catálogo original.

1. Preparar un Excel de prueba con obras con DOI, obras sin DOI, títulos parecidos y entradas duplicadas o incompletas. Usar PDF de prueba para incluir dos archivos de una obra, una obra sin PDF y un PDF sin ficha.
2. Leer el lote en modo diagnóstico y conservar origen de cada fila, ID externo, valores originales y motivos de cada decisión. Normalizar DOI y texto con las funciones existentes. Resolver de forma explícita los DOI en conflicto y presentar como candidatos los emparejamientos dudosos.
3. Generar un informe legible con obras únicas del lote, coincidencias, duplicados, conflictos, faltantes y casos pendientes. La prueba verificará que el diagnóstico deja intacta la base de prueba y que repetir la lectura produce el mismo resultado.

### Incorporación confirmada y alcance de búsqueda

SQLite 11 añade la identidad de publicación, sus identificadores de catálogo, el vínculo a PDF ya importados y la pertenencia a corpus. [`corpus-apply`](../README.md#publicaciones-y-corpus) aplica un lote JSON revisado en una transacción. Repetirlo conserva los IDs y recuentos. Una obra puede tener varios PDF, figurar en varios corpus o permanecer pendiente de archivo. El diagnóstico Excel sigue siendo la entrada de revisión. El vínculo de un PDF con una obra requiere una decisión explícita en el lote.

`corpus-show` muestra publicaciones únicas, archivos asociados y obras sin archivo. La búsqueda de la CLI admite un corpus y un intervalo inclusivo de años de publicación. La selección de documentos se aplica antes de recuperar pasajes y permite llegar a la página del PDF original. La primera prueba de extremo a extremo usó obras y PDF sintéticos. Confirmó el reintento del mismo lote, un intervalo de 2022 con dos PDF de una obra y la apertura de una página.

La migración v10 → v11 se ensayó sobre una copia del piloto restaurada desde el punto de recuperación. Se verificaron los datos de las 35 tablas anteriores, las 723 páginas y los SHA-256 de los 50 PDF. La base piloto de origen conservó su huella. Pasaron **145 pruebas** en Windows, incluidas las de recuento, búsqueda acotada, rechazo transaccional de conflictos y asignación concurrente. Queda por probar el lote revisado con el catálogo de Ekain.

### Demostración en la interfaz web

Desde **Biblioteca → Buscar en corpus**, el usuario selecciona el corpus y el intervalo de años de publicación. Antes de recuperar pasajes, el buscador aplica esos límites y los demás filtros elegidos. La cobertura muestra la selección de publicaciones por periodo, las publicaciones con texto consultable y el número de PDF en el ámbito de búsqueda. Dos pasajes de distintos PDF de una misma obra cuentan como una publicación entre los resultados mostrados.

Cada resultado identifica la publicación, el archivo y la página física, con enlaces al lector y al PDF original. Guardar la búsqueda en un proyecto conserva su alcance para repetirla sobre la biblioteca actual. La revisión de recomendaciones y hallazgos con el equipo sigue formando parte del piloto científico.

La [biblioteca sintética de demostración](../README.md#publicaciones-y-corpus) permitió probar en navegador el cambio de periodo, la apertura directa de la página 2 del PDF original y el formulario a ancho de escritorio y móvil. La regresión completa pasó **148 pruebas**. La validación científica queda vinculada al lote real que se concilie con Ekain.

### Fichas y migración a SQLite 12

El esquema 12 añade fichas de estudios con revisiones y evidencias por campo en el lector. Tras comprobar la migración en copias verificadas, se actualizaron las bibliotecas locales de piloto y validación desde v10 y v7. La biblioteca sintética ya estaba en v12. Se cotejaron las filas de las tablas anteriores, la integridad SQLite y los SHA-256 de los PDF. Las copias previas se conservan en almacenamiento local excluido de Git. La regresión del estado publicado pasó **149 pruebas**.

## Cómo probar el recorrido científico

- **Pregunta de demostración.** «¿Qué cambios en la educación antidopaje proponen los estudios del corpus seleccionado, para qué poblaciones y con qué límites?». Guardar pregunta, corpus, intervalo, versiones de fuentes, publicaciones seleccionadas, pasajes y resultado. Aplicar el intervalo al año de publicación antes de recuperar evidencia. Una obra de 2022 incorporada en 2024 debe seguir entrando en un intervalo que incluya 2022.
- **Control de recuento.** Con una persona citada como ejemplo, comparar el total de publicaciones únicas con una selección revisada manualmente. Informar cuántas obras forman la selección, cuántas bibliografías se pudieron procesar y qué casos quedan por resolver.
- **Control de interpretación.** En artículos con varios estudios o distintos usos de una referencia, comprobar que el pasaje apunta al registro concreto. Pedir a dos personas que codifiquen de forma independiente una parte de la muestra y registrar el desacuerdo y su resolución. Distinguir resultados declarados, recomendaciones de autores e interpretación del equipo.

## Trabajo técnico y acuerdos científicos

El diagnóstico con datos de prueba, la compatibilidad con bibliotecas anteriores y la demostración de navegación se pueden preparar mientras se obtiene el material real. Para incorporar el corpus se necesita el catálogo original, los PDF autorizados y la conciliación de la diferencia entre las 177 obras declaradas y las 176 filas del apéndice. Antes de consolidar el diccionario conviene acordar con Ekain la unidad de cada registro, los identificadores de estudio y uso de cita, las categorías y cómo se resuelven desacuerdos.

Se propone que Joseba coordine el diagnóstico, la migración y el recorrido local, y que Ekain confirme la selección, la guía de codificación y los criterios de aceptación científica. Cada entrega registrará revisión del código, alcance, pruebas, resultado observado y decisiones pendientes. Los originales, los datos de trabajo, las bases y los informes del corpus seguirán en almacenamiento local excluido de Git.

## Primera sesión con Ekain

1. Identificar con Ekain el catálogo bibliográfico de referencia, su versión y los PDF autorizados. Usar una carpeta de entrada del observatorio separada de la biblioteca piloto existente.
2. Ejecutar `ak catalog-diagnose` sobre el catálogo y el lote de PDF. Revisar IDs repetidos, posibles coincidencias, archivos sin ficha y obras sin archivo. Registrar las diferencias que quedan abiertas, incluida la del apéndice.
3. Escoger unas fichas de contraste con varios estudios, afiliaciones múltiples o usos diferentes de una cita. Resolver sus identificadores y pasajes de evidencia en el Excel antes de fijar el mapeo de importación.
4. Acordar qué obras formarán la muestra de 20–30 artículos y qué consultas se usarán para evaluar el piloto. Preparar la incorporación confirmada en una biblioteca de trabajo separada y conservar el inventario de partida.
