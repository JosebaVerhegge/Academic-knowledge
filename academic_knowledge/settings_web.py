"""One place for local service availability and short, task-oriented help."""

import http.client

from .interface import heading
from .web import e, hidden, link


def available(port, path):
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=1)
    try:
        connection.request('GET', path)
        response = connection.getresponse()
        return response.status == 200
    except (OSError, http.client.HTTPException):
        return False
    finally:
        connection.close()


def prepare_form(app, doc):
    return '<form action="/prepare-document" method="post" data-busy="Procesando bibliografía…">' + hidden('csrf', app.token) + hidden('document', doc) + '<button>Extraer datos y referencias</button><p><small>Usa el servicio local. Puede tardar unos minutos.</small></p></form>'


def view(app):
    body = heading('Configuración y ayuda')
    body += '<section class="panel"><h2>Calidad de los documentos</h2><p>Comprueba páginas sin texto, cifras mal extraídas e historial de correcciones.</p>' + link('/quality', 'Revisar calidad del texto') + '</section>'
    body += '<section class="panel"><h2>Herramientas locales</h2><div class="settings-list">'
    for label, description, ready in [('Biblioteca','Lectura, búsqueda textual y proyectos.',True),
                                      ('Búsqueda por significado','Modelo E5 cargado en esta aplicación.',app.semantic is not None),
                                      ('Extracción bibliográfica','GROBID: datos y referencias de los PDF.',available(8070,'/api/isalive')),
                                      ('Asistencia de IA','Ollama: generación local opcional.',available(11434,'/api/version'))]:
        body += '<div><div><h3>' + label + '</h3><p class="muted">' + description + '</p></div><span class="tag' + ('' if ready else ' warning') + '">' + ('Disponible' if ready else 'No disponible') + '</span></div>'
    body += '</div><p class="muted"><small>Estas herramientas se ejecutan en tu equipo. La asistencia de IA no se activa automáticamente al leer o guardar fragmentos.</small></p></section>'
    if app.semantic is not None:
        body += '<details class="panel"><summary>Actualizar búsqueda por significado</summary><div class="detail-body"><p class="muted">Incorpora las páginas pendientes al índice local. Puedes seguir usando la búsqueda por palabras sin este paso.</p><form action="/index-pending" method="post" data-busy="Actualizando índice…">' + hidden('csrf',app.token) + '<button class="secondary">Indexar páginas pendientes</button></form></div></details>'
    body += '<section class="panel"><h2>Cómo trabajar</h2><div class="settings-list"><div><div><h3>1. Añade artículos</h3><p>En Biblioteca, pulsa «Añadir PDF». Podrás leer y buscar en el texto enseguida.</p></div></div><div><div><h3>2. Guarda fragmentos</h3><p>Crea un proyecto, abre un artículo y selecciona el pasaje que quieras conservar.</p></div></div><div><div><h3>3. Construye tus argumentos</h3><p>En el proyecto, abre Afirmaciones y vincula cada idea a un fragmento de origen.</p></div></div></div></section>'
    body += '<details class="panel"><summary>Biblioteca y copias de seguridad</summary><div class="detail-body"><p>Los archivos y tus anotaciones se guardan en la carpeta de la biblioteca.</p><p><code>' + e(str(app.library.root)) + '</code></p><p>Para hacer una copia, detén la aplicación y copia la carpeta completa. La base de datos por sí sola no incluye los PDF.</p></div></details>'
    body += '<details class="panel"><summary>Sobre fuentes y revisiones</summary><div class="detail-body"><p>Los fragmentos corresponden al texto extraído. Consulta el PDF original para comprobar tablas, maquetación y citas.</p><p>Una afirmación aceptada indica una revisión del investigador. Las coincidencias de palabras, citas o conceptos no demuestran causalidad, influencia ni validez científica.</p></div></details>'
    return app.layout('Configuración y ayuda', body, '/settings', heading_visible=False)
