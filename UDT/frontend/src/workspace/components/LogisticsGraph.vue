<script setup>
import { computed } from 'vue';
import { format } from '../api.js';
const props = defineProps({ model: Object });
const emit = defineEmits(['edit']);
// Если координаты всех мест известны, используем их в общей пропорции.
// Иначе показываем условную схему, не вычисляя расстояния по расположению блоков.
const hasCoordinates = computed(() => props.model.locations.length > 1 && props.model.locations.every(l => Number.isFinite(l.x_m) && Number.isFinite(l.y_m)));
const layout = computed(() => { const loc = props.model.locations; let points = []; let width = 760, height = 280; if (hasCoordinates.value) {
    const xs = loc.map(l => l.x_m), ys = loc.map(l => l.y_m);
    const minX = Math.min(...xs), minY = Math.min(...ys), rangeX = Math.max(...xs) - minX, rangeY = Math.max(...ys) - minY;
    const scale = Math.min(800 / Math.max(rangeX, 1), 480 / Math.max(rangeY, 1));
    width = Math.max(760, rangeX * scale + 230);
    height = Math.max(280, rangeY * scale + 130);
    points = loc.map((l, i) => ({ ...l, i, x: 80 + (l.x_m - minX) * scale, y: 45 + (l.y_m - minY) * scale }));
}
else {
    width = Math.max(760, Math.min(4, loc.length) * 220 + 30);
    height = Math.max(280, Math.ceil(loc.length / 4) * 125 + 30);
    points = loc.map((l, i) => ({ ...l, i, x: 95 + (i % 4) * 220, y: 55 + Math.floor(i / 4) * 125 }));
} return { points, width, height, byId: Object.fromEntries(points.map(p => [p.id, p])) }; });
const links = computed(() => props.model.routes.map((route, i) => ({ route, i, a: layout.value.byId[route.from_location_id], b: layout.value.byId[route.to_location_id] })).filter(x => x.a && x.b));
function path(a, b, i) { const dx = b.x - a.x, dy = b.y - a.y, len = Math.hypot(dx, dy) || 1; const bend = (i % 3 - 1) * 15; return `M${a.x} ${a.y} Q${(a.x + b.x) / 2 - dy / len * bend} ${(a.y + b.y) / 2 + dx / len * bend} ${b.x} ${b.y}`; }
</script>
<template>
  <section class="ws-panel graph-panel">
    <div class="panel-head">
      <div>
        <h2>Схема логистики</h2>
        <p>{{hasCoordinates?'Координаты из модели, единый масштаб.':'Условное размещение: не используется для вычисления расстояний.'}} Маршруты и места можно открыть нажатием.</p>
      </div>
      <span class="graph-key">{{model.routes.length}} маршрутов</span>
    </div>
    <div class="graph-scroll">
      <svg v-if="layout.points.length" :width="layout.width" :height="layout.height" :viewBox="`0 0 ${layout.width} ${layout.height}`" role="img" aria-label="Схема маршрутов">
        <defs>
          <pattern id="logisticDots" width="20" height="20" patternUnits="userSpaceOnUse">
            <circle cx="1" cy="1" r=".8" fill="var(--udt-dot)"/>
          </pattern>
        </defs>
        <rect width="100%" height="100%" fill="url(#logisticDots)"/>
        <g v-for="{route,i,a,b} in links" :key="route.id" class="graph-edge" role="button" tabindex="0" :aria-label="route.name" @click="emit('edit','routes',i)" @keydown.enter="emit('edit','routes',i)">
          <title>{{route.name}} · партия {{route.batch_size}}</title>
          <path :d="path(a,b,i)" stroke="transparent" stroke-width="15" fill="none"/>
          <path :d="path(a,b,i)" stroke="var(--udt-edge)" stroke-width="1.7" stroke-dasharray="6 3" fill="none" pointer-events="none"/>
          <circle :cx="(a.x+b.x)/2" :cy="(a.y+b.y)/2" r="10" fill="var(--udt-selected)" stroke="var(--udt-edge)"/>
          <text :x="(a.x+b.x)/2" :y="(a.y+b.y)/2+3.5" font-size="9" fill="var(--udt-link)" text-anchor="middle">{{route.batch_size}}</text>
        </g>
        <g v-for="p in layout.points" :key="p.id" class="graph-node" :transform="`translate(${p.x},${p.y})`" role="button" tabindex="0" :aria-label="p.name" @click="emit('edit','locations',p.i)" @keydown.enter="emit('edit','locations',p.i)">
          <title>{{p.name}}</title>
          <rect x="-75" y="-22" width="150" height="44" rx="6" fill="var(--udt-surface)" stroke="var(--udt-node)"/>
          <text x="0" y="-1" font-size="11" text-anchor="middle" fill="var(--udt-ink)" font-weight="600">{{p.name.slice(0,23)}}</text>
          <text x="0" y="13" font-size="9" text-anchor="middle" fill="var(--udt-muted)">{{p.x_m==null||p.y_m==null?'Место':`${format(p.x_m)} / ${format(p.y_m)} м`}}</text>
        </g>
      </svg>
      <div v-else class="empty-block">Добавьте места и маршруты.</div>
    </div>
  </section>
</template>
