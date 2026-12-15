"""Local JSON actions and the reader panel for passage connections."""

from . import connections
from .web import e, hidden, link


def panel(app, project):
    projects = app.projects.list() if app.projects is not None else []
    options = '<option value="">Seleccionar proyecto</option>' + ''.join('<option value="' + e(p['id']) + '"' + (' selected' if project == p['id'] else '') + '>' + e(p['title']) + '</option>' for p in projects)
    return '<section id="connections-panel" class="panel connections-panel" aria-labelledby="connections-title" hidden><div class="concept-header"><h2 id="connections-title" tabindex="-1">Conexiones</h2><button id="connections-close" type="button" class="quiet" aria-label="Cerrar conexiones">×</button></div><p class="muted"><small>Pasajes por similitud. Consulta el contexto antes de interpretarlos como evidencia.</small></p>' + hidden('connections-csrf',app.token) + '<label>Proyecto<select id="connections-project">' + options + '</select></label><label>Buscar en<select id="connections-scope"><option value="library">Toda la biblioteca</option><option value="project">Colección del proyecto</option></select></label><p id="connections-status" class="muted" role="status" aria-live="polite"></p><div id="connections-results"></div>' + ('<p>' + link('/projects','Crear un proyecto para guardar fragmentos') + '</p>' if not projects else '') + '</section>'


def action(app, path, get):
    project = int(get('project')) if get('project') else None
    if project is not None:
        if app.projects is None:
            raise ValueError('Proyectos no disponibles.')
        app.projects.read(project)
    if path == '/connections':
        return connections.search(app.library,app.semantic,get('document'),int(get('page')),get('quote'),
            int(get('start')) if get('start') else None,get('page_sha'),scope=get('scope') or 'library',project=project)
    if project is None:
        raise ValueError('Elige el proyecto en el que quieres guardar el fragmento.')
    origin = (get('origin_document'),int(get('origin_page')),get('origin_quote'),int(get('origin_start')),get('origin_sha'))
    target = (get('document'),int(get('page')),get('quote'),int(get('start')),get('page_sha'))
    return connections.save(app.library,app.projects,origin=origin,target=target,project=project)
