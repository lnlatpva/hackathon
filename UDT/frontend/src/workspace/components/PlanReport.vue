<script setup>
import { computed, ref, watch } from 'vue';
import ChangeSummary from './ChangeSummary.vue';
import { projectedNames, deltaClass, percentWidth } from '../reportView.js';
import { format, download } from '../api.js';
import { labelFor, sourceKinds } from '../schema.js';
const props = defineProps({ run: Object, model: Object });
const result = computed(() => props.run?.result);
const report = computed(() => result.value?.projected || result.value);
const base = computed(() => result.value?.baseline);
const reportModel = computed(() => props.run?.input_snapshot?.base?.model || props.run?.input_snapshot?.model || props.model);
const projectedModel = computed(() => projectedNames(reportModel.value, result.value?.changes));
const selectedReport = ref('projected');
const detailTab = ref('overview');
watch(() => props.run?.id, () => { selectedReport.value = 'projected'; detailTab.value = 'overview'; });
const detailModel = computed(() => selectedReport.value==='baseline'&&base.value ? reportModel.value : projectedModel.value);
const nameFor = (group, id) => labelFor(detailModel.value, group, id);
const comparisonName = id => projectedModel.value?.orders?.find(o=>o.id===id)?.name || reportModel.value?.orders?.find(o=>o.id===id)?.name || id;
const metrics = [['revenue', 'Выручка'], ['total_cost', 'Затраты'], ['profit', 'Прибыль'], ['unit_cost', 'Себестоимость единицы']];
const tables = [{ key: 'orders', title: 'Исполнение заказов', columns: [['name', 'Заказ'], ['unit', 'Ед.'], ['demand', 'Спрос'], ['accepted_expected', 'Ожидаемо принято'], ['fulfillment_percent', 'Выполнение, %']] }, { key: 'operations', title: 'Производственные операции', columns: [['name', 'Операция'], ['cycles', 'Циклы'], ['cycle_limit', 'Предел циклов'], ['cycle_seconds', 'Цикл, с'], ['utilization_percent', 'Загрузка, %'], ['expected_outputs', 'Годный выход'], ['expected_rejects', 'Ожидаемый брак']] }, { key: 'resources', title: 'Загрузка ресурсов', columns: [['name', 'Ресурс'], ['quantity', 'Кол-во'], ['available_seconds', 'Доступно, с'], ['used_seconds', 'Занято, с'], ['utilization_percent', 'Загрузка, %']] }, { key: 'logistics', title: 'Логистика', columns: [['name', 'Маршрут'], ['trips', 'Рейсы'], ['transferred', 'Комплекты'], ['trip_seconds', 'Рейс, с'], ['trip_limit', 'Предел рейсов'], ['used_seconds', 'Время, с'], ['distance_m', 'Путь, м']] }, { key: 'inventory', title: 'Материальный баланс', columns: [['location_id', 'Место', 'locations'], ['item_id', 'Материал', 'items'], ['initial', 'Начало'], ['supply', 'Поступит'], ['reserve', 'Резерв'], ['end', 'Конец'], ['end_value', 'Стоимость']] }];
function display(row, col) { const v = row[col[0]]; if (col[2])
    return nameFor(col[2], v); if (v && typeof v === 'object')
    return Object.entries(v).map(([id, qty]) => `${nameFor('items', id)}: ${format(qty)}`).join('; '); return format(v); }
