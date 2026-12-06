# Academic Knowledge

Plataforma de inteligencia académica local-first. Primera especialización: sociología del deporte. El núcleo será extensible a sociología general y otras disciplinas.

**Estado: 0.1.0 — prototipo documental CLI.** No es todavía una aplicación web ni un asistente de IA.

## Qué funciona

- Importación individual y por carpetas de PDF con texto.
- Conservación local del original por SHA-256 y deduplicación exacta.
- Metadatos básicos del PDF (no equivalen a metadatos bibliográficos verificados).
- Indexación textual por página, búsqueda BM25 insensible a acentos y acceso al fragmento y al PDF original.
- Persistencia SQLite y manejo de errores por documento.
- Sin llamadas a APIs externas ni modelos de IA.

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

La instalación puede necesitar Internet para descargar dependencias gratuitas. El uso del prototipo no requiere red. No subir artículos, datos extraídos ni bases de datos a GitHub. Hacer copia de seguridad de la carpeta de biblioteca completa con el proceso detenido.

## Verificación

    python -m unittest discover -s tests -v

Seis pruebas con PDF sintéticos, sin corpus privado. Ejecución inicial comprobada con Python 3.13.5 y pypdf 5.9.0.

## Límites actuales

Solo PDF locales de confianza de hasta 64 MiB; no se admite cifrado, OCR, extracción de referencias bibliográficas, búsqueda semántica, visor gráfico ni identificación de autores. Las páginas sin texto se registran explícitamente. No exponer la CLI ni el lector de PDF como servicio público. No se ha medido el rendimiento con artículos reales.

## Plan

[Plan director y criterios de avance](docs/PLAN.md). El modelo disciplinar inicial es un borrador de configuración en domains/sports_sociology.json y aún no interviene en la búsqueda.
