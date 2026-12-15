# Academic Knowledge

Plataforma de inteligencia académica local-first. Primera especialización: sociología del deporte. El núcleo será extensible a sociología general y otras disciplinas.

**Estado: 0.12.0 — lectura, investigación, informes, mapas y contexto por proyecto.** Aplicación local de uso individual en validación. La interfaz incluye Biblioteca, Proyectos, Conceptos y Análisis. La CLI confirma publicaciones y la búsqueda web permite seleccionar corpus y periodo. El lector admite fichas de estudios con evidencia por campo. La biblioteca piloto contiene **50 artículos, 723 páginas procesadas y 50 extracciones GROBID**, con E5 completo y Ollama local disponible. La regresión integrada tiene **149 pruebas superadas**. Hay 30 consultas de diagnóstico y la evaluación científica independiente de V1.0 sigue pendiente. Véase el [estado de la biblioteca piloto](evaluation/pilot/README.md).

## Qué funciona

- **Retomar investigación:** guardar un punto de lectura por proyecto, continuar desde la misma página, gestionar próximos pasos manuales y abrir fragmentos y notas recientes. [Uso y límites](docs/RETOMAR.md).

- **Conectar con mi biblioteca:** seleccionar una frase o párrafo en el lector, recuperar hasta cinco pasajes de otros artículos con E5 local, abrir el contexto resaltado y guardar la fuente exacta en un proyecto. Sin generación ni llamadas externas. [Uso, límites y evaluación](docs/CONEXIONES.md). Diagnóstico técnico: 20 selecciones, p95 de 0,357 s con modelo cargado; relevancia independiente aún pendiente.

- Importación individual y por carpetas de PDF con texto.
- Conservación local del original por SHA-256 y deduplicación exacta.
- Metadatos básicos del PDF (no equivalen a metadatos bibliográficos verificados).
- Indexación textual por página, búsqueda BM25 insensible a acentos y acceso al fragmento y al PDF original.
- Persistencia SQLite y manejo de errores por documento.
- Extracción bibliográfica opcional mediante GROBID local o importación de TEI XML.
- Referencias cruzadas por DOI, candidatos por título y citas con contexto y páginas cuando GROBID las proporciona.
- Historial de extracciones y migración automática de los esquemas SQLite 0–11 a v12.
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

El **Mapa de conceptos y argumentos** se abre desde la ficha de un concepto, desde **Proyecto → Mapa** o desde Análisis. Elige biblioteca o proyecto, concepto central y tipo de mapa. Por defecto utiliza relaciones revisadas; puedes incluir las pendientes y las que requieren volver a comprobar sus fuentes. Cada conexión abre su justificación, evidencia primaria, complementarias y páginas originales. Las flechas muestran el predicado registrado, no una relación inferida por similitud.

El dibujo muestra hasta 13 nodos y 30 relaciones para mantenerlo legible; la lista paginada y la exportación JSON conservan todas las relaciones de la selección. Los nodos se pueden abrir, y el fondo admite desplazamiento y zoom con ratón o teclado. En móvil se utilizan tarjetas equivalentes con enlaces a las fuentes. **Guardar mapa (.svg)** descarga una imagen autónoma con leyenda; **Exportar datos (.json)** conserva estados y fuentes. Si no existen relaciones registradas, el mapa lo indica y permite consultar la ficha o abrir las afirmaciones para crearlas. No añade relaciones ni modifica revisiones.

Cada proyecto dispone de **Informe**: una vista con diseño de lectura, índice, pregunta y alcance, conceptos utilizados, afirmaciones revisadas, pendientes, evidencias, bibliografía y cuaderno de trabajo. Los descartes se conservan en su propia sección. Las citas identifican el fragmento, la publicación y la página física; se distinguen fuentes primarias y complementarias, interpretaciones personales y fuentes modificadas. El informe no genera conclusiones ni acepta propuestas.

Desde el informe puedes **Descargar HTML**, **Imprimir / Guardar PDF** o descargar **Datos y trazabilidad · JSON**. El HTML conserva su diseño y sus enlaces internos sin conexión, con estilos para A4; los PDF originales no se incluyen. La exportación JSON contiene identificadores, huellas e historiales de revisión. La instantánea reúne los datos del proyecto de forma consistente y no modifica la biblioteca. Las fechas se muestran con el huso local del equipo y su desplazamiento UTC. Acceso directo: `/project-report?project=ID`.

