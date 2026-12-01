<script setup>
// В отличие от схемы процессов, здесь перемещение изменяет координаты модели.
import { computed, onMounted, onBeforeUnmount, ref, watch } from 'vue';
import { makeLayout, gridStep, roundMeter, distanceBetween } from '../layout.js';
import { format } from '../api.js';
const props = defineProps({ model: Object, editable: Boolean });
const emit = defineEmits(['add','edit','move','remove']);
const viewport = ref(null), size = ref({ width: 800, height: 480 }), camera = ref({ x: -2, y: -2, scale: 50 });
const selected = ref(null), routeToggle = ref(false), dragPoint = ref(null), activeDrag = ref(false);
const layout = computed(() => makeLayout(props.model.locations));
const points = computed(() => layout.value.points.map(p => dragPoint.value?.id === p.id ? { ...p, ...dragPoint.value } : p));
const byId = computed(() => Object.fromEntries(points.value.map(p => [p.id,p])));
const chosen = computed(() => byId.value[selected.value]);
const routes = computed(() => props.model.routes.map((r,i) => ({r,i,a:byId.value[r.from_location_id],b:byId.value[r.to_location_id]})).filter(x=>x.a&&x.b));
const view = computed(() => ({ x: camera.value.x, y: camera.value.y, w: size.value.width/camera.value.scale, h: size.value.height/camera.value.scale }));
const step = computed(() => gridStep(1/camera.value.scale));
const ticks = (start, width, step) => Array.from({length:Math.min(150,Math.ceil(width/step)+1)},(_,i)=>Math.ceil(start/step)*step+i*step);
const xTicks = computed(()=>ticks(view.value.x,view.value.w,step.value));
const yTicks = computed(()=>ticks(view.value.y,view.value.h,step.value));
const px = n => n/camera.value.scale;
const blockWidth = computed(()=>Math.max(58,Math.min(112,3.55*camera.value.scale)));
const label = p => { const limit=Math.max(7,Math.floor(blockWidth.value/6)); return p.name.length>limit?p.name.slice(0,limit-1)+'…':p.name; };
let resizeObserver, drag = null;
function fit() {
  const list = layout.value.points;
  const minX = Math.min(0,...list.map(p=>p.x)), maxX = Math.max(0,...list.map(p=>p.x));
  const minY = Math.min(0,...list.map(p=>p.y)), maxY = Math.max(0,...list.map(p=>p.y));
  const scale = Math.max(.00001, Math.min(100,(size.value.width-100)/Math.max(3,maxX-minX+3),(size.value.height-100)/Math.max(3,maxY-minY+3)));
  camera.value = {scale,x:(minX+maxX)/2-size.value.width/(2*scale),y:(minY+maxY)/2-size.value.height/(2*scale)};
}
function zoom(factor, event) {
  const old = camera.value, rect = viewport.value.getBoundingClientRect();
  const x = event ? event.clientX-rect.left : rect.width/2, y = event ? event.clientY-rect.top : rect.height/2;
  const scale = Math.max(.00001,Math.min(800,old.scale*factor));
  camera.value = {scale,x:old.x+x/old.scale-x/scale,y:old.y+y/old.scale-y/scale};
}
function down(event, p) {
  if (event.button !== 0 || drag) return;
  if (p) selected.value=p.id;
  drag={id:event.pointerId,p: p && props.editable ? p : null, picked:p, x:event.clientX,y:event.clientY,origin:{...camera.value},moved:false};
  viewport.value.setPointerCapture(event.pointerId);
}
function move(event) {
  if (!drag || drag.id!==event.pointerId) return;
  const dx=event.clientX-drag.x,dy=event.clientY-drag.y;
  if (!drag.moved && Math.hypot(dx,dy)<4) return;
  drag.moved=true; activeDrag.value=true;
  if (drag.p) dragPoint.value={id:drag.p.id,x:roundMeter(drag.p.x+dx/drag.origin.scale),y:roundMeter(drag.p.y+dy/drag.origin.scale)};
  else if (!drag.picked) camera.value={...drag.origin,x:drag.origin.x-dx/drag.origin.scale,y:drag.origin.y-dy/drag.origin.scale};
}
function end(event, cancelled=false) {
  if (!drag || event.pointerId!==drag.id) return;
  const current=drag; drag=null;
  if (!cancelled && current.p && dragPoint.value && props.editable) emit('move',current.p.index,dragPoint.value.x,dragPoint.value.y);
  else if (!cancelled && current.picked && !current.moved) selected.value=current.picked.id;
  dragPoint.value=null; activeDrag.value=false;
  if(viewport.value.hasPointerCapture(event.pointerId)) viewport.value.releasePointerCapture(event.pointerId);
}
function open(p) { emit('edit','locations',p.index); }
function positionHere(p) { if(props.editable) emit('move',p.index,roundMeter(p.x),roundMeter(p.y)); }
function wheel(e) { if(e.ctrlKey||e.metaKey) {e.preventDefault();zoom(e.deltaY<0?1.12:1/1.12,e);} }
watch(()=>props.model.id,()=>{selected.value=null;fit();});
watch(()=>props.model.locations.length,()=>{if(!byId.value[selected.value]) selected.value=null;fit();});
onMounted(()=>{resizeObserver=new ResizeObserver(()=>{const r=viewport.value.getBoundingClientRect();if(r.width&&r.height){size.value={width:r.width,height:r.height};fit();}});resizeObserver.observe(viewport.value);viewport.value.addEventListener('wheel',wheel,{passive:false});});
onBeforeUnmount(()=>{resizeObserver?.disconnect();viewport.value?.removeEventListener('wheel',wheel);});
</script>
<template>
  <section class="ws-panel site-panel">
    <div class="panel-head"><div><h2>Планировка предприятия</h2><p>Разместите рабочие места и склады на плане. Нажмите на место, чтобы увидеть его свойства.</p></div><button v-if="editable" class="ws-btn primary" @click="emit('add','locations')">+ Добавить место</button></div>
    <div class="site-toolbar"><label class="check"><input type="checkbox" v-model="routeToggle"/> Показать маршруты</label><div class="site-zoom"><button class="ws-btn small" @click="zoom(0.8)" aria-label="Уменьшить">−</button><button class="ws-btn small" @click="fit">Весь план</button><button class="ws-btn small" @click="zoom(1.25)" aria-label="Увеличить">+</button></div></div>
    <p v-if="layout.pending" class="site-note">{{layout.pending}} из {{model.locations.length}} мест без координат. Пунктирные блоки размещены условно; переместите их или подтвердите положение. Масштаб сетки — в метрах.</p>
    <div class="site-split">
      <div class="site-viewport" :class="{dragging:activeDrag}" ref="viewport" @pointerdown="down($event,null)" @pointermove="move" @pointerup="end($event)" @pointercancel="end($event,true)">
        <svg :viewBox="`${view.x} ${view.y} ${view.w} ${view.h}`" width="100%" height="100%" aria-label="План расположения рабочих мест">
          <g v-for="x in xTicks" :key="'x'+x" pointer-events="none"><line :x1="x" :x2="x" :y1="view.y" :y2="view.y+view.h" stroke="var(--udt-line)" :stroke-width="px(1)"/><text :x="x+px(3)" :y="view.y+px(13)" :font-size="px(10)" fill="var(--udt-muted)">{{format(x)}} м</text></g>
          <g v-for="y in yTicks" :key="'y'+y" pointer-events="none"><line :x1="view.x" :x2="view.x+view.w" :y1="y" :y2="y" stroke="var(--udt-line)" :stroke-width="px(1)"/><text :x="view.x+px(4)" :y="y-px(3)" :font-size="px(10)" fill="var(--udt-muted)">{{format(y)}} м</text></g>
          <g v-if="routeToggle"><g v-for="{r,i,a,b} in routes" :key="r.id" class="site-route" role="button" tabindex="0" :aria-label="r.name" @pointerdown.stop @click="emit('edit','routes',i)" @keydown.enter="emit('edit','routes',i)"><title>{{r.name}} · {{r.distance_m==null?'Путь не задан':format(r.distance_m)+' м'}}</title><line :x1="a.x" :y1="a.y" :x2="b.x" :y2="b.y" stroke="transparent" :stroke-width="px(16)"/><line :x1="a.x" :y1="a.y" :x2="b.x" :y2="b.y" stroke="var(--udt-edge)" :stroke-width="px(1.6)" :stroke-dasharray="`${px(5)} ${px(4)}`" pointer-events="none"/></g></g>
          <g v-for="p in points" :key="p.id" :transform="`translate(${p.x},${p.y})`" class="site-place" :class="{selected:p.id===selected}" role="button" tabindex="0" :aria-label="p.name" @pointerdown.stop.prevent="down($event,p)" @keydown.enter="open(p)" @dblclick.stop="open(p)">
            <title>{{p.name}} · {{p.confirmed?'Координаты заданы':'Условное положение'}}</title><rect :x="-px(blockWidth/2)" :y="-px(20)" :width="px(blockWidth)" :height="px(40)" :rx="px(3)" :fill="p.id===selected?'var(--udt-selected)':'var(--udt-surface)'" :stroke="p.id===selected?'var(--udt-link)':'var(--udt-node)'" :stroke-width="px(p.id===selected?2:1)" :stroke-dasharray="p.confirmed?'none':`${px(5)} ${px(3)}`"/><text text-anchor="middle" :y="-px(2)" :font-size="px(11)" fill="var(--udt-ink)" font-weight="600" pointer-events="none">{{label(p)}}</text><text text-anchor="middle" :y="px(12)" :font-size="px(9)" fill="var(--udt-muted)" pointer-events="none">{{p.confirmed?(blockWidth>95?`${format(p.x)}; ${format(p.y)} м`:'Задано'):(blockWidth>95?'Не размещено':'Условно')}}</text>
          </g>
        </svg><div v-if="!points.length" class="site-empty">Добавьте первое рабочее место или склад.</div>
      </div>
      <aside class="site-properties"><label class="ws-field"><span>Выбранное место</span><select v-model="selected"><option :value="null">Выберите место</option><option v-for="p in points" :key="p.id" :value="p.id">{{p.name}}</option></select></label><template v-if="chosen"><h3>{{chosen.name}}</h3><p>{{chosen.confirmed?'Координаты заданы':'Условное размещение'}}</p><dl class="data-list"><dt>X, м</dt><dd>{{chosen.confirmed?format(chosen.x):'—'}}</dd><dt>Y, м</dt><dd>{{chosen.confirmed?format(chosen.y):'—'}}</dd><dt>Операции</dt><dd>{{model.operations.filter(o=>o.location_id===chosen.id).length}}</dd><dt>Запасы</dt><dd>{{model.stocks.filter(s=>s.location_id===chosen.id).length}}</dd></dl><button class="ws-btn" @click="open(chosen)">{{editable?'Изменить свойства':'Открыть свойства'}}</button><button v-if="editable&&!chosen.confirmed" class="ws-btn" @click="positionHere(chosen)">Подтвердить положение</button><button v-if="editable" class="ws-link danger" @click="emit('remove','locations',chosen.index)">Удалить место</button><template v-if="routeToggle"><h3>Маршруты</h3><div v-for="{r,i,a,b} in routes.filter(l=>l.a.id===chosen.id||l.b.id===chosen.id)" :key="r.id" class="site-route-list"><button class="ws-link" @click="emit('edit','routes',i)">{{r.name}}</button><small>Путь: {{format(r.distance_m)}} м · по прямой: {{format(distanceBetween(a,b))}} м</small></div></template></template><template v-else><h3>Свойства места</h3><p>Выберите место на плане. Перетаскивание задаёт X и Y; пустое полотно можно двигать.</p></template></aside>
    </div>
    <p class="site-foot">Координаты сохраняются кнопкой «Сохранить». Длины маршрутов задаются отдельно в логистике и не меняются при перемещении места. Ctrl/⌘ + колесо — масштаб.</p>
  </section>
</template>
