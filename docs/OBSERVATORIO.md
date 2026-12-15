# Dirección del Observatorio sociológico del dopaje y del antidopaje

**15 de diciembre de 2026 · Dirección de trabajo y propuesta de piloto para validar con Ekain Zubizarreta.**

## Qué queremos conseguir

Usar Academic Knowledge como motor del observatorio para documentar la investigación sobre dopaje y antidopaje, estudiar cómo se produce ese conocimiento y transferir resultados verificables a investigadores e instituciones. La primera especialización será la sociología del dopaje y del antidopaje. El núcleo seguirá siendo genérico y las variables, los diccionarios y las reglas de codificación serán configurables por dominio.

El primer producto será una biblioteca local de acceso restringido. Su demostración partirá de una pregunta sobre educación antidopaje. Ekain podrá abrir el pasaje que respalda una afirmación, comprobarlo en el PDF y repetir la consulta tras cambiar el periodo de publicación. La respuesta mostrará qué estudios se incluyeron, qué discrepancias aparecen y qué partes quedan abiertas por falta de evidencia.

## Corpus y fuentes

El documento de propuesta de Ekain define los objetivos y el recorrido de uso. La hoja de cálculo aporta 68 entradas para un diccionario provisional de publicaciones, autorías, estudios, perspectivas, referencias y evidencias. Sus fichas están vacías. La especificación técnica reúne opciones de implementación que se revisarán contra el estado real de Academic Knowledge. Los originales se conservan en almacenamiento local excluido de Git.