Desde **Configuración → Revisar calidad del texto** puedes detectar páginas sin texto, nombres de glifos numéricos y caracteres ilegibles. La reparación de cifras muestra una vista previa, conserva el texto anterior y exige responsable, justificación y versión vigente. Invalida los vectores afectados y marca como obsoletos los fragmentos guardados de esas páginas; no cambia el PDF ni desplaza citas automáticamente. Después utiliza **Actualizar búsqueda por significado**. Esta versión no incorpora OCR automático.

Desde un proyecto, **Buscar en el proyecto** restringe los resultados a sus artículos antes de calcular los rankings textuales, semánticos o híbridos. Los filtros de año, autor y revista usan los metadatos bibliográficos disponibles. Las búsquedas guardadas conservan su ámbito y filtros; volver a guardar la misma consulta y modo actualiza esa especificación.

En **Proyecto → Propuestas de IA**, selecciona un concepto y entre uno y ocho fragmentos actuales. El modelo local genera propuestas y las conserva en una bandeja con fuentes, huella del modelo y de la entrada. Puedes editar, descartar o incorporar cada propuesta como afirmación candidata pendiente de revisión científica. Cada decisión conserva responsable, justificación e historial; una fuente modificada bloquea su incorporación. La bandeja permite exportar propuestas y decisiones a JSON privado.

La biblioteca abre con los artículos, filtros por título/autor y año, orden y **Añadir PDF**. La búsqueda en el contenido está siempre disponible en la cabecera; sus opciones permiten restringir por proyecto, año, autor y revista. En el lector, las pestañas **Lectura**, **Referencias**, **Datos del artículo** y **Estudios** separan tareas. Selecciona texto y pulsa **Guardar selección**, elige proyecto y **Guardar fragmento**: el artículo se incorpora al proyecto y permaneces en la misma página. El proyecto se mantiene al navegar y se selecciona automáticamente cuando solo existe uno. Los errores conservan los campos; los borradores se recuperan dentro de la misma pestaña del navegador durante hasta ocho horas. Los borradores del navegador no son una copia de seguridad. La captura manual funciona sin JavaScript. La selección asistida pertenece al texto extraído, no al visor PDF externo.

En **Artículo → Estudios** puedes crear una ficha por estudio. El piloto incluye población, metodología y resultado principal. Cada valor necesita una cita literal y la página física del PDF. Los campos vacíos quedan pendientes. Al confirmar, la ficha se guarda en la biblioteca con el nombre de quien la revisó. Las correcciones conservan las versiones anteriores. Si cambia el texto de una página, la cita se marca para revisión.

Para probar con Codex, descarga la plantilla JSON del PDF desde **Cargar propuesta de Codex**. Pídele que complete `label` y los campos de `fields` con `value`, `page` y `quote` a partir del texto extraído, y que use `null` para los campos sin evidencia. Conserva `version` y `document_id`. Pega la respuesta y pulsa **Revisar propuesta**. Comprueba los valores y sus citas en el formulario y pulsa **Confirmar y guardar ficha** cuando esté lista. La vista previa comprueba que la cita aparece una sola vez en la página indicada. La aplicación guarda la ficha al confirmar.

    ak web

En el equipo Windows configurado para este proyecto se pueden arrancar los componentes ya instalados y la biblioteca piloto con:

```powershell
.\scripts\start-local.ps1
```

