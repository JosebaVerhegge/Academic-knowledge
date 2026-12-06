# Academic Knowledge

Plataforma de inteligencia académica local-first. Primera especialización: sociología del deporte. El núcleo será extensible a sociología general y otras disciplinas.

**Estado: 0.9.0 — conocimiento académico con evidencias múltiples y generación asistida local opcional.** Prototipo de uso individual. Las pruebas integradas de V0.7–0.9, el navegador y los modelos reales requieren validación.

## Qué funciona

- Importación individual y por carpetas de PDF con texto.
- Conservación local del original por SHA-256 y deduplicación exacta.
- Metadatos básicos del PDF (no equivalen a metadatos bibliográficos verificados).
- Indexación textual por página, búsqueda BM25 insensible a acentos y acceso al fragmento y al PDF original.
- Persistencia SQLite y manejo de errores por documento.
- Extracción bibliográfica opcional mediante GROBID local o importación de TEI XML.
- Referencias cruzadas por DOI, candidatos por título y citas con contexto y páginas cuando GROBID las proporciona.
- Historial de extracciones y migración automática del esquema SQLite v1/v2/v3/v4/v5/v6 a v7.
- Procesamiento bibliográfico por lotes, reanudable y sin repetir documentos completados.
- Motor de indexación semántica local, búsqueda híbrida y similitud entre publicaciones (requiere modelo opcional).
- Evaluación reproducible de búsqueda con relevancia anotada por investigadores.
- Revisión humana de referencias versionada, redes de citas, cocitación y acoplamiento bibliográfico interno; cobertura y distribución temporal.
- Sin llamadas a APIs de IA de pago; la búsqueda textual funciona sin modelo.
- Interfaz web local: biblioteca, importación de un PDF, búsqueda, lectura, revisión de enlaces, grafo SVG y tablas bibliométricas.

## Instalación local

Python 3.11 o superior, con SQLite FTS5 disponible. Desde la raíz del repositorio:

    python -m venv .venv

Activar el entorno virtual (Windows PowerShell: .venv\Scripts\Activate.ps1; Linux/macOS: source .venv/bin/activate).

    python -m pip install -e .
    ak init
    ak import /ruta/a/los/articulos
    ak list
    ak search "capital social"
    ak page ID_DEL_DOCUMENTO 2

Los comandos devuelven JSON. Para una ubicación distinta de data/, usar ak --library /ruta/privada antes del subcomando. El número de página es la posición física del PDF (1-based), no la numeración impresa.

La instalación puede necesitar Internet para descargar dependencias gratuitas. La biblioteca básica y la importación TEI no requieren red; GROBID necesita únicamente una conexión al servicio local. No subir artículos, datos extraídos ni bases de datos a GitHub. Hacer copia de seguridad de la carpeta de biblioteca completa con el proceso detenido.

## Interfaz web local

    ak web

Abrir http://127.0.0.1:8765 en el navegador (usar la dirección numérica, no localhost). Para detener el servidor, Ctrl+C. Se puede seleccionar otra biblioteca con ak --library data/pilot web y otro puerto con ak web --port 8766. Si se ha instalado e indexado el modelo local, ak web --model models/multilingual-e5-small habilita los otros modos de búsqueda.

La interfaz permite importar PDF uno a uno, encontrar texto por página, abrir el original con el visor PDF del navegador, revisar enlaces internos, explorar una red de hasta 30 nodos (la tabla contiene todos los enlaces) y exportar el grafo JSON. El enriquecimiento GROBID, la importación masiva y la creación del índice E5 siguen en la CLI. El módulo Investigar permite organizar el trabajo por proyectos.

La interfaz no instala Node.js, CDN ni dependencias web adicionales. El servidor escucha exclusivamente en 127.0.0.1 y verifica Host, origen y token de formulario. No debe publicarse ni conectarse a un proxy externo: no hay autenticación multiusuario ni aislamiento de PDF hostiles. Solo procesar PDF de confianza. No ejecutar operaciones de escritura simultáneamente desde otros procesos. El PDF se comprueba por SHA-256 antes de servirlo. El acceso a la página física depende del soporte del visor del navegador.

## Bibliografía y referencias cruzadas