El estudio de Trabal y Zubizarreta declara un corpus de 177 artículos en inglés publicados entre 2003 y 2023, con 211 autores y 60 revistas. Las conclusiones sobre agrupaciones de investigadores y acumulación limitada de conocimiento se refieren a esa selección y a su método. El recuento preliminar de la columna de año del apéndice (pp. 19–35) arroja 176 filas. Queda por resolver la diferencia con el catálogo original antes de fijar el catálogo y su denominador. [Artículo de Trabal y Zubizarreta](https://doi.org/10.1177/10126902251392791)

El primer corpus se formará conciliando el catálogo original con los PDF autorizados. Cada obra conservará su procedencia y un historial de inclusión y exclusión. Las ampliaciones científicas en otros idiomas, las fuentes institucionales y jurídicas, y los materiales de prensa podrán constituir colecciones propias con sus criterios y permisos. Una publicación podrá pertenecer a varias colecciones.

## Qué aporta la plantilla Excel

La plantilla tiene nueve hojas y 68 entradas en el diccionario, incluidos los identificadores repetidos en varias fichas. Las seis hojas de registro están vacías, igual que las columnas de decisión y observaciones del diccionario. Las listas y los avisos visuales ayudan a introducir datos y detectar IDs duplicados o sin publicación asociada. La propuesta más valiosa es que documenta cómo pasar de lo declarado por los autores a la interpretación del equipo y su evidencia.

| Hoja | Qué permite registrar | Ajuste propuesto para el piloto |
|---|---|---|
| Publicaciones (16 entradas) | Una ficha por obra, con DOI, fecha de incorporación y procedencia. | Conservar el ID del catálogo y vincular cada obra a sus archivos y pertenencias a corpus. |
| Autorías (6) | Orden de firma y una fila por afiliación. | Agrupar las afiliaciones por firma y usar un identificador de persona cuando la identidad esté comprobada. Cada firma se cuenta una vez por obra. |
| Estudios (15) | Preguntas, población, territorios, método, hallazgos, conclusiones y recomendaciones. | Asignar un ID a cada estudio. Estructurar territorios y métodos múltiples para poder filtrar y conservar el texto original. |
| Perspectivas (9) | Disciplina, corriente, concepto, modelo teórico, atribución y justificación. | Identificar el estudio o la obra a la que aplica la perspectiva y distinguir si la atribución es explícita, quién la propone y quién la revisa. |
| Referencias (8) | Código local, entrada original y una fila por autor citado y uso. | Distinguir la entrada bibliográfica y cada ocurrencia o uso contextual. Un código de referencia puede aparecer en varias filas con usos diferentes. |
| Evidencias (14) | Pasaje, localizador, traducción, responsable y revisión. | Vincular al registro y campo concretos, a la versión del PDF o extracción y a la página física. Conservar numeración impresa cuando exista e historial de correcciones. |

El problema más importante es de trazabilidad. Si una publicación contiene dos estudios, una evidencia vinculada solo al ID de publicación y al campo «Resultados» puede corresponder a cualquiera de los dos. Lo mismo pasa con dos usos que comparten un código de referencia. Un identificador por estudio y por uso contextual permite guardar la evidencia correcta y recuperarla al revisar la ficha.

Conviene distinguir el estado del dato (pendiente, ausencia comprobada o campo inaplicable) del estado de su revisión. El diagnóstico de importación deberá verificar tipos, IDs, referencias entre hojas y coherencia de fechas, incluidas las celdas que se hayan pegado. El libro usa rangos fijos para listas y avisos, por lo que guardar una fila fuera del rango puede dejarla sin esos controles. Se propone acordar las reglas con Ekain codificando una parte de la muestra por duplicado y anotando los desacuerdos en el diccionario.

## Punto de partida técnico

La línea de partida del piloto fue el árbol local de la versión 0.12.0, con cambios sobre el commit `9655302` y esquema SQLite 10. El incremento de publicaciones y corpus añade el esquema SQLite 11. La revisión de dirección se basa en los adjuntos, la documentación y una inspección puntual del código. Las comprobaciones de migración y regresión se registran en el [plan de adaptación](PLAN_ADAPTACION_OBSERVATORIO.md). [Estado del proyecto](../README.md)

Las decisiones sobre bibliotecas, compatibilidad e interoperabilidad están en la [estrategia tecnológica](TECHNOLOGY_STACK.md).

| Capacidad | Base disponible | Adaptación propuesta |
|---|---|---|
| Biblioteca | Importación de PDF, hash de archivo, páginas, metadatos y extracciones versionadas. | Dar identidad propia a la publicación y vincular sus archivos, pertenencias a corpus y registros de catálogo. |
| Búsqueda | Búsqueda textual y semántica opcional, colecciones de proyecto y filtros bibliográficos. | Aplicar corpus y filtros antes de recuperar, contar o sintetizar. Incorporar país estudiado, afiliación, idioma, disciplina y tipo documental según la cobertura. |
| Evidencia | Fragmentos con página, huella y offsets, fuentes complementarias e historial de revisión. | Vincular cada evidencia al registro y campo concretos, guardar traducciones identificadas y distinguir extracción, interpretación y validación. |
| Referencias y análisis | Entradas bibliográficas, menciones con contexto cuando están disponibles, revisión de enlaces y redes internas. | Resolver identidades citadas, contar obras únicas con cobertura explícita y registrar por separado los usos de una referencia en el texto. |
| Consultas e informes | Consultas guardadas, informes de proyecto y propuestas opcionales mediante Ollama local. | Archivar cada ejecución con corpus, filtros, versiones, reglas, fuentes recuperadas, configuración y salida. Evaluar la síntesis asistida con el equipo. |

El modelo relacional distinguirá obra, archivo y extracción. Las firmas tendrán orden y podrán incluir varias afiliaciones. Cada estudio de una publicación tendrá su propio identificador y podrá relacionarse con varias poblaciones, territorios o métodos. Las referencias admitirán varios autores, ocurrencias y usos. El país de afiliación, el país estudiado, el año de publicación, la fecha de incorporación y el periodo investigado tendrán campos propios.

El diccionario conservará definiciones, listas, cardinalidades y versión. Las fichas distinguirán «pendiente», «no consta tras comprobación» y «no procede». Una revisión podrá validar, corregir o rechazar una anotación y conservar su historial. Si cambia la fuente, se señalarán las anotaciones que requieran revisión. La aprobación científica corresponderá al equipo investigador.

## Qué consultas debe resolver

| Pregunta | Procedimiento y salida |
|---|---|
| ¿Qué dicen los estudios sobre educación antidopaje? | Recuperar pasajes del corpus seleccionado y presentar hallazgos, recomendaciones de los autores, discrepancias y límites con referencias a la publicación y página. |
| ¿Cuántos trabajos citan a Bourdieu? | Consultar todas las bibliografías procesadas de la selección con reglas explícitas. Mostrar trabajos únicos, tamaño de la selección, bibliografías procesadas y casos pendientes o ambiguos. |
| ¿En qué trabajos estructura Bourdieu el análisis? | Examinar el uso de sus conceptos en contexto con criterios acordados. Mostrar el pasaje, la justificación, el estado de cada interpretación y quién la revisó. |

La búsqueda textual estará disponible de forma independiente. La síntesis asistida será opcional, utilizará solo fragmentos autorizados y conservará la salida que vio el usuario. En castellano, francés e inglés se evaluarán la recuperación, la pertinencia de las citas y la fidelidad de las traducciones. Los recursos y tiempos se medirán en un equipo de 16 GB antes de elegir una configuración.

## Orden de trabajo y criterios para avanzar

1. **Preparar la base técnica.** Confirmar la revisión de partida, ejecutar la suite y documentar dependencias y brechas. Probar una copia y restauración de la biblioteca antes de aplicar una migración compatible. Verificar que se conservan documentos, evidencias, revisiones y consultas existentes.
2. **Conciliar catálogo y PDF.** Probar primero con datos de prueba. Diagnosticar duplicados, coincidencias ambiguas, obras sin PDF y archivos sin identificar antes de escribir. Conservar el origen de cada fila y comprobar que repetir el lote mantiene el mismo recuento. Obtener con Ekain el catálogo y los PDF autorizados para conciliar el corpus real.
3. **Probar el flujo con el equipo.** Seleccionar 20–30 artículos del corpus real. Proponer que dos personas codifiquen de forma independiente parte de la muestra y usar los desacuerdos para ajustar la guía. Evaluar páginas citadas, autorías y referencias resueltas, recuentos, pertinencia de pasajes y traducciones. Acordar con Ekain qué resultados permiten ampliar el piloto.
4. **Ampliar funciones tras el piloto.** Contrastar dos o tres diccionarios originales de Prospéro sobre los mismos textos, revisar coincidencias y omisiones, y verificar las exportaciones con Pajek. Cada red indicará qué representan sus nodos, vínculos y pesos. Ensayar búsquedas periódicas en fuentes académicas e institucionales y presentar novedades para selección humana.
5. **Preparar la transferencia.** Probar informes institucionales con pregunta acordada, referencias, corpus, filtros, versión e identificador de consulta. La entrega requiere aprobación científica. La apertura a terceros queda condicionada a permisos documentales, privacidad, recursos de mantenimiento y alojamiento acordado. El prototipo se ejecutará en el entorno local de acceso restringido.

### Aceptación de la primera demostración

- Dos archivos de una misma obra cuentan como una publicación. Un catálogo importado dos veces mantiene el mismo total.
- Una obra publicada en 2022 e incorporada en 2024 aparece con el filtro de publicaciones 2000–2022.
- Cada afirmación factual de la respuesta remite a un pasaje que puede abrirse en la página correspondiente. Una consulta con evidencia insuficiente indica qué queda sin resolver.
- El recuento de citas muestra publicaciones únicas, denominador y cobertura. Los casos ambiguos quedan visibles como pendientes de revisión.
- La corrección o el rechazo de una anotación conserva la decisión anterior y el fragmento original.
- El recorrido se verifica en la interfaz local y los resultados de la regresión se registran junto con las limitaciones. La validación científica se documenta al contrastar la muestra real con el equipo.

## Decisiones pendientes con Ekain

- Confirmar qué versión del catálogo sirve de referencia, resolver la discrepancia del apéndice y acordar qué PDF pueden procesarse y consultarse.
- Revisar variables, cardinalidades y criterios de codificación. Acordar qué distingue una mención, un uso de concepto y un marco estructurante.
- Elegir la muestra, quién codifica y revisa, qué preguntas servirán de referencia y cómo se evaluarán los desacuerdos.
- Confirmar versiones y permisos de los diccionarios de Prospéro, requisitos de exportación, copias de seguridad y condiciones para una eventual apertura.

El [plan de adaptación](PLAN_ADAPTACION_OBSERVATORIO.md) define el primer incremento de conciliación y cómo se comprobará el recorrido desde una respuesta hasta la página original.