Requiere Docker Desktop en ejecución y la configuración local descrita en el [plan](docs/PLAN.md#activación-de-componentes-y-primer-piloto-real). Abre `http://127.0.0.1:8765`. Habilita los tres modos de búsqueda con E5, la bandeja de propuestas con Qwen3 y usa `data/pilot`, separada de las bibliotecas sintéticas. Comprueba las dos reglas de aislamiento de Ollama antes de configurar la generación. La interfaz queda en segundo plano y sus registros se guardan en `artifacts/web-8765-*.log`. Para detenerla, ejecutar `.\scripts\stop-local.ps1`; los servicios auxiliares permanecen activos. Con `start-local.ps1 -Foreground` se mantiene en la terminal y Ctrl+C la detiene. No descarga modelos ni artículos al arrancar.

Abrir http://127.0.0.1:8765 en el navegador (usar la dirección numérica, no localhost). Para detener el servidor, Ctrl+C. Se puede seleccionar otra biblioteca con ak --library data/pilot web y otro puerto con ak web --port 8766. Si se ha instalado e indexado el modelo local, ak web --model models/multilingual-e5-small habilita los otros modos de búsqueda.

La interfaz permite importar PDF uno a uno, leer por página, abrir el original, guardar fragmentos, consultar referencias por grupos de 20 y revisar enlaces internos. Los datos bibliográficos y su historial se consultan aparte. **Proyectos** reúne artículos, fragmentos, notas y afirmaciones en pestañas. Se pueden editar, archivar y restaurar proyectos con historial y protección frente a formularios desactualizados. **Configuración y ayuda** concentra los servicios locales, las copias de seguridad y la actualización explícita del índice E5; los artículos sin bibliografía pueden procesarse desde su pestaña de referencias o datos. La importación masiva sigue disponible por CLI.

La interfaz no instala Node.js, CDN ni dependencias web adicionales. El servidor escucha exclusivamente en 127.0.0.1 y verifica Host, origen y token de formulario. No debe publicarse ni conectarse a un proxy externo: no hay autenticación multiusuario ni aislamiento de PDF hostiles. Solo procesar PDF de confianza. No ejecutar operaciones de escritura simultáneamente desde otros procesos. El PDF se comprueba por SHA-256 antes de servirlo. El acceso a la página física depende del soporte del visor del navegador.

## Diagnóstico de catálogo y PDF

Con el extra opcional `catalog` se puede revisar un XLSX antes de importar. El comando admite PDF sueltos o directorios y puede comparar también con una biblioteca existente.

    python -m pip install -e ".[catalog]"
    ak catalog-diagnose "data/observatorio/catalogo.xlsx" --pdf "data/observatorio/pdfs"
    ak --library "data/pilot" catalog-diagnose "data/observatorio/catalogo.xlsx" --with-library

Busca una hoja `Publicaciones` o usa la única hoja del libro. Se puede seleccionar otra con `--sheet` y especificar la fila de cabecera con `--header-row`. Reconoce `Título` o `Title` y, cuando están, ID, año, DOI y archivo asociado. Se puede repetir `--pdf` para añadir rutas. Si solo se aporta el Excel, revisa sus filas e IDs sin afirmar qué PDF faltan.

La salida JSON identifica las celdas de origen, los IDs y DOI repetidos, las copias con el mismo SHA-256, las coincidencias por DOI y los candidatos por título o nombre de archivo. Los PDF sueltos se comparan por nombre y metadatos embebidos. Para una biblioteca existente se prefiere la bibliografía activa. Los conflictos y las coincidencias ambiguas quedan para revisión. Si encuentra filas inválidas o archivos ilegibles, devuelve el informe con código de salida 1. El diagnóstico abre la base en modo de solo lectura y deja el libro y los PDF de origen intactos. Conservar la salida en almacenamiento privado si contiene datos del catálogo.

## Publicaciones y corpus

Cada publicación puede reunir varios PDF ya importados y pertenecer a varios corpus. Las publicaciones sin PDF también pueden constar en un corpus. El esquema SQLite 11 añade estas relaciones. Los IDs de documento y sus páginas, extracciones y anotaciones se conservan al migrar. Antes de abrir una biblioteca de trabajo existente con la nueva versión, conservar una copia completa.

Después de revisar el diagnóstico, preparar un lote JSON con las decisiones confirmadas. Usar un nombre estable para el catálogo y su identificador de registro. Sustituir los SHA-256 de ejemplo por los IDs que devuelve `ak import` o `ak list` en la biblioteca de trabajo.

```json
{
  "catalog": "observatorio",
  "publications": [
    {
      "external_id": "PUB-001",
      "title": "Una publicación revisada",
      "year": 2022,
      "documents": ["aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"]
    },
    {
      "external_id": "PUB-002",
      "title": "Una publicación con PDF pendiente"
    }
  ]
}
```

El DOI es opcional. Se reutiliza una publicación mediante el mismo catálogo e ID o un DOI normalizado compatible. El vínculo con cada archivo se confirma explícitamente en el lote. Si un PDF ya pertenece a otra obra o la identidad contradice los metadatos registrados, se rechaza el lote completo. Repetir un lote válido conserva sus IDs y recuentos.

```powershell
ak --library "data/observatorio/biblioteca" corpus-apply "piloto" "data/observatorio/lote-revisado.json"
ak --library "data/observatorio/biblioteca" corpus-show "piloto" --year-from 2000 --year-to 2022
ak --library "data/observatorio/biblioteca" search "educación" --corpus "piloto" --year-to 2022
```

`corpus-show` cuenta obras, documentos vinculados y obras sin documentos. Los límites son inclusivos y se aplican al año de publicación registrado. Una obra de año desconocido figura en el corpus completo y queda fuera al aplicar un límite de año. `search` restringe los documentos antes de recuperar pasajes en los modos textual, semántico e híbrido. Los resultados pueden incluir pasajes de varios PDF de la misma obra.

En la interfaz local, **Biblioteca → Buscar en corpus** abre el buscador con selección de corpus y años de publicación. La cobertura indica las publicaciones del corpus y el periodo, las que tienen texto disponible para buscar y los PDF incluidos en la búsqueda. Cada pasaje identifica su publicación, archivo y página. Se puede abrir el lector o ir directamente a la página física del PDF original. Al guardar la búsqueda en un proyecto se conservan el corpus y los filtros para volver a ejecutarla.

En este equipo, la biblioteca sintética de demostración está en `data/observatorio/demostracion-web`. Para abrirla en local:

```powershell
.\.venv\Scripts\ak.exe --library "data/observatorio/demostracion-web" web --port 8766
```

La búsqueda «educación antidopaje» con el periodo 2000–2022 devuelve dos pasajes de una misma publicación. Con 2024 como año inicial y final se recupera una publicación diferente. Los artículos y pasajes de esa biblioteca son sintéticos.

## Bibliografía y referencias cruzadas

Desde el lector, **Corregir datos bibliográficos y consultar historial** permite corregir título, año, DOI, revista y autoría después de una extracción bibliográfica. Marca solo los campos que quieras cambiar e indica responsable y justificación. Cada corrección crea una versión nueva y conserva la anterior y el PDF. Un campo marcado vacío elimina su valor, salvo el título; los autores se introducen uno por línea como `nombre | apellidos`. Si cambió la versión mientras tenías abierto el formulario, recarga antes de guardar. Las revisiones de enlaces dependientes de la versión anterior necesitan nueva revisión. El historial muestra los cambios documentados; no acredita su exactitud científica.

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

El comando enrich-pending selecciona solo documentos sin extracción activa y confirma cada documento por separado. Los errores se devuelven en JSON y los documentos fallidos siguen pendientes; ejecutar de nuevo para reintentar. No sustituye una extracción activa manualmente revisada. Antes de actualizar una biblioteca existente, realizar una copia de seguridad completa. Las migraciones desde las versiones de esquema 0–7 se han comprobado con fixtures, incluida su integración HTTP; todavía requieren validación con bibliotecas históricas reales.

## Curación bibliográfica con historial

Desde el lector de un artículo, abrir **Corregir datos bibliográficos y consultar historial**. Marcar los campos que se quieran cambiar, indicar responsable y justificar la corrección con su fuente. Los campos no marcados se conservan; marcar autoría y dejarla vacía borra sus autores. Una corrección crea otra versión TEI (`supplied_tei`), conserva la extracción anterior y exige que la versión de partida siga activa. Las revisiones de citas afectadas quedan pendientes de nueva revisión.

Desde la terminal, guardar un JSON con los campos que se quieran cambiar (`title`, `authors`, `year`, `doi`, `venue`). Cada autor tiene `given` y `family`; `year: null`, `doi: ""` y `authors: []` expresan borrados explícitos. Por ejemplo:

```json
{"year": 2023, "authors": [{"given": "Ana María", "family": "Pérez García"}]}
```

```text
ak --library data/pilot references ID_DEL_DOCUMENTO
ak --library data/pilot metadata-correct ID_DEL_DOCUMENTO cambios.json --expected-run VERSION_ACTIVA --reviewer "Responsable" --note "Datos cotejados con el PDF, página física 1"
ak --library data/pilot history ID_DEL_DOCUMENTO
```

Biblioteca y resultados textuales/semánticos usan los títulos bibliográficos activos. Los originales, textos por página y vectores no se modifican. El registro conserva responsable declarado, justificación, cambios, versión previa y huella del TEI de origen; no autentica la identidad del responsable ni valida afirmaciones científicas.

El piloto ampliado tiene 50 registros con correcciones asistidas documentadas, 50 años y 49 DOI. Se conservan las extracciones originales y las versiones previas. Siguen pendientes la revisión humana, una discrepancia Yeni/Yeny y la confirmación de un enlace de citación con apellidos discrepantes. Se corrigieron los glifos numéricos de tres PDF con historial y reindexación; las cifras siguen requiriendo contraste humano con el original. Véase el [registro del piloto](evaluation/pilot/README.md).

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

[Catálogo y protocolo](evaluation/pilot/README.md): 54 publicaciones seleccionadas y 50 PDF importados en `data/pilot`, con 723 páginas procesadas, enriquecimiento GROBID e índice E5 completos. Una página está en blanco; se repararon los glifos numéricos de tres PDF conservando el texto anterior. Cuatro PDF del catálogo inicial siguen pendientes de descarga. Las 30 consultas de diagnóstico previas a la reparación se conservan como medición histórica; los controles de citas y la relevancia científica todavía necesitan evaluación independiente.

## Proyectos y evidencias

En la interfaz local (ak web), abre Proyectos y crea un proyecto con título, pregunta y descripción. Añade publicaciones a su colección desde el proyecto o el lector. Desde el lector puedes copiar un fragmento exacto de una página, añadir una interpretación personal y una etiqueta temática. El motor conserva el documento, página física, offsets de caracteres y huella SHA-256 del texto extraído. Rechaza citas inexistentes, duplicadas o ambiguas: amplía el contexto si un fragmento aparece varias veces. La coincidencia con el texto extraído no equivale a comprobación visual del PDF ni a validación científica. Si cambia la extracción, el fragmento original se conserva y se marca como obsoleto.

Las notas son aportaciones independientes del investigador. Las consultas guardadas registran texto y modo y se pueden volver a ejecutar sobre el corpus actual; conservan el ámbito original (biblioteca completa o proyecto) y los filtros; no son resultados congelados. Se puede exportar el proyecto completo en JSON y su colección bibliográfica en RIS. El RIS usa metadatos estructurados disponibles, sin inventar autores, años o tipos de publicación (tipo GEN); revisarlos antes de citarlos. Las exportaciones son privadas. Los proyectos se pueden editar, archivar y restaurar con historial. Las notas y evidencias siguen siendo registros añadidos; no se eliminan ni editan en este incremento.

## Conocimiento: vocabulario, afirmaciones y relaciones

Importar el perfil inicial de sociología del deporte:

    ak knowledge-import-profile domains/sports_sociology.json

El perfil contiene 29 términos de partida, no definiciones o resultados científicos validados. Las importaciones son aditivas y registran la versión y huella del perfil; modificar un perfil requiere una versión nueva. El idioma de los términos viene indicado por seed_language; --language elige el nombre localizado de la disciplina, no traduce los términos. Se pueden incorporar otras disciplinas sin cambiar el esquema.

Desde ak web, entrar en Conceptos, o desde la pestaña Afirmaciones de un proyecto. Se pueden añadir disciplinas, términos y variantes lingüísticas explícitas. Términos de igual nombre se distinguen por disciplina, categoría, idioma y contexto: no se fusionan autores o definiciones automáticamente. La búsqueda de vocabulario localiza nombres y variantes por coincidencia normalizada de mayúsculas y espacios.

Primero guardar evidencias textuales en un proyecto. Después, formular definiciones, argumentos, hipótesis, resultados, críticas o métodos con atribución opcional y un fragmento de origen obligatorio. También se pueden proponer relaciones entre términos y entre argumentos del mismo proyecto. Las relaciones científicas son interpretaciones del investigador, no inferencias automáticas. Revisar los dos argumentos antes de aceptar una relación argumentativa. Cada revisión conserva su justificación; un cambio de extracción invalida la fuente y el descarte de un argumento invalida las relaciones revisadas que dependen de él. El texto exacto de una cita se refiere a la extracción, no a una comprobación visual del PDF. Revisada significa aceptada por el investigador, no científicamente demostrada.

Exportación JSON privada desde la interfaz o con:

    ak knowledge-export

El prototipo permite crear registros, variantes y revisiones. Todavía no permite modificar o eliminar términos y afirmaciones, extraer conocimiento de todo el corpus automáticamente ni visualizar un grafo semántico. La comparación de argumentos se limita a un proyecto. El catálogo de términos es compartido por toda la biblioteca.

## Analítica del conocimiento y menciones literales

Desde Análisis → Conceptos, filtrar por proyecto y disciplina. La matriz cruza términos y años de publicación; cuenta documentos distintos, afirmaciones y evidencias por separado. El denominador de publicaciones corresponde a la biblioteca o colección seleccionada, no a una estimación de la disciplina completa. Los años desconocidos se mantienen como tales. Por defecto solo se incluyen afirmaciones aceptadas con fuentes vigentes; opcionalmente se pueden incluir candidatas. Las rechazadas, obsoletas y relaciones no cuentan como afirmaciones.

La coocurrencia mide publicaciones compartidas por dos términos codificados (hasta 50 términos observados, ordenados por número de publicaciones); no mide causalidad, influencia o acuerdo entre autores. El comparador muestra las afirmaciones, fragmentos y enlaces al original de dos conceptos. Permite comparar también términos de disciplinas distintas dentro de la biblioteca o de un mismo proyecto.

Al seleccionar un término en la matriz se pueden buscar sus etiquetas y variantes literalmente en las páginas extraídas, sin IA. La búsqueda conserva offsets, fragmento, huella de página y candidatos; si una etiqueta corresponde a varios conceptos se muestra la ambigüedad. No escribe afirmaciones ni relaciones. Distingue acentos y utiliza coincidencias de palabras completas o frases con espacios flexibles, sin normalización semántica. Se exploran páginas por lotes de hasta 1.000, con un máximo de 500 menciones mostradas; se indica la truncación y el cursor del siguiente lote. No es una medición exhaustiva de frecuencia ni prueba de ausencia de un concepto.

Comandos equivalentes, con identificadores de términos obtenidos mediante knowledge-export:

    ak knowledge-analyze --domain sports_sociology
    ak knowledge-analyze --project 1 --include-candidates
    ak knowledge-compare 1 2 --project 1
    ak knowledge-mentions 1 --project 1 --page-limit 100 --hit-limit 200

El informe analítico se puede exportar a JSON. Los resultados incluyen información privada: no subirlos al repositorio de código. Este incremento no cambia el esquema v6 ni añade dependencias.

## Evidencias múltiples y propuestas asistidas

La interfaz añade una bandeja persistente por proyecto, descrita arriba. Fuera del script de este equipo, la generación web se habilita explícitamente con `ak web --ollama-model qwen3:4b --ollama-offline-confirmed` tras comprobar el aislamiento del servicio. Sin esas opciones, las propuestas guardadas se pueden consultar y revisar, pero no generar otras nuevas. La llamada de generación puede tardar varios minutos y la interfaz espera su finalización; no hay una cola de trabajos en segundo plano. Los comandos siguientes conservan su comportamiento de exportación sin insertar afirmaciones.

En Conocimiento, una afirmación conserva su evidencia primaria inmutable y admite evidencias complementarias del mismo proyecto. Añadir o retirar una fuente conserva el evento y su justificación, reabre la revisión y exige fuentes vigentes para aceptar de nuevo. Si cambia un argumento previamente revisado, las relaciones dependientes necesitan una nueva revisión aunque el argumento vuelva a aceptarse. Los informes distinguen publicaciones de origen (fuentes primarias), fragmentos de evidencia totales y publicaciones complementarias; estas últimas no incrementan artificialmente la cobertura de conceptos.

    ak knowledge-evidence 1 2 attach --note "Contexto adicional comprobado"
    ak knowledge-evidence 1 2 detach --note "Fuente no pertinente"

El nuevo comando knowledge-propose utiliza opcionalmente un modelo generativo local instalado en Ollama, p. ej. qwen3:4b (sujeto a validación). No instala ni descarga modelos automáticamente. No requiere cuentas ni claves de API. Consultar https://docs.ollama.com/faq y https://docs.ollama.com/api/generate. Tras descargar el modelo autorizado, configurar el servidor con OLLAMA_NO_CLOUD=1, reiniciarlo, verificar en sus registros que la nube está desactivada, bloquear el acceso saliente a Internet y mantener la escucha local. El indicador --offline-confirmed declara que el investigador comprobó esta configuración; la aplicación no puede certificar el cortafuegos de otro proceso.

    ak knowledge-propose 1 2 3 --model qwen3:4b --offline-confirmed

Selecciona un identificador de término y entre 1 y 8 identificadores de evidencias del mismo proyecto, con un máximo total de 8.000 bytes UTF-8 de citas. Los identificadores se obtienen del JSON de conocimiento/proyecto. La API solo se consulta por loopback, no sigue redirecciones y exige un modelo GGUF instalado con etiqueta y huella SHA-256. Se comprueba la huella antes y después de generar y se rechazan resultados incompletos, campos inesperados, citas inexistentes y fuentes modificadas. El informe JSON conserva los fragmentos, identificadores, modelo, huella de entrada y versión de instrucciones. La CLI exporta propuestas sin insertar afirmaciones; en la interfaz puedes revisarlas e incorporarlas como candidatas. La existencia de un identificador de evidencia no demuestra que la fuente respalde la propuesta. No se garantiza precisión, ausencia de alucinaciones ni cobertura documental. Además de las pruebas HTTP simuladas, se ha comprobado un flujo real con Ollama 0.40.21 y Qwen3 4B Q4_K_M en CPU; la calidad científica de las propuestas y la generalización del rendimiento siguen pendientes.

## Verificación

    python -m unittest discover -s tests -v

Última regresión integrada: **132/132 pruebas superadas**, con código y configuración estables durante la ejecución. El mapa se comprueba por proyecto, estado de revisión, fuente y dependencia obsoletas, extremos descartados, vecindad de un salto, fuentes complementarias, títulos bibliográficos activos, límites del dibujo, lista completa paginada, escape HTML/SVG y exportación sin escrituras. Chrome: navegación, zoom, teclado, tarjetas móviles, fuentes y descargas SVG/JSON. Registros privados en `artifacts/map-preview/regression.log` y `tested-files.json`.

Regresión anterior de informes: **123/123 pruebas superadas**. El informe se comprobó con datos de varios proyectos, revisiones y dependencias obsoletas, fuentes complementarias, instantánea consistente ante otra escritura, HTML escapado y descargas de solo lectura. En Chrome se verificaron escritorio, móvil, enlaces internos, HTML abierto sin conexión y un PDF de ejemplo. Registros privados en `artifacts/report-preview/regression.log` y `tested-files.json`.

Regresión anterior: **108/108 pruebas superadas**, incluidas migraciones 0–9, filtros antes de limitar rankings, reparación con historial e invalidación de vectores/evidencias, incorporación transaccional de propuestas sin aceptación científica y recorridos HTTP con CSRF. Registro privado en `artifacts/v1-workflows/regression.log`. En Chrome se comprobó generación real de cinco propuestas con Qwen3, edición, incorporación candidata, descarte, exportación y bloqueo por fuente modificada sobre una biblioteca sintética separada.

Regresión anterior tras ampliar el corpus: **101/101 pruebas superadas**, incluidas adquisición con validación de identidad, rechazo de archivos o catálogos modificados, reanudación que conserva bibliografía activa y protección de correcciones previas frente al enriquecimiento editorial. Registro privado en `artifacts/corpus-expansion/regression.log`. Los siguientes párrafos conservan resultados históricos.

Consolidación local del 6 de diciembre de 2026: **74/74 pruebas superadas** sobre el repositorio completo en Windows, Python 3.14.0, SQLite 3.50.4, pypdf 5.9.0 y defusedxml 0.7.1. Incluye las integraciones HTTP/CLI de V0.7–0.9, comprobaciones del esquema completo desde las versiones 0–7 y una copia/restauración de biblioteca con PDF, extracción TEI, proyectos, evidencias, revisiones y búsqueda. Las versiones antiguas se reconstruyen con fixtures; no son bases históricas de usuarios.

En Chrome se comprobó la importación mediante formulario, búsqueda textual, creación de proyecto, captura de dos evidencias, creación y revisión de una afirmación, reapertura al añadir una evidencia complementaria, nueva aceptación, exportación JSON y visualización analítica. Se corrigió un 403 en los formularios provocado por `Referrer-Policy: no-referrer`; la política `same-origin` conserva el origen de formularios locales y no envía referencias a destinos externos. Las comprobaciones de origen y CSRF permanecen activas. Estas pruebas utilizan un PDF sintético y no acreditan calidad científica ni compatibilidad con todos los navegadores. Los siguientes párrafos conservan el historial de validación de cada versión.

29 pruebas locales superadas con PDF y TEI sintéticos y un codificador determinista de prueba, sin corpus privado, con Python 3.13.5, pypdf 5.9.0 y defusedxml 0.7.1. Se comprueban migraciones, regresiones, reanudación, separación de modelos, fragmentos, RRF, cálculo de métricas, revisión de referencias, obsolescencia y redes bibliométricas. La comunicación con GROBID se prueba mediante simulación HTTP. No se han ejecutado GROBID ni el modelo E5 real en este entorno; las pruebas sintéticas no acreditan calidad de recuperación multilingüe ni rendimiento.

V0.6: suite completa de 44 pruebas superada localmente (37 pruebas anteriores, incluida la integración de V0.5, y 7 nuevas). Se comprueba el flujo HTTP con biblioteca SQLite real y PDFs sintéticos, la migración v4→v5, la separación de colecciones, la trazabilidad, las evidencias obsoletas, la exportación y la protección de formularios. Se verifican los hashes de los archivos de código y pruebas antes de actualizar la rama principal. Sigue pendiente la validación visual en navegador real y la calidad sobre artículos académicos reales.

V0.7: ocho pruebas nuevas del motor de conocimiento ejecutadas satisfactoriamente con una base SQLite mínima y las funciones auxiliares de validación y huella reproducidas del proyecto. Se comprobó el hash del código y de las pruebas locales. Se añade una prueba HTTP de integración con Library, Projects y WebApp; esta prueba y la suite de regresión completa quedan pendientes de ejecución sobre el repositorio actualizado.

V0.8: seis pruebas nuevas del motor analítico y generación HTML ejecutadas localmente junto con las ocho de V0.7 (14/14). Se utilizó SQLite con fixtures mínimos y las funciones auxiliares de validación, huella y renderizado reproducidas del código real. Se comprobaron los hashes de analytics.py, analytics_web.py y test_analytics.py. Se añade una prueba HTTP/CLI con Library y Projects reales; su ejecución, la prueba HTTP de V0.7 y la suite integrada completa siguen pendientes porque no se pudo clonar el repositorio en el entorno de ejecución. No se afirma una validación de extremo a extremo.

V0.9: 23 pruebas específicas superadas localmente (14 anteriores y 9 nuevas), utilizando fixtures SQLite y auxiliares reproducidos. Pruebas de fuentes múltiples, revisión y dependencias, métricas, validación de JSON, cambios de fuente y adaptador HTTP Ollama simulado. Los hashes de los siete archivos de núcleo/analítica/pruebas probados se comprobaron antes del commit. Se añaden migración v6 a v7, comandos CLI y formularios, con prueba HTTP de integración pendiente. No se ha ejecutado el servicio Ollama real ni la suite completa sobre la rama integrada.

Actualización posterior en el mismo equipo: 74/74 pruebas superadas con las dependencias semánticas instaladas. GROBID 0.9.1 CRF procesó 9/9 documentos (477 referencias y 637 menciones); multilingual-e5-small indexó 145/145 páginas y ejecutó siete consultas en tres modos. Ollama 0.40.21 con Qwen3 4B Q4_K_M generó cinco propuestas con fuentes en 54,639 segundos, sin insertar afirmaciones. Se utilizó CPU por incompatibilidad del runtime CUDA con el controlador instalado. Estas son verificaciones de funcionamiento, no mediciones de precisión científica; véanse los límites del [piloto](evaluation/pilot/README.md).

## Límites actuales

Solo PDF locales de confianza de hasta 64 MiB; no se admite cifrado, OCR ni desambiguación global de autores. La interfaz usa el visor PDF del navegador, no un lector integrado avanzado. Faltan edición de notas/evidencias y del conocimiento ya incorporado, acoplamiento con obras externas, procesamiento generativo por lotes, seguimiento temporal del mapa y una revisión visual exhaustiva. Los proyectos ya se pueden editar y archivar; la búsqueda se restringe por colección y las propuestas se incorporan explícitamente desde su bandeja. La calidad de recuperación, metadatos y referencias sigue pendiente de evaluación independiente. El prototipo está pensado para un investigador y operaciones locales secuenciales; no es un servidor multiusuario. Las referencias sin DOI pueden tener pocos metadatos y generar candidatos incompletos. Las páginas sin texto se registran explícitamente. No exponer la CLI ni el lector de PDF como servicio público. Las mediciones iniciales de latencia con nueve artículos no acreditan el rendimiento a mayor escala. La generación utiliza CPU en este equipo por incompatibilidad CUDA.

## Plan

[Próximas funcionalidades de investigación](docs/EXPERIENCIA_INVESTIGACION.md): las seis ideas acordadas, prioridades y plan de desarrollo. Primera entrega propuesta: conectar un párrafo con otros pasajes de la biblioteca.

[Plan director y criterios de avance](docs/PLAN.md). El modelo disciplinar inicial es un borrador de configuración en domains/sports_sociology.json; puede importarse al vocabulario. No interviene todavía en el ranking documental.
