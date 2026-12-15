# Funcionalidades para una investigación conectada

Fecha: 7 de diciembre de 2026.

Estado: seis ideas aceptadas por el usuario y desarrollo iniciado por su indicación. **F2/E1 dispone de una primera versión funcional experimental**: [Conectar con mi biblioteca](CONEXIONES.md). **F6/E1b dispone de marcador explícito, próximos pasos y accesos recientes**: [Retomar investigación](RETOMAR.md). E0 cuenta con fuentes verificables, pruebas técnicas y 20 selecciones preparadas; su revisión independiente de pertinencia permanece pendiente. Los demás alcances se mantienen en el plan; las funciones parciales existentes no implican haber cerrado sus criterios de entrega.

## Objetivo de producto

Ayudar a pasar de leer artículos aislados a descubrir conexiones, comprender enfoques y construir argumentos con fuentes consultables. El efecto «wow» debe proceder de una ayuda útil para investigar y del ahorro de pasos.

Mantener la organización actual —Biblioteca, Proyectos, Conceptos y Análisis—. Las nuevas capacidades se incorporan a esos recorridos; no se crean seis secciones principales adicionales.

## Registro de las seis ideas

| ID | Funcionalidad | Qué hace el usuario | Resultado esperado | Lugar en la aplicación |
|---|---|---|---|---|
| F1 | Preguntar a la biblioteca: mesa de evidencias | Formula una pregunta y elige biblioteca completa o proyecto. | Pasajes pertinentes organizados por enfoques y, opcionalmente, una respuesta breve vinculada a sus fuentes. | Búsqueda y proyectos. |
| F2 | Conectar con mi biblioteca | Selecciona un párrafo mientras lee y pide conexiones. | Otros pasajes relacionados que puede abrir, comparar y guardar. | Panel del lector. |
| F3 | Comparar autores y enfoques | Elige trabajos o fragmentos y una pregunta de comparación. | Coincidencias, diferencias y aspectos no comparables, con fuentes para cada observación. | Proyecto y selección de resultados. |
| F4 | Mapa de conceptos para investigar | Abre un concepto y explora sus conexiones y evolución. | Definiciones, publicaciones y relaciones navegables que muestran los fragmentos de origen. | Conceptos y Análisis. |
| F5 | De fragmentos a esquema de argumento | Selecciona evidencias y explica qué quiere argumentar. | Un esquema editable con planteamiento, enfoques, evidencias, objeciones y preguntas pendientes. | Proyecto. |
| F6 | Retomar una investigación | Vuelve a un proyecto después de una pausa. | Última lectura, fragmentos recientes, preguntas pendientes y próximos pasos que puede elegir. | Cabecera del proyecto. |

### F1. Mesa de evidencias

Ejemplo: «¿Cómo se construye la identidad colectiva entre aficionados?».

Primera entrega: recuperar pasajes, mostrar su procedencia y permitir reunirlos en una mesa guardada. Después, añadir una síntesis opcional de esa selección mediante el modelo local. La mesa sigue siendo útil cuando la generación no está disponible.

La respuesta permite pasar de cada observación a su fragmento y al PDF. Distingue lo encontrado en las fuentes de la interpretación propuesta. Si las fuentes no bastan, lo comunica y permite reformular la pregunta. No presenta una respuesta convincente como sustituto de la evidencia.

### F2. Conectar con mi biblioteca

Ejemplo: seleccionar un párrafo sobre redes de apoyo y descubrir pasajes relacionados en otros trabajos.

Primera entrega: buscar conexiones por significado, mostrar hasta cinco pasajes iniciales y ofrecer «Leer en contexto», «Guardar fragmento» y «Comparar». Excluir el fragmento original; agrupar solapamientos y limitar la repetición de una misma publicación. El alcance —biblioteca o proyecto— permanece visible.

Las explicaciones interpretativas son una ampliación posterior. La similitud por sí sola no se etiqueta como respaldo, objeción, causalidad o influencia. Una conexión sugerida no crea una relación científica aceptada.

### F3. Comparar autores y enfoques

Ejemplo: comparar dos publicaciones sobre identidad deportiva sin alternar continuamente entre sus PDF.

Primera entrega: dos trabajos o dos conjuntos pequeños de fragmentos, con dimensiones elegidas por el usuario: definición, pregunta, método, contexto, resultado o limitaciones. Cada celda enlaza con la fuente que permite sostenerla; «no identificado en los fragmentos seleccionados» es un resultado válido.

La unidad inicial es la publicación. Los nombres de autor se muestran con sus metadatos disponibles; no se presupone que exista desambiguación global de personas. Las posibles discrepancias quedan como propuestas para revisar, no como contradicciones demostradas automáticamente.

