"""Local-only presentation and keyboard-accessible zoom/pan controls."""

MAP_CSS = r"""
.map-intro{max-width:85ch}.map-toolbar{display:grid;grid-template-columns:1fr 1.3fr 1fr;gap:16px;align-items:end}.map-toolbar label{margin-bottom:0}.map-toolbar .map-filter-actions{grid-column:1/-1;display:flex;gap:18px;align-items:center;justify-content:space-between}.map-filter-actions label{font-weight:400}.map-stats{display:flex;gap:12px;flex-wrap:wrap;margin:0 0 24px}.map-stat{background:white;border:1px solid #e0e7e2;border-radius:8px;padding:13px 20px;flex:1;min-width:140px}.map-stat strong{font:24px/1.2 Georgia,serif;color:#215b49;display:block}.map-stat span{font-size:12px;color:#63756c}.map-layout{display:grid;grid-template-columns:minmax(0,1fr) 310px;gap:22px;align-items:start}.map-panel{padding:18px;min-width:0}.map-controls{display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap}.map-controls h2{margin:0}.zoom-controls{display:flex;gap:5px}.zoom-controls button{font-size:12px;padding:6px 9px}.knowledge-map{display:block;width:100%;height:auto;max-height:650px;touch-action:none;cursor:grab;background:radial-gradient(ellipse at center,#fbfdf8,#f5f8f4);border:1px solid #e1e9e1;border-radius:8px;margin:16px 0}.knowledge-map:active{cursor:grabbing}.knowledge-map a{cursor:pointer}.knowledge-map a:focus-visible rect{stroke:#927041;stroke-width:4}.map-legend{display:flex;gap:13px;flex-wrap:wrap;margin:12px 0;color:#62776b;font-size:11px}.map-legend span{display:inline-flex;align-items:center;gap:6px}.map-legend i{display:inline-block;width:25px;border-top:2px solid #34765c}.map-legend .pending i{border-color:#b88635;border-top-style:dashed}.map-legend .stale i{border-color:#a95b48;border-top-style:dotted}.map-legend p{flex-basis:100%;margin:4px 0 0}.map-detail{position:sticky;top:20px;max-height:85vh;overflow:auto;padding:21px}.map-detail h2{font-size:17px}.map-detail blockquote{font:15px/1.75 Georgia,serif;border-left:2px solid #c5d6c6;margin:14px 0;padding-left:13px;white-space:pre-wrap;overflow-wrap:anywhere}.map-detail .source-role{font-size:11px;text-transform:uppercase;letter-spacing:.7px;color:#6b7e71}.map-source{border-top:1px solid #e0e8df;margin-top:18px;padding-top:18px}.map-source:first-of-type{border-top:0}.map-source p{font-size:12px}.map-source a{font-size:12px}.map-record{border:1px solid #e0e7df;border-radius:7px;padding:16px;margin:14px 0;background:#fafcf8}.map-record p{font-size:13px}.map-record .actions{margin-top:8px;font-size:12px}.map-relation-name{display:block;font-size:11px;color:#718075;margin-top:5px}.map-list th{font-size:11px}.map-list td{font-size:13px;max-width:28ch;overflow-wrap:anywhere}.map-list .tag{font-size:10px}.map-pagination{display:flex;gap:15px;justify-content:space-between;align-items:center;margin-top:18px;font-size:12px}.map-mobile-note{display:none}.map-scope{font-size:12px;color:#687b70}.map-empty{min-height:230px;display:grid;align-content:center;padding:25px;text-align:center}.map-empty p{max-width:65ch;margin:12px auto;color:#6a7d6e;font-size:13px}.map-empty h3{font:23px/1.4 Georgia,serif;color:#325943}.map-details-list{list-style:none;padding:0;margin:0}.map-details-list li{border-bottom:1px solid #e6ece4;padding:14px 0;font-size:13px}.map-details-list li:last-child{border:0}.map-details-list .tag{font-size:10px;margin-bottom:5px}.map-detail .prose{white-space:pre-wrap;overflow-wrap:anywhere}
@media(max-width:1150px){.map-layout{grid-template-columns:1fr}.map-detail{position:static;max-height:none}.knowledge-map{max-height:580px}.map-toolbar{grid-template-columns:1fr 1fr}.map-toolbar label:last-of-type{grid-column:1/-1}}
@media(max-width:700px){.map-panel{display:none}.map-mobile-note{display:block;font-size:13px;color:#657b6a}.map-toolbar{grid-template-columns:1fr}.map-toolbar .map-filter-actions{align-items:stretch;flex-direction:column}.map-stat{padding:12px;min-width:120px}.map-layout{display:flex;flex-direction:column}.map-detail{width:100%}.map-list th,.map-list td{font-size:12px}.map-list th:nth-child(2),.map-list td:nth-child(2){min-width:130px}.map-list .tablewrap{overflow:auto}.map-pagination{flex-wrap:wrap}}
"""

