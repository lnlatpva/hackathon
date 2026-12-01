<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, errorMessage } from '../api/client'
import { useAuthStore } from '../stores/auth'

// Расширенная модель хранится отдельно от старого графа. Пользователь может
// загрузить любой совместимый JSON, а не только демонстрационную фабрику.
const auth = useAuthStore()
const modelText = ref('')
const changesText = ref(JSON.stringify([
  { action: 'update', entity: 'resources', entity_id: 'operator-8', values: { quantity: 2 }, reason: 'Добавление работника' },
  { action: 'update', entity: 'operations', entity_id: 'op-8', values: { channels: 2 }, reason: 'Добавление независимого рабочего места' },
], null, 2))
const result = ref<any>(null)
const history = ref<any[]>([])
const busy = ref(false)
const error = ref('')
const baseline = computed(() => result.value?.baseline || result.value)
const projected = computed(() => result.value?.projected)
const reports = computed(() => projected.value ? [
  { name: 'Базовый план', data: baseline.value }, { name: 'Сценарий', data: projected.value },
] : baseline.value ? [{ name: 'Результат', data: baseline.value }] : [])

async function demo() {
  error.value = ''
  try {
    const response = await fetch('/factory_planning_demo.json')
    if (!response.ok) throw new Error('Не удалось загрузить демонстрационную модель')
    modelText.value = JSON.stringify(await response.json(), null, 2)
  } catch (e) { error.value = errorMessage(e) }
}
async function loadFile(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (!file) return
  try { modelText.value = JSON.stringify(JSON.parse(await file.text()), null, 2); error.value = '' }
  catch { error.value = 'Файл не является корректным JSON' }
}
async function refreshHistory() {
  try { history.value = await api.planningRuns() }
  catch (e) { error.value = errorMessage(e) }
}
async function calculate(compare: boolean) {
  busy.value = true
  error.value = ''
  try {
    const base = JSON.parse(modelText.value)
    const row = compare ? await api.planningCompare({ base, changes: JSON.parse(changesText.value) }) : await api.planningAnalyze(base)
    result.value = row.result
    await refreshHistory()
  } catch (e) { error.value = errorMessage(e) }
  finally { busy.value = false }
}
async function openRun(id: string) {
  try {
    const row = await api.planningRun(id)
    result.value = row.result
    const snapshot = row.input_snapshot
    modelText.value = JSON.stringify(snapshot.base || snapshot, null, 2)
    if (snapshot.changes) changesText.value = JSON.stringify(snapshot.changes, null, 2)
    error.value = ''
  } catch (e) { error.value = errorMessage(e) }
}
function download() {
  const blob = new Blob([JSON.stringify(result.value, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url; anchor.download = 'udt-planning-result.json'; anchor.click()
  URL.revokeObjectURL(url)
}
const format = (v: any) => v == null ? '—' : typeof v === 'number' ? v.toLocaleString('ru-RU', { maximumFractionDigits: 2 }) : v
onMounted(async () => { await demo(); await refreshHistory() })
</script>

<template>
  <section class="planning-page">
    <h1>Расширенное планирование</h1>
    <p>Единый расчёт производственных циклов, материалов, логистики, загрузки и экономики. Результат — агрегированный план, а не событийная симуляция.</p>
    <div v-if="error" class="planning-error" role="alert">{{ error }}</div>
    <div class="planning-card">
      <h2>1. Исходная модель</h2>
      <p>Можно загрузить любой JSON по контракту PlanRequest. Пример фабрики содержит явно условные параметры.</p>
      <div class="planning-actions">
        <button type="button" @click="demo">Загрузить пример фабрики</button>
        <label>Импорт JSON <input type="file" accept=".json,application/json" @change="loadFile"></label>
      </div>
      <textarea v-model="modelText" rows="16" spellcheck="false" aria-label="Исходная модель JSON" />
      <button type="button" :disabled="busy || !auth.canCalculate" @click="calculate(false)">Рассчитать план</button>
    </div>
    <div class="planning-card">
      <h2>2. Изменения сценария</h2>
      <p>Укажите изменения объектов: add, update или remove. Исходная модель не перезаписывается.</p>
      <textarea v-model="changesText" rows="9" spellcheck="false" aria-label="Изменения сценария JSON" />
      <button type="button" :disabled="busy || !auth.canCalculate" @click="calculate(true)">Сравнить сценарии</button>
      <span v-if="busy"> Выполняется расчёт…</span>
      <p v-if="!auth.canCalculate">Наблюдатель может просматривать сохранённые результаты.</p>
    </div>
    <div v-for="report in reports" :key="report.name" class="planning-card">
      <h2>{{ report.name }}</h2>
      <p v-if="report.data.status !== 'estimated'">{{ report.data.reason }}</p>
      <template v-else>
        <p>Источник данных: {{ report.data.source_kind === 'synthetic' ? 'условные данные' : report.data.source_kind }}</p>
        <div class="planning-kpis">
          <div><small>Выручка, {{ report.data.economics.currency }}</small><strong>{{ format(report.data.economics.revenue) }}</strong></div>
          <div><small>Затраты</small><strong>{{ format(report.data.economics.total_cost) }}</strong></div>
          <div><small>Прибыль</small><strong>{{ format(report.data.economics.profit) }}</strong></div>
          <div><small>Оценка ВПП, с</small><strong>{{ format(report.data.lead_time.value) }}</strong></div>
        </div>
        <p v-if="report.data.economics.missing.length">Не хватает финансовых данных: {{ report.data.economics.missing.join(', ') }}</p>
        <h3>Исполнение заказов</h3>
        <table><thead><tr><th>Заказ</th><th>Спрос</th><th>Ожидаемо принято</th><th>Выполнение, %</th></tr></thead><tbody>
          <tr v-for="o in report.data.orders" :key="o.id"><td>{{ o.name }}</td><td>{{ format(o.demand) }} {{ o.unit }}</td><td>{{ format(o.accepted_expected) }}</td><td>{{ format(o.fulfillment_percent) }}</td></tr>
        </tbody></table>
        <h3>Операции</h3>
        <table><thead><tr><th>Операция</th><th>Циклы</th><th>Верхний предел циклов</th><th>Загрузка, %</th></tr></thead><tbody>
          <tr v-for="o in report.data.operations" :key="o.id"><td>{{ o.name }}</td><td>{{ format(o.cycles) }}</td><td>{{ format(o.cycle_limit) }}</td><td>{{ format(o.utilization_percent) }}</td></tr>
        </tbody></table>
        <h3>Ресурсы</h3>
        <table><thead><tr><th>Ресурс</th><th>Количество</th><th>Занято, с</th><th>Загрузка, %</th></tr></thead><tbody>
          <tr v-for="r in report.data.resources" :key="r.id"><td>{{ r.name }}</td><td>{{ r.quantity }}</td><td>{{ format(r.used_seconds) }}</td><td>{{ format(r.utilization_percent) }}</td></tr>
        </tbody></table>
        <h3>Логистика</h3>
        <table><thead><tr><th>Маршрут</th><th>Рейсы</th><th>Комплекты</th><th>Время, с</th></tr></thead><tbody>
          <tr v-for="r in report.data.logistics" :key="r.id"><td>{{ r.name }}</td><td>{{ format(r.trips) }}</td><td>{{ format(r.transferred) }}</td><td>{{ format(r.used_seconds) }}</td></tr>
        </tbody></table>
        <h3>Запасы и ограничения</h3>
        <p>Изменение стоимости НЗП: {{ format(report.data.wip_value.delta) }} {{ report.data.economics.currency }}</p>
        <p>Изменение стоимости запасов: {{ format(report.data.inventory_value.delta) }} {{ report.data.economics.currency }}</p>
        <p>Кандидаты в узкие места: {{ report.data.bottleneck_candidates.map((b: any) => b.id).join(', ') || 'не выявлены' }}</p>
        <details><summary>Материальный баланс</summary><table><thead><tr><th>Место</th><th>Материал</th><th>Начало</th><th>Поступило</th><th>Конец</th></tr></thead><tbody>
          <tr v-for="s in report.data.inventory" :key="s.location_id + ':' + s.item_id"><td>{{ s.location_id }}</td><td>{{ s.item_id }}</td><td>{{ format(s.initial) }}</td><td>{{ format(s.supply) }}</td><td>{{ format(s.end) }}</td></tr>
        </tbody></table></details>
        <details><summary>Допущения и ограничения</summary><ul><li v-for="w in report.data.warnings" :key="w">{{ w }}</li><li>{{ report.data.lead_time.reason }}</li></ul></details>
      </template>
    </div>
    <div v-if="result" class="planning-card">
      <h2>Сохранение результата</h2>
      <p v-if="result.deltas">Изменение прибыли: {{ format(result.deltas.profit) }}</p>
      <button type="button" @click="download">Скачать JSON результата</button>
      <details><summary>Все показатели JSON</summary><pre>{{ JSON.stringify(result, null, 2) }}</pre></details>
    </div>
    <div class="planning-card">
      <h2>История расширенных расчётов</h2>
      <button type="button" @click="refreshHistory">Обновить</button>
      <p v-if="!history.length">Пока нет сохранённых расчётов.</p>
      <div v-for="r in history" :key="r.id" class="planning-history">
        <span>{{ r.model_name }} — {{ r.mode === 'compare' ? 'сравнение' : 'план' }} · {{ new Date(r.created_at).toLocaleString('ru-RU') }}</span>
        <button type="button" @click="openRun(r.id)">Открыть</button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.planning-page { display: grid; gap: 16px; max-width: 1200px; margin: auto; }
.planning-card { background: white; border: 1px solid #dfe5ec; border-radius: 12px; padding: 18px; overflow-x: auto; }
.planning-card h2 { margin: 0 0 12px; }
.planning-card h3 { margin-top: 20px; }
.planning-card textarea { display: block; width: 100%; box-sizing: border-box; margin: 12px 0; padding: 12px; font: 13px monospace; border: 1px solid #cbd5e1; border-radius: 6px; }
.planning-card button { padding: 8px 14px; background: #e7effb; border: 1px solid #b9c9e2; color: #23416a; border-radius: 6px; cursor: pointer; }
.planning-card button:disabled { opacity: .5; cursor: default; }
.planning-actions, .planning-history { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; margin: 8px 0; }
.planning-kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(155px, 1fr)); gap: 10px; }
.planning-kpis div { padding: 12px; background: #f2f6fa; border-radius: 8px; }
.planning-kpis strong { display: block; font-size: 22px; }
.planning-card table { width: 100%; border-collapse: collapse; margin: 8px 0; }
.planning-card th, .planning-card td { border-bottom: 1px solid #e1e6ed; padding: 8px; text-align: left; }
.planning-card pre { overflow: auto; max-height: 500px; }
.planning-error { padding: 12px; color: #8d1616; background: #fff1f1; border: 1px solid #e1b4b4; border-radius: 8px; }
</style>
