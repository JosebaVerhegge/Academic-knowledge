"""Selection connections, progressively enhanced inside the existing reader."""

CONNECTION_JS = r"""
'use strict';
(() => {
  const text = document.getElementById('page-text');
  const trigger = document.getElementById('connect-selection');
  const panel = document.getElementById('connections-panel');
  if (!text || !trigger || !panel) return;
  const project = document.getElementById('connections-project');
  const scope = document.getElementById('connections-scope');
  const status = document.getElementById('connections-status');
  const results = document.getElementById('connections-results');
  const token = panel.querySelector('[name="connections-csrf"]').value;
  const semanticReady = text.dataset.semantic === '1';
  let selection = null, lastSource = null, controller = null, requestId = 0, saveStates = [];
  trigger.hidden = false;
  const node = (tag, content, className) => {
    const element = document.createElement(tag);
    if (content !== undefined) element.textContent = content;
    if (className) element.className = className;
    return element;
  };
  const paragraph = (message) => results.replaceChildren(node('p',message,'muted'));
  const updateSelection = () => {
    selection = null;
    const selected = getSelection();
    if (selected && selected.rangeCount && text.contains(selected.anchorNode) && text.contains(selected.focusNode)) {
      const range = selected.getRangeAt(0);
      const quote = range.toString();
      const prefix = range.cloneRange();
      prefix.selectNodeContents(text);
      prefix.setEnd(range.startContainer,range.startOffset);
      if (quote.trim() && Array.from(quote).length <= 4000) {
        selection = {document:text.dataset.document,page:text.dataset.page,quote,
          start:Array.from(prefix.toString()).length,page_sha:text.dataset.pageSha};
      }
    }
    trigger.disabled = !selection;
  };
  document.addEventListener('selectionchange',updateSelection);
  trigger.addEventListener('mousedown',event => event.preventDefault());
  const post = async (path, fields, signal) => {
    const response = await fetch(path,{method:'POST',credentials:'same-origin',
      headers:{'Content-Type':'application/x-www-form-urlencoded'},
      body:new URLSearchParams({csrf:token,...fields}),signal});
    let report;
    try { report = await response.json(); }
    catch (_) { throw new Error('No se pudo completar la solicitud. Actualiza la página e inténtalo de nuevo.'); }
    if (!response.ok) throw new Error(report.error || 'No se pudo completar la solicitud.');
    return report;
  };
  const refreshSave = () => {
    for (const state of saveStates) {
      const saved = state.projects.has(project.value);
      state.button.disabled = !project.value || saved || state.saving;
      state.button.textContent = state.saving ? 'Guardando…' : saved ? 'Guardado' : 'Guardar fragmento';
      if (project.value) state.target.searchParams.set('project',project.value);
      else state.target.searchParams.delete('project');
      state.context.href = state.target.href;
    }
  };
  const showResults = (report) => {
    results.replaceChildren(); saveStates = [];
    if (!report.results.length) {
      const messages = {
        no_other_documents:'No hay otros artículos en este alcance. Añade artículos o busca en toda la biblioteca.',
        needs_index:'Los otros artículos todavía no están indexados por significado. Puedes actualizar el índice en Configuración.',
        no_distinct_passages:'No se han encontrado pasajes distintos para esta selección. Prueba otro fragmento o amplía el alcance.'
      };
      paragraph(messages[report.state] || 'No hay pasajes disponibles para esta selección.');
      if (report.state === 'needs_index') {
        const settings = node('a','Abrir Configuración'); settings.href = '/settings'; results.append(settings);
      }
    }
    if (report.coverage.indexed_pages < report.coverage.total_pages) {
      results.append(node('p','La búsqueda cubre ' + report.coverage.indexed_pages + ' de ' + report.coverage.total_pages + ' páginas de este alcance.','muted'));
    }
    for (const hit of report.results) {
      const card = node('article',undefined,'connection-card');
      const title = node('h3',hit.title); card.append(title);
      card.append(node('small',[hit.authors,hit.year,'Página '+hit.page_number].filter(Boolean).join(' · ')));
      const chars = Array.from(hit.quote);
      card.append(node('blockquote',chars.slice(0,320).join('')+(chars.length>320?'…':''),'text'));
      if (chars.length > 320) {
        const details = node('details'); details.append(node('summary','Ver fragmento completo'),node('p',hit.quote,'text')); card.append(details);
      }
      const actions = node('div',undefined,'actions');
      const context = node('a','Leer en contexto ↗');
      const target = new URL('/document',location.origin);
      for (const [name,value] of Object.entries({id:hit.document_id,page:hit.page_number,focus_start:hit.start_char,focus_end:hit.end_char,focus_sha:hit.page_sha})) target.searchParams.set(name,String(value));
      if (project.value) target.searchParams.set('project',project.value);
      target.hash = 'connected-passage'; context.href = target.href;
      context.target = '_blank'; context.rel = 'noopener'; actions.append(context);
      const save = node('button','Guardar fragmento','secondary'); save.type = 'button'; actions.append(save);
      const state = {button:save,projects:new Set(),saving:false,context,target}; saveStates.push(state);
      const feedback = node('p',undefined,'muted'); feedback.setAttribute('role','status');
      save.addEventListener('click',async () => {
        const destination = project.value;
        const destinationName = project.selectedOptions[0]?.textContent || 'proyecto';
        if (!destination || state.saving) return;
        state.saving = true; refreshSave(); feedback.textContent = '';
        try {
          const saved = await post('/connections/save',{project:destination,
            document:hit.document_id,page:hit.page_number,quote:hit.quote,start:hit.start_char,page_sha:hit.page_sha,
            origin_document:report.source.document_id,origin_page:report.source.page_number,
            origin_quote:report.source.quote,origin_start:report.source.start_char,origin_sha:report.source.page_sha});
          state.projects.add(destination);
          feedback.textContent = (saved.already_saved ? 'Ya estaba guardado en «' : 'Fragmento guardado en «') + destinationName + '».';
        } catch (error) { feedback.textContent = error.message; }
        finally { state.saving = false; refreshSave(); }
      });
      card.append(actions,feedback); results.append(card);
    }
    refreshSave();
    status.textContent = report.results.length ? report.results.length + ' pasajes de otros artículos.' + (!project.value ? ' Elige un proyecto para guardarlos.' : '') : '';
  };
  const run = async (source) => {
    panel.hidden = false;
    if (controller) controller.abort();
    const id = ++requestId;
    lastSource = {...source};
    saveStates = []; status.textContent = ''; panel.removeAttribute('aria-busy');
    document.getElementById('connections-title').focus({preventScroll:true});
    if (matchMedia('(max-width:850px)').matches) panel.scrollIntoView({block:'start'});
    if (!semanticReady) {
      paragraph('La búsqueda por significado no está activada en esta sesión. Puedes comprobarla en Configuración.');
      const settings = node('a','Abrir Configuración'); settings.href = '/settings'; results.append(settings); return;
    }
    if (scope.value === 'project' && !project.value) { paragraph('Elige un proyecto para buscar en su colección.'); return; }
    controller = new AbortController();
    results.replaceChildren(); saveStates = [];
    status.textContent = 'Buscando pasajes relacionados…'; panel.setAttribute('aria-busy','true');
    try {
      const report = await post('/connections',{...source,scope:scope.value,project:project.value},controller.signal);
      if (id === requestId) showResults(report);
    } catch (error) {
      if (id === requestId && error.name !== 'AbortError') { status.textContent = ''; paragraph(error.message); }
    } finally { if (id === requestId) panel.removeAttribute('aria-busy'); }
  };
  trigger.addEventListener('click',() => { if (selection) run(selection); });
  scope.addEventListener('change',() => { if (lastSource) run(lastSource); });
  project.addEventListener('change',() => {
    const research = document.querySelector('#research select[name="project"]');
    if (research && research.value !== project.value) {
      research.value = project.value; research.dispatchEvent(new Event('change',{bubbles:true}));
    }
    refreshSave();
    if (lastSource && scope.value === 'project') run(lastSource);
  });
  for (const select of document.querySelectorAll('#research select[name="project"]')) select.addEventListener('change',() => {
    if (project.value !== select.value) {
      project.value = select.value; refreshSave();
      if (lastSource && scope.value === 'project') run(lastSource);
    }
  });
  document.getElementById('connections-close').addEventListener('click',() => {
    if (controller) controller.abort(); ++requestId; panel.hidden = true;
    panel.removeAttribute('aria-busy');
    if (!trigger.disabled) trigger.focus();
    else { text.tabIndex = -1; text.focus(); }
  });
})();
"""
