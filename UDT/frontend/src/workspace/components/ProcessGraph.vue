<script setup>
import { computed, onMounted, onBeforeUnmount, ref, watch } from 'vue';
import { labelFor } from '../schema.js';
import { arrangeNodes } from '../graphLayout.js';
const props = defineProps({ model: Object, editable: Boolean, selected: String });
const emit = defineEmits(['edit', 'add', 'connect']);
const viewport = ref(null), svg = ref(null), zoom = ref(1), fitMode = ref(true), fitMinimum = ref(.7), positions = ref({});
const linkMode = ref(false), linkStart = ref(null), dragging = ref(null);
let observer;
// Ручное размещение меняет только вид схемы, не технологические связи и расчёты.
const layout = computed(() => arrangeNodes(props.model.operations, props.model.precedence, positions.value));
const edges = computed(() => props.model.precedence.map((e, index) => ({ index, a: layout.value.byId[e.before_id], b: layout.value.byId[e.after_id] })).filter(e => e.a && e.b));
function fit() {
  if (!viewport.value || !layout.value.nodes.length) return;
  zoom.value = Math.max(fitMinimum.value, Math.min(1, (viewport.value.clientWidth - 8) / layout.value.width, (viewport.value.clientHeight - 8) / layout.value.height));
  viewport.value.scrollTo(0, 0);
}
function scale(delta) { fitMode.value = false; zoom.value = Math.max(.15, Math.min(2, Math.round((zoom.value + delta)*100)/100)); }
function fitAll() { fitMode.value = true; fitMinimum.value = .15; fit(); }
function resetLayout() { positions.value = {}; fitMode.value = true; fitMinimum.value = .7; fit(); }
watch(() => props.model.id, () => { positions.value = {}; linkMode.value = false; linkStart.value = null; resetLayout(); });
watch(() => [layout.value.width, layout.value.height], () => { if (fitMode.value && !dragging.value) fit(); }, { flush: 'post' });
onMounted(() => { observer = new ResizeObserver(() => { if (fitMode.value) fit(); }); observer.observe(viewport.value); fit(); });
onBeforeUnmount(() => observer?.disconnect());
function toggleLink() { linkMode.value = !linkMode.value; linkStart.value = null; }
function select(n) {
  if (!linkMode.value) { emit('edit','operations',n.index); return; }
  if (!linkStart.value) { linkStart.value = n.id; return; }
  if (linkStart.value === n.id) { linkStart.value = null; return; }
  emit('connect', { before_id: linkStart.value, after_id: n.id });
  linkMode.value = false; linkStart.value = null;
}
// Перетаскивание за верхнюю полоску: координаты указателя переводятся в единицы SVG.
function point(event) { const p = svg.value.createSVGPoint(); p.x = event.clientX; p.y = event.clientY; return p.matrixTransform(svg.value.getScreenCTM().inverse()); }
function startDrag(event,n) {
  if (linkMode.value || event.button !== 0) return;
  fitMode.value = false;
  const p = point(event); dragging.value = { id:n.id, x:p.x-n.x, y:p.y-n.y };
  event.currentTarget.setPointerCapture(event.pointerId);
}
function moveDrag(event) { if (!dragging.value) return; const p = point(event), d = dragging.value; positions.value = {...positions.value,[d.id]:{x:Math.max(12,p.x-d.x),y:Math.max(12,p.y-d.y)}}; }
function endDrag() { dragging.value = null; }
function edgePath(a,b) { const ay=a.y+a.height/2, by=b.y+b.height/2; return `M${a.x+200} ${ay} C${a.x+230} ${ay},${b.x-30} ${by},${b.x-5} ${by}`; }
</script>
<template>
  <section class="ws-panel graph-panel">
    <div class="panel-head"><div><h2>Схема процесса</h2><p>Нажмите на блок для изменения параметров. Перемещайте блок за верхнюю полоску. «Вся схема» покажет все операции.</p></div></div>
    <div class="graph-toolbar">
      <button v-if="editable" class="ws-btn small primary" @click="emit('add','operations',null)">+ Операция</button>
      <button v-if="editable" class="ws-btn small" :aria-pressed="linkMode" :class="{primary:linkMode}" :disabled="layout.nodes.length<2" @click="toggleLink">{{linkMode?'Отменить связь':'+ Связь мышью'}}</button>
      <button class="ws-btn small" @click="resetLayout">Авторасстановка</button>
      <div class="zoom-controls"><button class="ws-btn small" aria-label="Уменьшить масштаб" :disabled="zoom<=.15" @click="scale(-.15)">−</button><button class="ws-btn small" title="Показать всю схему" @click="fitAll">Вся схема</button><span>{{Math.round(zoom*100)}}%</span><button class="ws-btn small" aria-label="Увеличить масштаб" :disabled="zoom>=2" @click="scale(.15)">+</button></div>
    </div>
    <div v-if="linkMode" class="graph-instruction" role="status">{{linkStart?'Выберите следующую операцию.':'Выберите исходную операцию.'}}</div>
    <div ref="viewport" class="graph-scroll process-canvas">
      <svg v-if="layout.nodes.length" ref="svg" :width="layout.width*zoom" :height="layout.height*zoom" :viewBox="`0 0 ${layout.width} ${layout.height}`" role="group" aria-label="Схема производственных операций">
        <defs><pattern id="processDots" width="20" height="20" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r=".8" fill="var(--udt-dot)"/></pattern><marker id="processArrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10z" fill="var(--udt-edge)"/></marker></defs>
        <rect width="100%" height="100%" fill="url(#processDots)"/>
        <g v-for="{a,b,index} in edges" :key="index" class="graph-edge" tabindex="0" role="button" :aria-label="`Связь ${a.name} — ${b.name}`" @click="emit('edit','precedence',index)" @keydown.enter="emit('edit','precedence',index)">
          <path :d="edgePath(a,b)" stroke="transparent" stroke-width="18" fill="none"/><path :d="edgePath(a,b)" stroke="var(--udt-edge)" stroke-width="1.7" marker-end="url(#processArrow)" fill="none" pointer-events="none"/>
        </g>
        <g v-for="n in layout.nodes" :key="n.id" class="graph-node" :class="{selected:selected===n.id||linkStart===n.id}" :transform="`translate(${n.x},${n.y})`" role="button" tabindex="0" :aria-label="n.name" @click="select(n)" @keydown.enter="select(n)" @keydown.space.prevent="select(n)">
          <rect width="200" :height="n.height" rx="4" :fill="n.id===model.target_operation_id?'var(--udt-selected)':'var(--udt-surface)'" stroke="var(--udt-node)"/>
          <rect width="200" height="24" rx="3" fill="var(--udt-subtle)" class="graph-drag-handle" @pointerdown.stop="startDrag($event,n)" @pointermove="moveDrag" @pointerup="endDrag" @pointercancel="endDrag" @lostpointercapture="endDrag" @click.stop/>
          <text x="12" y="16" font-size="10" fill="var(--udt-muted)" pointer-events="none">{{labelFor(model,'locations',n.location_id).slice(0,27)}}</text><path d="M178 8h12m-12 4h12m-12 4h12" stroke="var(--udt-muted)" pointer-events="none"/>
          <text x="12" y="42" font-size="12" font-weight="600" fill="var(--udt-ink)"><tspan v-for="(line,i) in n.lines" :key="i" x="12" :dy="i?16:0">{{line}}</tspan></text>
          <text x="12" :y="n.height-13" font-size="11" fill="var(--udt-muted)">{{n.cycle_seconds??n.steps?.reduce((s,x)=>s+x.seconds,0)}} с · Каналы: {{n.channels}}</text><title>{{n.name}}</title>
        </g>
      </svg>
      <div v-else class="empty-block">Добавьте первую операцию кнопкой «+ Операция».</div>
    </div>
    <p class="graph-footnote">Связи задают порядок выполнения; перевозки материалов настраиваются в разделе «Логистика». Расположение блоков временное.</p>
  </section>
</template>