### F4. Mapa de conceptos

Ejemplo: abrir «capital social» y recorrer sus definiciones y vínculos con participación e identidad colectiva.

Primera entrega: un concepto central, sus conexiones inmediatas y un panel de fuentes. El mapa predeterminado utiliza relaciones revisadas; las sugeridas se activan aparte, con una representación y leyenda diferentes. Con pocos datos se muestra una ficha útil, sin fabricar una red decorativa.

La vista temporal representa publicaciones de esta biblioteca, conserva los años desconocidos y permite abrir sus evidencias. No afirma cuándo apareció un concepto en toda la disciplina. Incluir una lista equivalente para teclado y pantallas pequeñas.

### F5. Esquema de argumento

Ejemplo: convertir una selección de fragmentos del proyecto en una estructura para una revisión de literatura.

Primera entrega: esquema de bloques editables y reordenables con sus evidencias asociadas. Separar citas, interpretación del investigador y texto sugerido por el modelo. Un bloque sin respaldo se identifica como pregunta o trabajo pendiente.

El usuario puede aceptar partes, reescribirlas y exportar el esquema con sus fuentes. Reordenar debe funcionar con botones y teclado, además de arrastrar. La creación del esquema no acepta afirmaciones ni revisiones automáticamente. La redacción de un artículo completo queda fuera del primer alcance.

### F6. Retomar investigación

Ejemplo: volver después de dos semanas y encontrar el artículo y la página donde se dejó la lectura.

Primera entrega sin generación: punto de lectura por proyecto, fragmentos y notas recientes y una lista de pendientes escrita por el usuario. Implementada con botón explícito **Continuar desde aquí la próxima vez** y acceso **Continuar lectura** en el proyecto. Completar y reabrir pendientes conserva su historial. El registro automático tras interacción e intervalo queda para otro incremento: el botón evita que una apertura accidental sustituya el punto anterior. [Uso y verificación](RETOMAR.md).

Las sugerencias de próximos pasos y los resúmenes generados son opcionales y posteriores. No se crean tareas ni compromisos automáticamente. La posición persistida se guarda con el proyecto; los borradores del navegador siguen teniendo un tratamiento separado.

## Base compartida

Reutilizar Python, SQLite, búsqueda textual/E5, filtros, proyectos, evidencias, revisiones y Ollama opcional. Antes de implementar, comprobar las interfaces y el esquema existentes para evitar duplicar motores o migraciones. No se presupone una nueva base de datos, un servidor de grafos, una reescritura del frontend ni APIs de pago.

1. **Fuentes identificables.** Cada pasaje conserva documento, página física, offsets, texto exacto y huella de extracción. El origen consultado y su vigencia se comprueban antes de guardar resultados.
2. **Recuperación reutilizable.** Aplicar el alcance y filtros antes del ranking, preservar diversidad de publicaciones y agrupar fragmentos solapados. La búsqueda y las conexiones comparten este servicio.
3. **Selección y resultados conservados.** Una mesa, comparación o esquema guarda sus fuentes y configuración como una revisión consultable. Volver a ejecutar crea una revisión nueva; no sustituye silenciosamente el resultado anterior.
4. **Generación acotada.** Recuperar y seleccionar primero; ajustar los fragmentos al contexto real del modelo. Comprobar identificadores, citas y vigencia de fuentes. Estas comprobaciones no demuestran que la interpretación del modelo sea correcta: requiere revisión de contenido.
5. **Operaciones largas sin bloquear la lectura.** Antes de incorporar síntesis, disponer de estados de trabajo pendiente, en curso, completado, fallido y cancelado. Serializar la generación local y las escrituras necesarias. Mostrar progreso comprensible y permitir abandonar o reintentar sin duplicar resultados.
6. **Cambios de fuente.** Conservar el resultado original y marcar las partes afectadas cuando cambien una extracción, un concepto o sus evidencias. No regenerar ni aceptar cambios por iniciativa del sistema.

## Orden de desarrollo propuesto

