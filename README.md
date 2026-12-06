# Academic Knowledge

Plataforma de inteligencia académica local-first. Primera especialización: sociología del deporte. El núcleo será extensible a sociología general y otras disciplinas.

**Estado: 0.2.0 — prototipo documental y bibliográfico CLI.** No es todavía una aplicación web ni un asistente de IA.

## Qué funciona

- Importación individual y por carpetas de PDF con texto.
- Conservación local del original por SHA-256 y deduplicación exacta.
- Metadatos básicos del PDF (no equivalen a metadatos bibliográficos verificados).
- Indexación textual por página, búsqueda BM25 insensible a acentos y acceso al fragmento y al PDF original.
- Persistencia SQLite y manejo de errores por documento.
- Extracción bibliográfica opcional mediante GROBID local o importación de TEI XML.
- Referencias cruzadas por DOI, candidatos por título y citas con contexto y páginas cuando GROBID las proporciona.
- Historial de extracciones y migración automática del esquema SQLite v1 a v2.
- Sin llamadas a APIs externas de pago ni modelos de IA.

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

## Bibliografía y referencias cruzadas

Instalar GROBID localmente siguiendo su [documentación oficial](https://grobid.readthedocs.io/en/latest/Grobid-service/) y exponer el servicio únicamente en el equipo local (127.0.0.1, puerto 8070 por defecto). Es opcional: también se pueden importar extracciones TEI XML previamente obtenidas.

    ak enrich ID_DEL_DOCUMENTO
    ak enrich ID_DEL_DOCUMENTO --tei /ruta/privada/article.tei.xml
    ak references ID_DEL_DOCUMENTO
    ak history ID_DEL_DOCUMENTO
    ak references ID_DEL_DOCUMENTO --run 1
    ak links

El adaptador no usa un servidor remoto, no sigue redirecciones y desactiva la consolidación externa de GROBID de metadatos, citas y financiadores. El despliegue de GROBID debe mantenerse local y, si el corpus lo exige, sin acceso saliente a Internet.

La extracción se versiona y conserva el XML original dentro de la biblioteca privada. El comando links cruza las extracciones activas, no los nombres de archivo. Estados: doi_match (DOI único coincidente), candidate (título normalizado coincidente, sin conflictos conocidos de DOI, año o apellido), ambiguous (varios candidatos) y unresolved (sin candidato). Ninguno implica verificación humana. No se asigna una página cuando no existen coordenadas válidas. Un TEI aportado manualmente queda identificado como tal; su correspondencia con el PDF debe verificarse.

Antes de actualizar una biblioteca existente, realizar una copia de seguridad completa. La migración del esquema se ha comprobado con datos sintéticos.

## Verificación

    python -m unittest discover -s tests -v

14 pruebas locales superadas con PDF y TEI sintéticos, sin corpus privado, con Python 3.13.5, pypdf 5.9.0 y defusedxml 0.7.1. La comunicación con GROBID se prueba mediante simulación HTTP; todavía no se ha ejecutado contra un servicio real.

## Límites actuales

Solo PDF locales de confianza de hasta 64 MiB; no se admite cifrado, OCR, búsqueda semántica, visor gráfico ni desambiguación global de autores. El enriquecimiento bibliográfico se ejecuta por documento; el procesamiento por lotes y el control manual de enlaces quedan pendientes. Las referencias sin DOI pueden tener pocos metadatos y generar candidatos incompletos. Las páginas sin texto se registran explícitamente. No exponer la CLI ni el lector de PDF como servicio público. No se ha medido el rendimiento con artículos reales.

## Plan

[Plan director y criterios de avance](docs/PLAN.md). El modelo disciplinar inicial es un borrador de configuración en domains/sports_sociology.json y aún no interviene en la búsqueda.