const reportSets = computed(() => [{ name: base.value ? (selectedReport.value==='baseline'?'Исходный план':'Сценарий') : 'Производственный план', data: base.value&&selectedReport.value==='baseline'?base.value:report.value }]);
const tabs = [['overview','Сводка'],['operations','Операции'],['resources','Ресурсы'],['logistics','Логистика'],['inventory','Материалы'],['economics','Экономика']];
const isTab = (...keys) => keys.includes(detailTab.value);
const barMax = (rows,key) => Math.max(1,...(rows||[]).map(o=>Number.isFinite(o[key])?o[key]:0));
const signed = v => v == null ? '—' : (v > 0 ? '+' : '') + format(v);
const candidateGroups = { material: 'stocks', operation: 'operations', resource: 'resources', route: 'routes', logistics: 'routes', order: 'orders' };
</script>
<template>
  <div v-if="!run" class="ws-panel empty-report">
    <div class="empty-symbol">∑</div>
    <h2>План ещё не рассчитан</h2>
    <p>Заполните модель и запустите расчёт. Показатели будут получены из математического ядра.</p>
  </div>
  <template v-else>
    <div class="report-heading">
      <div>
        <div class="section-code">Снимок расчёта · {{new Date(run.created_at).toLocaleString('ru-RU')}}</div>
        <h2>{{base?'Сравнение сценариев':'Результат расчёта'}}</h2>
        <p>Источник: {{sourceKinds[report?.source_kind]||report?.source_kind||'—'}}</p>
      </div>
      <button class="ws-btn" @click="download(run,'udt-result.json')">↓ Экспорт отчёта</button>
    </div>
    <div v-if="base" class="ws-panel comparison-panel">
      <h3>Изменения ключевых показателей</h3>
      <p v-if="result.comparable_period===false" class="ws-notice warn">Разная продолжительность периода: абсолютные показатели не сопоставляются.</p>
      <div class="ws-table-wrap">
        <table class="ws-table">
          <thead>
            <tr>
              <th>Показатель</th>
              <th>База</th>
              <th>Сценарий</th>
              <th>Изменение</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="[key,label] in metrics" :key="key">
              <td>{{label}}</td>
              <td>{{format(base.economics?.[key])}}</td>
              <td>{{format(report.economics?.[key])}}</td>
              <td class="number" :class="deltaClass(key,result.deltas?.[key])">{{signed(result.deltas?.[key])}}</td>
            </tr>
            <tr>
              <td>ВПП, с</td>
              <td>{{format(base.lead_time?.value)}}</td>
              <td>{{format(report.lead_time?.value)}}</td>
              <td :class="deltaClass('lead_seconds',result.deltas?.lead_seconds)">{{signed(result.deltas?.lead_seconds)}}</td>
            </tr>
            <tr v-for="(value,id) in result.deltas?.orders||{}" :key="id">
              <td>{{comparisonName(id)}} · годный выпуск</td>
              <td>{{format(base.orders?.find(o=>o.id===id)?.accepted_expected)}}</td>
              <td>{{format(report.orders?.find(o=>o.id===id)?.accepted_expected)}}</td>
              <td :class="deltaClass('output',value)">{{signed(value)}}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="result.comparable_period!==false&&(base.orders?.length||report.orders?.length)" class="compare-orders"><h3>Выпуск по заказам</h3><div v-for="id in [...new Set([...(base.orders||[]).map(o=>o.id),...(report.orders||[]).map(o=>o.id)])]" :key="id" class="compare-order"><strong>{{comparisonName(id)}}</strong><div v-for="[label,order,kind] in [['База',base.orders?.find(o=>o.id===id),'base'],['Сценарий',report.orders?.find(o=>o.id===id),'projected']]" :key="kind" class="compare-bar"><span>{{label}}</span><div class="progress-track"><i :class="kind" :style="{width:percentWidth(order?.accepted_expected,Math.max(1,base.orders?.find(o=>o.id===id)?.demand||0,report.orders?.find(o=>o.id===id)?.demand||0))+'%'}"/></div><b>{{format(order?.accepted_expected)}} / {{format(order?.demand)}} {{order?.unit||''}}</b></div></div></div>
      <details><summary>Применённые изменения ({{result.changes?.length||0}})</summary><ChangeSummary :changes="result.changes" :base="reportModel" :projected="projectedModel"/></details>
    </div>
    <div v-if="base" class="report-switch"><span>Подробности плана</span><div class="editor-tabs"><button :class="{active:selectedReport==='baseline'}" @click="selectedReport='baseline'">Исходный план</button><button :class="{active:selectedReport==='projected'}" @click="selectedReport='projected'">Сценарий</button></div></div>
    <div class="editor-tabs report-tabs" role="navigation" aria-label="Разделы отчёта"><button v-for="[id,label] in tabs" :key="id" :class="{active:detailTab===id}" :aria-current="detailTab===id?'page':undefined" @click="detailTab=id">{{label}}</button></div>
    <section v-for="{name,data} in reportSets" :key="name" class="report-section">
      <h3 class="report-label">{{name}}</h3>
      <div v-if="data.status!=='estimated'" class="ws-notice warn">
        <strong>План не получен</strong>
        <p>{{data.reason||data.status}}</p>
        <p v-for="warning in data.warnings||[]" :key="warning">{{warning}}</p>
      </div>
      <template v-else>
        <section v-if="isTab('overview')" class="ws-panel">
          <div class="section-code">Исполнение заказов</div>
          <h3>Спрос и выпуск</h3>
          <div v-for="o in data.orders" :key="o.id" class="progress-line">
            <div>
              <strong>{{o.name}}</strong>
              <span>{{format(o.accepted_expected)}} / {{format(o.demand)}} {{o.unit}}</span>
            </div>
            <div class="progress-track">
              <i :style="{width:Math.min(100,Math.max(0,o.fulfillment_percent||0))+'%'}"/>
            </div>
          </div>
        </section>
        <div v-if="isTab('overview','economics')" class="kpi-strip">
          <div v-for="[key,label] in metrics" :key="key">
            <span>{{label}} · {{data.economics.currency}}</span>
            <strong :class="key==='profit'&&data.economics[key]<0?'negative':''">{{format(data.economics[key])}}</strong>
          </div>
        </div>
        <div v-if="isTab('overview','economics')" class="insight-grid">
          <section class="ws-panel">
            <div class="section-code">Состав затрат</div>
            <h3>Экономика периода</h3>
            <dl class="data-list">
              <dt>Постоянные</dt>
              <dd>{{format(data.economics.fixed_cost)}}</dd>
              <dt>Переменные</dt>
              <dd>{{format(data.economics.variable_cost)}}</dd>
              <dt>Статус</dt>
              <dd>{{data.economics.status==='estimated'?'Оценка':'Недоступно'}}</dd>
            </dl>
            <p v-if="data.economics.missing?.length" class="ws-notice warn">Нет данных: {{data.economics.missing.join(', ')}}</p>
          </section>
          <section class="ws-panel">
            <div class="section-code">Критический путь</div>
            <h3>Время протекания</h3>
            <div class="large-number">{{format(data.lead_time.value)}} <small>с</small>
            </div>
            <p>{{data.lead_time.reason}}</p>
            <div class="path-pills">
              <span v-for="id in data.lead_time.critical_path||[]" :key="id">{{nameFor('operations',id)}}</span>
            </div>
            <p v-for="w in data.lead_time.warnings||[]" :key="w" class="muted">{{w}}</p>
          </section>
        </div>
        <section v-if="isTab('operations')&&data.operations?.length" class="ws-panel">
          <h3>Продолжительность операций</h3>
          <p>Время цикла из расчётного снимка, секунд. Не является фактическим хронометражем.</p>
          <div class="cycle-chart" v-for="o in data.operations" :key="o.id"><span>{{o.name}}</span><div class="progress-track"><i :style="{width:percentWidth(o.cycle_seconds,barMax(data.operations,'cycle_seconds'))+'%'}"/></div><strong>{{format(o.cycle_seconds)}} с</strong></div>
        </section>
        <section v-if="isTab('overview')" class="ws-panel">
          <div class="section-code">Ограничения</div>
          <h3>Кандидаты в узкие места</h3>
          <p v-if="!data.bottleneck_candidates?.length" class="muted">Ядро не выявило насыщенных ограничений в полученном плане.</p>
          <div v-else class="path-pills">
            <span v-for="(b,i) in data.bottleneck_candidates" :key="i">{{({material:'Материал',operation:'Операция',resource:'Ресурс',route:'Маршрут',logistics:'Логистика',order:'Заказ'})[b.type]||b.type}} · {{nameFor(candidateGroups[b.type],b.id)}}</span>
          </div>
        </section>
        <div v-if="isTab('inventory')" class="insight-grid">
          <section v-for="[key,label] in [['wip_value','Незавершённое производство'],['inventory_value','Стоимость запасов']]" :key="key" class="ws-panel">
            <div class="section-code">Материальные показатели</div>
            <h3>{{label}}</h3>
            <dl class="data-list">
              <dt>Начало</dt>
              <dd>{{format(data[key]?.initial)}}</dd>
              <dt>Конец</dt>
              <dd>{{format(data[key]?.end)}}</dd>
              <dt>Изменение</dt>
              <dd>{{signed(data[key]?.delta)}} {{data.economics.currency}}</dd>
            </dl>
            <p v-if="data[key]?.reason">{{data[key].reason}}</p>
            <p v-if="data[key]?.missing?.length" class="ws-notice warn">Нет данных: {{data[key].missing.join(', ')}}</p>
          </section>
        </div>
        <section v-if="isTab('resources')" class="ws-panel"><h3>Загрузка ресурсов</h3><p>Доля занятого фонда времени за расчётный период.</p><div v-for="r in [...(data.resources||[])].sort((a,b)=>(b.utilization_percent??-1)-(a.utilization_percent??-1))" :key="r.id" class="cycle-chart"><span>{{r.name}}</span><div class="progress-track"><i :class="{'at-limit':r.utilization_percent>=99.99}" :style="{width:percentWidth(r.utilization_percent)+'%'}"/></div><strong>{{r.utilization_percent==null?'—':format(r.utilization_percent)+'%'}}</strong></div><p v-if="!data.resources?.length">Нет назначенных ресурсов.</p></section>
        <section v-for="table in tables.filter(t=>detailTab===t.key||detailTab==='overview'&&t.key==='orders')" :key="table.key" class="ws-panel report-table">
          <details open>
            <summary>{{table.title}} <span class="muted">{{data[table.key]?.length||0}}</span>
            </summary>
            <div class="ws-table-wrap">
              <table class="ws-table">
                <thead>
                  <tr>
                    <th v-for="col in table.columns" :key="col[0]">{{col[1]}}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(row,i) in data[table.key]||[]" :key="i">
                    <td v-for="col in table.columns" :key="col[0]">{{display(row,col)}}</td>
                  </tr>
                </tbody>
              </table>
              <div v-if="!data[table.key]?.length" class="empty-block">Нет записей</div>
            </div>
          </details>
        </section>
        <section v-if="isTab('overview')" class="ws-panel">
          <h3>Допущения расчёта</h3>
          <ul class="notes-list">
            <li v-for="w in data.warnings||[]" :key="w">{{w}}</li>
          </ul>
        </section>
      </template>
    </section>
  </template>
</template>
