"""Small local enhancement; reading and manual evidence entry also work without JS."""

READER_JS = r"""
'use strict';
(() => {
  for (const button of document.querySelectorAll('[data-history-back]')) button.addEventListener('click', () => {
    if (history.length > 1) history.back(); else location.href = '/';
  });
  const menu = document.querySelector('[data-menu]');
  const navigation = document.getElementById('app-navigation');
  if (menu && navigation) {
    menu.addEventListener('click', () => {
      const open = !navigation.hasAttribute('data-open');
      navigation.toggleAttribute('data-open', open);
      menu.setAttribute('aria-expanded', String(open));
    });
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape') {
        navigation.removeAttribute('data-open');
        menu.setAttribute('aria-expanded', 'false');
        for (const popover of document.querySelectorAll('details.popover[open]')) popover.open = false;
      }
    });
    document.addEventListener('click', event => {
      if (!navigation.contains(event.target) && !menu.contains(event.target)) {
        navigation.removeAttribute('data-open');
        menu.setAttribute('aria-expanded', 'false');
      }
    });
  }
  document.addEventListener('click', event => {
    for (const popover of document.querySelectorAll('details.popover[open]')) {
      if (!popover.contains(event.target)) popover.open = false;
    }
  });
  for (const form of document.querySelectorAll('form[data-busy]')) form.addEventListener('submit', () => {
    setTimeout(() => {
      const button = form.querySelector('button');
      if (button) { button.disabled = true; button.textContent = form.dataset.busy; }
    }, 0);
  });
  // Keep unfinished notes and project/statement forms within this browser tab.
  // Source versions and security tokens always come from the server.
  try {
    const pending = JSON.parse(sessionStorage.getItem('ak-pending-form') || 'null');
    if (pending && new URLSearchParams(location.search).get('saved') === pending.operation) {
      sessionStorage.removeItem(pending.key);
      sessionStorage.removeItem('ak-pending-form');
    }
  } catch (_) {}
  for (const form of document.querySelectorAll('form[action="/project-action"],form[action="/knowledge-action"]')) {
    const operation = form.elements.namedItem('action')?.value;
    if (!['create','edit','note','task_add','statement','term_relation','argument_relation'].includes(operation)) continue;
    const fields = [...form.querySelectorAll('textarea,input:not([type=hidden]),select')];
    const key = 'ak-form:' + location.pathname + ':' + location.search + ':' + operation;
    try {
      const saved = JSON.parse(sessionStorage.getItem(key) || 'null');
      if (saved && Date.now() - saved.at < 28800000) {
        for (const field of fields) if (field.name && typeof saved[field.name] === 'string') field.value = saved[field.name];
      }
      form.addEventListener('input', () => {
        const values = {at:Date.now()};
        for (const field of fields) if (field.name) values[field.name] = field.value;
        try { sessionStorage.setItem(key,JSON.stringify(values)); } catch (_) {}
      });
      form.addEventListener('submit', () => {
        try { sessionStorage.setItem('ak-pending-form',JSON.stringify({key,operation})); } catch (_) {}
      });
    } catch (_) {}
  }
  for (const search of document.querySelectorAll('[data-filter-select]')) {
    const select = document.getElementById(search.dataset.filterSelect);
    if (!select) continue;
    const options = [...select.options].map(option => ({value:option.value, text:option.textContent}));
    search.addEventListener('input', () => {
      const selected = select.value;
      const query = search.value.toLocaleLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
      select.replaceChildren();
      for (const option of options) {
        if (option.text.toLocaleLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').includes(query)) {
          select.add(new Option(option.text, option.value, false, option.value === selected));
        }
      }
    });
  }
  const metadata = document.getElementById('metadata-form');
  if (metadata) {
    const original = new Map();
    const check = () => {
      const changed = [];
      for (const input of metadata.querySelectorAll('[data-metadata-field]')) {
        const name = input.dataset.metadataField;
        const checkbox = metadata.elements.namedItem('update_' + name);
        checkbox.checked = input.value !== original.get(name) || checkbox.dataset.initial === 'true';
        if (checkbox.checked) changed.push(name);
      }
      const authorBox = metadata.elements.namedItem('update_authors');
      const authorText = metadata.elements.namedItem('authors');
      authorBox.checked = authorText.value !== original.get('authors') || authorBox.dataset.initial === 'true';
      if (authorBox.checked) changed.push('authors');
      const names = {title:'título',year:'año',doi:'DOI',venue:'revista',authors:'autoría'};
      document.getElementById('metadata-changes').textContent = changed.length
        ? 'Se actualizará: ' + changed.map(name => names[name]).join(', ') + '.' : 'Modifica los datos que quieras corregir.';
      document.getElementById('metadata-save').disabled = !changed.length;
    };
    for (const checkbox of metadata.querySelectorAll('[name^="update_"]')) checkbox.dataset.initial = String(checkbox.checked);
    for (const input of metadata.querySelectorAll('[data-metadata-field]')) {
      original.set(input.dataset.metadataField, input.value);
      input.addEventListener('input', check);
    }
    const authorText = metadata.elements.namedItem('authors');
    original.set('authors', authorText.value);
    const editor = document.getElementById('author-editor');
    const lines = authorText.value.split('\n').filter(line => line.trim());
    if (lines.every(line => line.split('|').length === 2)) {
      editor.hidden = false;
      document.getElementById('authors-fallback').hidden = true;
      const rows = document.createElement('div');
      editor.append(rows);
      const syncAuthors = () => {
        authorText.value = [...rows.children].map(row => row.querySelector('[data-given]').value + ' | ' + row.querySelector('[data-family]').value).join('\n');
        check();
      };
      const addRow = (given = '', family = '') => {
        const row = document.createElement('div');
        row.className = 'author-row';
        for (const [name, label, value] of [['given','Nombre',given],['family','Apellidos',family]]) {
          const wrapper = document.createElement('label');
          wrapper.textContent = label;
          const input = document.createElement('input');
          input.type = 'text'; input.maxLength = 300; input.value = value;
          input.dataset[name] = '';
          input.addEventListener('input', syncAuthors);
          wrapper.append(input); row.append(wrapper);
        }
        const remove = document.createElement('button');
        remove.type = 'button'; remove.className = 'quiet danger'; remove.textContent = 'Quitar';
        remove.setAttribute('aria-label', 'Quitar autor');
        remove.addEventListener('click', () => { row.remove(); syncAuthors(); });
        row.append(remove); rows.append(row);
        return row;
      };
      for (const line of lines) {
        const [given,family] = line.split('|'); addRow(given.trim(),family.trim());
      }
      const add = document.createElement('button');
      add.type = 'button'; add.className = 'secondary'; add.textContent = '＋ Añadir autor';
      add.addEventListener('click', () => { addRow().querySelector('input').focus(); });
      editor.append(add);
    } else authorText.addEventListener('input', check);
    for (const manual of metadata.querySelectorAll('.manual-change')) manual.hidden = true;
    check();
    metadata.addEventListener('submit', event => {
      if (!window.confirm(document.getElementById('metadata-changes').textContent + '\nSe conservará la versión anterior. ¿Guardar?')) event.preventDefault();
    });
  }
  const text = document.getElementById('page-text');
  const button = document.getElementById('use-selection');
  const quote = document.getElementById('evidence-quote');
  if (!text || !button || !quote) return;
  button.hidden = false;
  let selected = '';
  document.addEventListener('selectionchange', () => {
    const selection = window.getSelection();
    selected = selection && selection.rangeCount &&
      text.contains(selection.anchorNode) && text.contains(selection.focusNode)
      ? selection.toString() : '';
    button.disabled = !selected.trim() || selected.length > quote.maxLength;
  });
  button.addEventListener('mousedown', event => event.preventDefault());
  button.addEventListener('click', () => {
    if (!selected.trim()) return;
    if (quote.value && quote.value !== selected &&
        !window.confirm('¿Sustituir el fragmento que ya has escrito?')) return;
    quote.value = selected;
    document.getElementById('evidence-details').open = true;
    quote.focus();
    document.getElementById('selection-status').textContent =
      'Fragmento preparado. Elige el proyecto y guarda la evidencia.';
  });
  const projects = document.querySelectorAll('#research select[name="project"]');
  for (const select of projects) select.addEventListener('change', () => {
    for (const other of projects) other.value = select.value;
    for (const anchor of document.querySelectorAll('[data-reader-page], .tabs a[href^="/document"]')) {
      const target = new URL(anchor.href);
      if (select.value) target.searchParams.set('project', select.value);
      else target.searchParams.delete('project');
      anchor.href = target.href;
    }
    const pageProject = document.querySelector('#page-jump input[name="project"]');
    if (pageProject) pageProject.value = select.value;
  });
  const evidence = quote.closest('form');
  const draftFields = ['quote','interpretation','tag'];
  const draftKey = () => 'ak-fragment:' + evidence.elements.namedItem('document').value + ':' + evidence.elements.namedItem('page').value + ':' + evidence.elements.namedItem('project').value;
  let activeDraftKey = draftKey();
  const query = new URLSearchParams(location.search);
  try {
    if (query.get('saved') === 'evidence') sessionStorage.removeItem(draftKey());
    else if (!quote.value) {
      const saved = JSON.parse(sessionStorage.getItem(draftKey()) || 'null');
      if (saved && Date.now() - saved.at < 28800000) {
        for (const name of draftFields) if (typeof saved[name] === 'string') evidence.elements.namedItem(name).value = saved[name];
        if (quote.value) {
          document.getElementById('evidence-details').open = true;
          document.getElementById('selection-status').textContent = 'Se ha recuperado tu fragmento sin guardar.';
        }
      }
    }
    const saveDraft = () => {
      const saved = {at:Date.now()};
      for (const name of draftFields) saved[name] = evidence.elements.namedItem(name).value;
      try {
        const key = draftKey();
        if (key !== activeDraftKey) sessionStorage.removeItem(activeDraftKey);
        activeDraftKey = key;
        sessionStorage.setItem(key,JSON.stringify(saved));
      } catch (_) { /* Optional draft storage. */ }
    };
    evidence.addEventListener('input', saveDraft);
    button.addEventListener('click', saveDraft);
    for (const select of projects) select.addEventListener('change', saveDraft);
  } catch (_) { /* Reading and saving still work if browser storage is disabled. */ }
})();
"""