MAP_CSS += r"""
.map-mobile-relations{display:none}.map-mobile-relation{border:1px solid #e1e8df;border-radius:8px;padding:17px;margin:12px 0;background:#fbfcf9}.map-mobile-relation p{margin:8px 0;font-size:14px;overflow-wrap:anywhere}.map-mobile-relation .map-predicate{font-size:12px;color:#6c7f70;margin:11px 0}.map-mobile-relation .actions{justify-content:space-between;font-size:12px}.map-mobile-relation .tag{font-size:10px}
@media(max-width:700px){.map-list .tablewrap{display:none}.map-mobile-relations{display:block}}
"""

MAP_JS = r"""
(() => {
  const filters = document.querySelector('.map-toolbar');
  if (filters) filters.querySelector('[name=project]').addEventListener('change', () => {
    filters.querySelector('[name=term]').value = '';
  });
  const svg = document.getElementById('knowledge-map');
  if (!svg) return;
  const initial = [0,0,1100,800];
  let box = initial.slice();
  const draw = () => svg.setAttribute('viewBox',box.join(' '));
  const zoom = (factor) => {
    const width = Math.max(360,Math.min(1600,box[2]*factor));
    const height = width*800/1100;
    box = [box[0]+(box[2]-width)/2,box[1]+(box[3]-height)/2,width,height];
    draw();
  };
  for (const button of document.querySelectorAll('[data-map-zoom]')) button.addEventListener('click', () => {
    if (button.dataset.mapZoom === 'reset') {box=initial.slice();draw();}
    else zoom(button.dataset.mapZoom === 'in' ? .8 : 1.25);
  });
  svg.addEventListener('keydown', event => {
    if (event.target !== svg) return;
    const shifts = {ArrowLeft:[-60,0],ArrowRight:[60,0],ArrowUp:[0,-60],ArrowDown:[0,60]};
    if (shifts[event.key]) {event.preventDefault();box[0]+=shifts[event.key][0];box[1]+=shifts[event.key][1];draw();}
    if (event.key === '+' || event.key === '=') {event.preventDefault();zoom(.8);}
    if (event.key === '-') {event.preventDefault();zoom(1.25);}
    if (event.key === 'Escape') {event.preventDefault();box=initial.slice();draw();}
  });
  let drag = null;
  svg.addEventListener('pointerdown', event => {
    if (event.button !== 0 || event.target.closest('a')) return;
    drag={x:event.clientX,y:event.clientY,box:box.slice(),id:event.pointerId};
    svg.setPointerCapture(event.pointerId);
  });
  svg.addEventListener('pointermove', event => {
    if (!drag || drag.id !== event.pointerId) return;
    const rect=svg.getBoundingClientRect();
    const scale=Math.min(rect.width/drag.box[2],rect.height/drag.box[3]);
    box=[drag.box[0]-(event.clientX-drag.x)/scale,drag.box[1]-(event.clientY-drag.y)/scale,drag.box[2],drag.box[3]];
    draw();
  });
  for (const name of ['pointerup','pointercancel','lostpointercapture']) svg.addEventListener(name, () => {drag=null;});
})();
"""