Instalar GROBID localmente siguiendo su [documentación oficial](https://grobid.readthedocs.io/en/latest/Grobid-service/) y exponer el servicio únicamente en el equipo local (127.0.0.1, puerto 8070 por defecto). Es opcional: también se pueden importar extracciones TEI XML previamente obtenidas.

    ak enrich ID_DEL_DOCUMENTO
    ak enrich ID_DEL_DOCUMENTO --tei /ruta/privada/article.tei.xml
    ak references ID_DEL_DOCUMENTO
    ak history ID_DEL_DOCUMENTO
    ak references ID_DEL_DOCUMENTO --run 1
    ak links
    ak bibliography-status
    ak enrich-pending --limit 50

El adaptador no usa un servidor remoto, no sigue redirecciones y desactiva la consolidación externa de GROBID de metadatos, citas y financiadores. El despliegue de GROBID debe mantenerse local y, si el corpus lo exige, sin acceso saliente a Internet.

La extracción se versiona y conserva el XML original dentro de la biblioteca privada. El comando links cruza las extracciones activas, no los nombres de archivo. Estados: doi_match (DOI único coincidente), candidate (título normalizado coincidente, sin conflictos conocidos de DOI, año o apellido), ambiguous (varios candidatos) y unresolved (sin candidato). Ninguno implica verificación humana. No se asigna una página cuando no existen coordenadas válidas. Un TEI aportado manualmente queda identificado como tal; su correspondencia con el PDF debe verificarse.

El comando enrich-pending selecciona solo documentos sin extracción activa y confirma cada documento por separado. Los errores se devuelven en JSON y los documentos fallidos siguen pendientes; ejecutar de nuevo para reintentar. No sustituye una extracción activa manualmente revisada. Antes de actualizar una biblioteca existente, realizar una copia de seguridad completa. La migración hasta v5 se ha comprobado con datos sintéticos en versiones anteriores. Los esquemas v6 y v7 son aditivos; su integración completa está pendiente de ejecución.

## Búsqueda semántica local (opcional)

Instalar la dependencia opcional:

    python -m pip install -e ".[semantic]"

Descargar previamente el modelo [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) (licencia MIT) desde una fuente de confianza, por ejemplo con la CLI gratuita de Hugging Face:

    hf download intfloat/multilingual-e5-small --local-dir models/multilingual-e5-small --include "*.json" "model.safetensors" "*.model" "*.txt"

Conservar el modelo en una carpeta local independiente. La aplicación no descarga modelos: exige una carpeta explícita con módulos, pesos safetensors y tokenizador. El adaptador usa CPU, modo offline y trust_remote_code=False. Se registran las huellas SHA-256 de los archivos del modelo y las versiones de las dependencias para impedir mezclar vectores de modelos incompatibles. Cambiar de modelo o de versiones exige reindexar. La instalación y descarga iniciales requieren Internet, pero las búsquedas posteriores no.

    ak index --model models/multilingual-e5-small --limit 100
    ak index --model models/multilingual-e5-small
    ak index-status --model models/multilingual-e5-small
    ak search "identidad colectiva" --mode semantic --model models/multilingual-e5-small
    ak search "capital social" --mode hybrid --model models/multilingual-e5-small
    ak related ID_DEL_DOCUMENTO --model models/multilingual-e5-small

El índice confirma cada página por separado y omite las ya procesadas para la misma huella. Los fragmentos conservan página y offsets de caracteres dentro del texto extraído. Las páginas sin texto no generan vectores. La cobertura incluye páginas sin texto procesadas; no equivale a cobertura textual. La recuperación semántica usa similitud coseno exacta por fragmento, agrupada por página; la híbrida usa fusión de rangos recíprocos (RRF, k=60), no compara puntuaciones BM25 y coseno directamente. Related usa centroides de fragmentos por documento; no indica citación ni apoyo a una afirmación. Los rankings son relativos y pueden incluir resultados poco pertinentes. Esta implementación está destinada al piloto: los vectores se recorren de forma lineal y todavía no se ha medido la escala.

## Evaluación científica de recuperación

Preparar un JSON privado con consultas y páginas pertinentes identificadas manualmente. Formato (sustituir el identificador de ejemplo por uno real de la biblioteca):

    [
      {
        "query": "identidad colectiva en el fútbol",
        "relevant_pages": [
          {"document_id": "ID_DEL_DOCUMENTO", "page_number": 2}
        ]
      }
    ]

Usar los mismos juicios de relevancia para cada modo, sin modificar el corpus ni el modelo durante la comparación:

    ak evaluate corpus/queries.json --k 10 --mode text
    ak evaluate corpus/queries.json --k 10 --mode semantic --model models/multilingual-e5-small
    ak evaluate corpus/queries.json --k 10 --mode hybrid --model models/multilingual-e5-small

Devuelve proporción de consultas con al menos un resultado pertinente, MRR@k, recuperación de páginas etiquetadas y resultados por consulta. La recuperación medida se limita a las páginas anotadas, no a la totalidad de la literatura. No subir las anotaciones privadas a GitHub.

## Redes bibliométricas y revisión

    ak links
    ak review-reference ID_ORIGEN b0 accept --target ID_DESTINO --note "Referencia comprobada en el original"
    ak review-reference ID_ORIGEN b0 reject --note "No corresponde a una publicación interna"
    ak review-reference ID_ORIGEN b0 reset --note "Reabrir la revisión"
    ak review-history ID_ORIGEN
    ak graph
    ak graph --include-doi

Las decisiones se conservan como eventos y se vinculan a las versiones exactas de las extracciones de origen y destino. La aceptación queda obsoleta al cambiar la extracción del destino; no se aplica a una nueva extracción del origen. El rechazo descarta la referencia como enlace interno, no elimina el texto original. Reset devuelve la referencia a su estado automático. La confirmación humana es una declaración del investigador, no una certificación del sistema.

El grafo predeterminado incluye únicamente enlaces aceptados; --include-doi agrega coincidencias DOI únicas no revisadas, con etiqueta explícita. Los candidatos por título y las ambigüedades nunca se incorporan automáticamente. Cada enlace conserva los identificadores de sus referencias y revisiones. Cocitación = dos trabajos citados por el mismo documento; acoplamiento = dos trabajos que citan el mismo documento. Los pesos cuentan documentos distintos, no menciones repetidas. Ambas métricas se limitan a enlaces internos incluidos; la literatura externa no se cuenta. Los grados de entrada y salida y las fechas describen el corpus, no la calidad de una obra. El resultado JSON se puede guardar para otras visualizaciones.

## Corpus piloto

[Catálogo y protocolo](evaluation/pilot/README.md): 13 publicaciones de acceso abierto y cuatro controles positivos de citación publicados. Todavía no importados: el entorno no pudo descargar los PDF. Usar una biblioteca local separada para las pruebas.

## Investigar: proyectos y evidencias

En la interfaz local (ak web), abre Investigar y crea un proyecto con título, pregunta y descripción. Añade publicaciones a su colección desde el proyecto o el lector. Desde el lector puedes copiar un fragmento exacto de una página, añadir una interpretación personal y una etiqueta temática. El motor conserva el documento, página física, offsets de caracteres y huella SHA-256 del texto extraído. Rechaza citas inexistentes, duplicadas o ambiguas: amplía el contexto si un fragmento aparece varias veces. La coincidencia con el texto extraído no equivale a comprobación visual del PDF ni a validación científica. Si cambia la extracción, el fragmento original se conserva y se marca como obsoleto.

Las notas son aportaciones independientes del investigador. Las consultas guardadas registran texto y modo y se pueden volver a ejecutar sobre el corpus actual; todavía no son resultados congelados ni búsquedas restringidas a la colección. Se puede exportar el proyecto completo en JSON y su colección bibliográfica en RIS. El RIS usa metadatos estructurados disponibles, sin inventar autores, años o tipos de publicación (tipo GEN); revisarlos antes de citarlos. Las exportaciones son privadas. La primera versión permite añadir registros; todavía no permite editar, eliminar ni archivar proyectos, notas o evidencias.

## Conocimiento: vocabulario, afirmaciones y relaciones

Importar el perfil inicial de sociología del deporte:

    ak knowledge-import-profile domains/sports_sociology.json

El perfil contiene 29 términos de partida, no definiciones o resultados científicos validados. Las importaciones son aditivas y registran la versión y huella del perfil; modificar un perfil requiere una versión nueva. El idioma de los términos viene indicado por seed_language; --language elige el nombre localizado de la disciplina, no traduce los términos. Se pueden incorporar otras disciplinas sin cambiar el esquema.

Desde ak web, entrar en Explorar → Explorar conceptos, teorías y argumentos, o desde un proyecto en Investigar. Se pueden añadir disciplinas, términos y variantes lingüísticas explícitas. Términos de igual nombre se distinguen por disciplina, categoría, idioma y contexto: no se fusionan autores o definiciones automáticamente. La búsqueda de vocabulario localiza nombres y variantes por coincidencia normalizada de mayúsculas y espacios.

Primero guardar evidencias textuales en un proyecto. Después, formular definiciones, argumentos, hipótesis, resultados, críticas o métodos con atribución opcional y un fragmento de origen obligatorio. También se pueden proponer relaciones entre términos y entre argumentos del mismo proyecto. Las relaciones científicas son interpretaciones del investigador, no inferencias automáticas. Revisar los dos argumentos antes de aceptar una relación argumentativa. Cada revisión conserva su justificación; un cambio de extracción invalida la fuente y el descarte de un argumento invalida las relaciones revisadas que dependen de él. El texto exacto de una cita se refiere a la extracción, no a una comprobación visual del PDF. Revisada significa aceptada por el investigador, no científicamente demostrada.

Exportación JSON privada desde la interfaz o con:

    ak knowledge-export

El prototipo permite crear registros, variantes y revisiones. Todavía no permite modificar o eliminar términos y afirmaciones, extraer conocimiento de todo el corpus automáticamente ni visualizar un grafo semántico. La comparación de argumentos se limita a un proyecto. El catálogo de términos es compartido por toda la biblioteca.

## Analítica del conocimiento y menciones literales

Desde Analizar → Analítica del conocimiento (o desde Conocimiento), filtrar por proyecto y disciplina. La matriz cruza términos y años de publicación; cuenta documentos distintos, afirmaciones y evidencias por separado. El denominador de publicaciones corresponde a la biblioteca o colección seleccionada, no a una estimación de la disciplina completa. Los años desconocidos se mantienen como tales. Por defecto solo se incluyen afirmaciones aceptadas con fuentes vigentes; opcionalmente se pueden incluir candidatas. Las rechazadas, obsoletas y relaciones no cuentan como afirmaciones.

La coocurrencia mide publicaciones compartidas por dos términos codificados (hasta 50 términos observados, ordenados por número de publicaciones); no mide causalidad, influencia o acuerdo entre autores. El comparador muestra las afirmaciones, fragmentos y enlaces al original de dos conceptos. Permite comparar también términos de disciplinas distintas dentro de la biblioteca o de un mismo proyecto.

Al seleccionar un término en la matriz se pueden buscar sus etiquetas y variantes literalmente en las páginas extraídas, sin IA. La búsqueda conserva offsets, fragmento, huella de página y candidatos; si una etiqueta corresponde a varios conceptos se muestra la ambigüedad. No escribe afirmaciones ni relaciones. Distingue acentos y utiliza coincidencias de palabras completas o frases con espacios flexibles, sin normalización semántica. Se exploran páginas por lotes de hasta 1.000, con un máximo de 500 menciones mostradas; se indica la truncación y el cursor del siguiente lote. No es una medición exhaustiva de frecuencia ni prueba de ausencia de un concepto.

Comandos equivalentes, con identificadores de términos obtenidos mediante knowledge-export:

    ak knowledge-analyze --domain sports_sociology
    ak knowledge-analyze --project 1 --include-candidates
    ak knowledge-compare 1 2 --project 1
    ak knowledge-mentions 1 --project 1 --page-limit 100 --hit-limit 200

El informe analítico se puede exportar a JSON. Los resultados incluyen información privada: no subirlos al repositorio de código. Este incremento no cambia el esquema v6 ni añade dependencias.

## Evidencias múltiples y propuestas asistidas

En Conocimiento, una afirmación conserva su evidencia primaria inmutable y admite evidencias complementarias del mismo proyecto. Añadir o retirar una fuente conserva el evento y su justificación, reabre la revisión y exige fuentes vigentes para aceptar de nuevo. Si cambia un argumento previamente revisado, las relaciones dependientes necesitan una nueva revisión aunque el argumento vuelva a aceptarse. Los informes distinguen publicaciones de origen (fuentes primarias), fragmentos de evidencia totales y publicaciones complementarias; estas últimas no incrementan artificialmente la cobertura de conceptos.

    ak knowledge-evidence 1 2 attach --note "Contexto adicional comprobado"
    ak knowledge-evidence 1 2 detach --note "Fuente no pertinente"

El nuevo comando knowledge-propose utiliza opcionalmente un modelo generativo local instalado en Ollama, p. ej. qwen3:4b (sujeto a validación). No instala ni descarga modelos automáticamente. No requiere cuentas ni claves de API. Consultar https://docs.ollama.com/faq y https://docs.ollama.com/api/generate. Tras descargar el modelo autorizado, configurar el servidor con OLLAMA_NO_CLOUD=1, reiniciarlo, verificar en sus registros que la nube está desactivada, bloquear el acceso saliente a Internet y mantener la escucha local. El indicador --offline-confirmed declara que el investigador comprobó esta configuración; la aplicación no puede certificar el cortafuegos de otro proceso.

    ak knowledge-propose 1 2 3 --model qwen3:4b --offline-confirmed

Selecciona un identificador de término y entre 1 y 8 identificadores de evidencias del mismo proyecto, con un máximo total de 8.000 bytes UTF-8 de citas. Los identificadores se obtienen del JSON de conocimiento/proyecto. La API solo se consulta por loopback, no sigue redirecciones y exige un modelo GGUF instalado con etiqueta y huella SHA-256. Se comprueba la huella antes y después de generar y se rechazan resultados incompletos, campos inesperados, citas inexistentes y fuentes modificadas. El informe JSON conserva los fragmentos, identificadores, modelo, huella de entrada y versión de instrucciones. Las propuestas no se insertan en la base: el investigador debe revisar su contenido y crear manualmente las afirmaciones pertinentes. La existencia de un identificador de evidencia no demuestra que la fuente respalde la propuesta. No se garantiza precisión, ausencia de alucinaciones ni cobertura documental. El adaptador solo se ha probado mediante HTTP simulado; la compatibilidad y velocidad de Ollama/Qwen reales están pendientes.

## Verificación

    python -m unittest discover -s tests -v

29 pruebas locales superadas con PDF y TEI sintéticos y un codificador determinista de prueba, sin corpus privado, con Python 3.13.5, pypdf 5.9.0 y defusedxml 0.7.1. Se comprueban migraciones, regresiones, reanudación, separación de modelos, fragmentos, RRF, cálculo de métricas, revisión de referencias, obsolescencia y redes bibliométricas. La comunicación con GROBID se prueba mediante simulación HTTP. No se han ejecutado GROBID ni el modelo E5 real en este entorno; las pruebas sintéticas no acreditan calidad de recuperación multilingüe ni rendimiento.

V0.6: suite completa de 44 pruebas superada localmente (37 pruebas anteriores, incluida la integración de V0.5, y 7 nuevas). Se comprueba el flujo HTTP con biblioteca SQLite real y PDFs sintéticos, la migración v4→v5, la separación de colecciones, la trazabilidad, las evidencias obsoletas, la exportación y la protección de formularios. Se verifican los hashes de los archivos de código y pruebas antes de actualizar la rama principal. Sigue pendiente la validación visual en navegador real y la calidad sobre artículos académicos reales.

V0.7: ocho pruebas nuevas del motor de conocimiento ejecutadas satisfactoriamente con una base SQLite mínima y las funciones auxiliares de validación y huella reproducidas del proyecto. Se comprobó el hash del código y de las pruebas locales. Se añade una prueba HTTP de integración con Library, Projects y WebApp; esta prueba y la suite de regresión completa quedan pendientes de ejecución sobre el repositorio actualizado.

V0.8: seis pruebas nuevas del motor analítico y generación HTML ejecutadas localmente junto con las ocho de V0.7 (14/14). Se utilizó SQLite con fixtures mínimos y las funciones auxiliares de validación, huella y renderizado reproducidas del código real. Se comprobaron los hashes de analytics.py, analytics_web.py y test_analytics.py. Se añade una prueba HTTP/CLI con Library y Projects reales; su ejecución, la prueba HTTP de V0.7 y la suite integrada completa siguen pendientes porque no se pudo clonar el repositorio en el entorno de ejecución. No se afirma una validación de extremo a extremo.

V0.9: 23 pruebas específicas superadas localmente (14 anteriores y 9 nuevas), utilizando fixtures SQLite y auxiliares reproducidos. Pruebas de fuentes múltiples, revisión y dependencias, métricas, validación de JSON, cambios de fuente y adaptador HTTP Ollama simulado. Los hashes de los siete archivos de núcleo/analítica/pruebas probados se comprobaron antes del commit. Se añaden migración v6 a v7, comandos CLI y formularios, con prueba HTTP de integración pendiente. No se ha ejecutado el servicio Ollama real ni la suite completa sobre la rama integrada.

## Límites actuales

Solo PDF locales de confianza de hasta 64 MiB; no se admite cifrado, OCR ni desambiguación global de autores. La interfaz usa el visor PDF del navegador, no un lector integrado avanzado. Faltan edición y archivo de elementos de investigación, búsquedas restringidas a la colección, acoplamiento con obras externas, procesamiento generativo por lotes, importación asistida de propuestas, edición y visualización del conocimiento, y validación visual. El modelo E5 y GROBID reales requieren instalación y validación. El prototipo está pensado para un investigador y operaciones locales secuenciales; no es un servidor multiusuario. Las referencias sin DOI pueden tener pocos metadatos y generar candidatos incompletos. Las páginas sin texto se registran explícitamente. No exponer la CLI ni el lector de PDF como servicio público. No se ha medido el rendimiento con artículos reales.

## Plan

[Plan director y criterios de avance](docs/PLAN.md). El modelo disciplinar inicial es un borrador de configuración en domains/sports_sociology.json; puede importarse al vocabulario. No interviene todavía en el ranking documental.