| Entrega | Alcance concreto | Criterio para cerrarla |
|---|---|---|
| E0 · Base y evaluación | Contrato de pasajes/fuentes; recuperación desde una selección; reglas de diversidad; conjunto de casos anotado. | Se pueden comprobar alcance, procedencia, duplicados, pertinencia y tiempos antes de añadir síntesis. |
| E1 · F2 Conexiones | Selección → pasajes relacionados → lectura/guardado, conservando el proyecto. Sin generación obligatoria. | El recorrido funciona con el corpus real, distingue resultados poco pertinentes y conserva las fuentes exactas. |
| E1b · F6 Retomar | Última página por proyecto, actividad reciente y pendientes manuales. | Tras cerrar y abrir la aplicación se recupera el contexto correcto sin mezclar proyectos. |
| E2 · F1 Mesa | Pregunta → recuperación → mesa guardada. Añadir trabajos en segundo plano y síntesis local opcional como segundo incremento. | La mesa funciona sin modelo generativo; las respuestas tienen fuentes comprobables y manejan evidencia insuficiente, cancelación y cambios de fuente. |
| E3 · F3 Comparador | Dos trabajos/conjuntos; dimensiones elegidas; comparación guardada y exportable. | Cada observación permite consultar su respaldo y se conserva la diferencia entre ausencia de información y desacuerdo. |
| E4 · F5 Esquema | Bloques editables, evidencias, pendientes y exportación. | El usuario puede reorganizar y revisar el esquema sin perder fuentes ni convertir propuestas en afirmaciones aceptadas. |
| E5 · F4 Mapa | Vecindad de un concepto, panel de fuentes, sugerencias separadas y vista temporal. | Cada conexión tiene procedencia; la exploración es útil con pocos datos y dispone de alternativa accesible en lista. |

E1b es una entrega pequeña al cerrar E1; no debe retrasar la base común de E2 y E3. El comparador y el esquema reutilizan las mesas y sus fuentes. El mapa se desarrolla cuando haya suficientes relaciones revisadas para evaluar su utilidad.

## Evaluación y condiciones de calidad

Los siguientes son objetivos propuestos para el desarrollo, no resultados medidos ni criterios científicos ya alcanzados.

- **Pertinencia inicial de F2:** preparar 20 selecciones representativas en español, inglés y portugués, con casos difíciles y sin conexión útil. Etiquetar relaciones útiles antes de mirar el ranking. Objetivo de piloto: al menos una conexión útil entre los cinco primeros resultados en el 80 % de los casos etiquetados con conexión conocida. Informar el denominador y los errores; medir aparte los casos sin conexión.
- **Trazabilidad:** todos los pasajes guardados deben poder comprobarse contra su extracción. Ninguna referencia inventada, fuente fuera del alcance o extracción modificada puede presentarse como vigente.
- **Interpretación:** revisar manualmente el respaldo de cada observación en una muestra de respuestas/comparaciones. Un identificador válido no basta para considerar respaldado el texto generado. Registrar atribuciones erróneas, extrapolaciones y contradicciones no justificadas.
- **Respuesta interactiva:** objetivo inicial de F2: percentil 95 por debajo de dos segundos con E5 ya cargado y el corpus piloto de 50 artículos. Medir carga inicial y generación por separado. Ajustar el alcance si el equipo no cumple el objetivo, sin ocultar la medición.
- **Facilidad de uso:** comprobar selección → conexión → fuente → guardado, y pregunta → mesa → comparación, con tareas que el usuario intente resolver sin instrucciones paso a paso. Registrar dudas, errores, pasos evitables y utilidad percibida.
- **Robustez:** cubrir corpus vacío, proyecto sin artículos, fuente obsoleta, fragmentos repetidos, títulos/DOI incompletos, varios idiomas, servicio local detenido, cancelación, reinicio y reintento. Los errores conservan el trabajo del usuario.
- **Presentación:** revisión visual en escritorio y a 390 px, teclado, foco, estados de espera y textos de ayuda. Mostrar controles avanzados cuando sean necesarios y conservar la estructura sencilla del rediseño.

La evaluación de estas funcionalidades complementa la evaluación científica independiente pendiente del plan director. No convierte los diagnósticos existentes de búsqueda en juicios independientes de relevancia.

## Primer desarrollo preparado para abordar

**E0 + E1: Conectar con mi biblioteca.**

1. Revisar la recuperación actual y definir el contrato de un pasaje conectado.
2. Preparar las selecciones de evaluación y sus casos negativos.
3. Implementar recuperación desde el párrafo, alcance y diversidad de publicaciones.
4. Añadir la acción al lector y mostrar los resultados en el panel existente.
5. Permitir abrir el contexto y guardar la evidencia en el proyecto activo.
6. Verificar fuentes modificadas, ausencia de resultados y funcionamiento sin Ollama.
7. Medir pertinencia y tiempos, y revisar el recorrido con el usuario antes de ampliar las explicaciones generadas.

El resultado de esta primera entrega será una funcionalidad utilizable dentro de la aplicación. La planificación no fija fechas hasta medir este primer incremento en el equipo local.
