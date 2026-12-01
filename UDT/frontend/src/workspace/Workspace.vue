<script setup>
import { newId } from '../lib/id.js';
import { computed, onMounted, onBeforeUnmount, ref } from 'vue';
import { onBeforeRouteLeave, useRouter } from 'vue-router';
import { useAuthStore } from '../stores/auth';
import { planning, copy, download, format } from './api.js';
import { schemas, modelFields, emptyPlan, newEntity, normalizePlan, allowedScenarioFields, sourceKinds } from './schema.js';
import { buildChanges } from './changes.js';
import FieldInput from './components/FieldInput.vue';
import EntityTable from './components/EntityTable.vue';
import ProcessGraph from './components/ProcessGraph.vue';
import PlanReport from './components/PlanReport.vue';
import LogisticsGraph from './components/LogisticsGraph.vue';
import SiteLayout from './components/SiteLayout.vue';
import ChangeSummary from './components/ChangeSummary.vue';
import Accounts from './components/Accounts.vue';
import './workspace.css';
import ThemePicker from './components/ThemePicker.vue';
import { Boxes, LayoutGrid, History, Users, Workflow, Package, Wrench, Truck, Wallet, ChartNoAxesCombined, GitCompareArrows, ArrowUpRight, LogOut, Menu, FileCode, Settings, Map as MapIcon } from 'lucide-vue-next';
const auth = useAuthStore(), router = useRouter();
const projects = ref([]), history = ref([]), project = ref(null), plan = ref(null), saved = ref(''), tab = ref('overview'), error = ref(''), notice = ref(''), busy = ref(false), loading = ref(true), run = ref(null), modal = ref(null), modalError = ref(''), query = ref(''), mobileMenu = ref(false), scenario = ref(null), reason = ref(''), showHistory = ref(false), showAccounts = ref(false), showAllHistory = ref(false), fileInput = ref(null), modalDialog = ref(null);
const inspector = ref(false), processView = ref('graph'), showGuide = ref(false), layoutView = ref('plan');
const navGroups = [{label:'Модель', ids:['overview','process','layout','materials','resources','logistics','economics']},{label:'Результаты',ids:['analysis','scenario','history']}];
const navIcons = { overview: Settings, process: Workflow, layout: MapIcon, materials: Package, resources: Wrench, logistics: Truck, economics: Wallet, analysis: ChartNoAxesCombined, scenario: GitCompareArrows, history: History };
const sections = [{ id: 'overview', num: '01', label: 'Обзор модели', groups: [] }, { id: 'process', num: '02', label: 'Процессы', groups: ['operations', 'precedence'] }, { id: 'layout', label: 'Планировка', groups: ['locations'] }, { id: 'materials', num: '03', label: 'Материалы', groups: ['items', 'stocks'] }, { id: 'resources', num: '04', label: 'Ресурсы', groups: ['resources'] }, { id: 'logistics', num: '05', label: 'Логистика', groups: ['routes'] }, { id: 'economics', num: '06', label: 'Экономика и спрос', groups: ['orders', 'cost_rules'] }, { id: 'analysis', num: '07', label: 'Аналитика', groups: [] }, { id: 'scenario', num: '08', label: 'Сценарии', groups: [] }, { id: 'history', num: '09', label: 'История', groups: [] }];
// При создании сценария формы работают с копией. Сохранение базовой модели отключается.
const active = computed(() => scenario.value || plan.value);
const model = computed(() => active.value?.model);
const current = computed(() => sections.find(s => s.id === tab.value) || sections[0]);
const editable = computed(() => !busy.value && (scenario.value ? auth.canCalculate : auth.isEditor));
const dirty = computed(() => !!plan.value && saved.value !== JSON.stringify(plan.value));
const canLeave = () => !dirty.value && !scenario.value && !modal.value || window.confirm('Есть несохранённые изменения или активный сценарий. Покинуть модель?');
const roleNames = { administrator: 'Администратор', technologist: 'Технолог', manager: 'Руководитель', observer: 'Наблюдатель' };
const changes = computed(() => scenario.value ? buildChanges(plan.value.model, scenario.value.model, reason.value.trim()) : []);
const filteredProjects = computed(() => projects.value.filter(x => x.name.toLowerCase().includes(query.value.toLowerCase())));
const filteredHistory = computed(() => showAllHistory.value || !plan.value ? history.value : history.value.filter(x => x.model_id === plan.value.model.id));
const summaryFields = computed(() => modelFields.filter(f => !scenario.value || allowedScenarioFields.includes(f.key)));
function resetMessages() { error.value = ''; notice.value = ''; }
function switchTab(id) { if (editable.value && formChanged() && !window.confirm('Закрыть свойства без применения?')) return; closeModal(); tab.value = id; mobileMenu.value = false; resetMessages(); if (id === 'history')
    refreshHistory(); }
// Ответ сервера содержит нормализованные поля, идентификатор и текущую редакцию.
function accept(row) { closeModal(); project.value = row; plan.value = normalizePlan(row.request); saved.value = JSON.stringify(plan.value); scenario.value = null; run.value = null; tab.value = 'overview'; layoutView.value = 'plan'; }
async function loadProject(id) { if (!canLeave())
    return; busy.value = true; resetMessages(); try {
    accept(await planning.project(id));
    mobileMenu.value = false;
    showHistory.value = false;
    showAccounts.value = false;
    showAllHistory.value = false;
}
catch (e) {
    error.value = e.message;
}
finally {
    busy.value = false;
} }
async function refreshProjects() { try {
    projects.value = await planning.projects();
}
catch (e) {
    error.value = e.message;
} }
async function refreshHistory() { try {
    history.value = await planning.history();
}
catch (e) {
    error.value = e.message;
} }
function goHome() { if (!canLeave())
    return; closeModal(); project.value = null; plan.value = null; scenario.value = null; run.value = null; saved.value = ''; showHistory.value = false; showAccounts.value = false; mobileMenu.value = false; resetMessages(); refreshProjects(); }
function startDraft(input) { if (!auth.isEditor || !canLeave())
    return; closeModal(); try {
    const draft = normalizePlan(input);
    draft.model.id = newId();
    project.value = null;
    plan.value = draft;
    saved.value = '';
    scenario.value = null;
    run.value = null;
    showHistory.value = false;
    showAccounts.value = false;
    showAllHistory.value = false;
    tab.value = 'overview';
    resetMessages();
    notice.value = 'Черновик создан. Заполните данные и сохраните модель.';
}
catch (e) {
    error.value = e.message;
} }
async function demo(filename) { busy.value = true; resetMessages(); try {
    const response = await fetch('/' + filename);
    if (!response.ok)
        throw new Error('Не удалось загрузить пример');
    startDraft(await response.json());
}
catch (e) {
    error.value = e.message;
}
finally {
    busy.value = false;
} }
async function importFile(event) { const file = event.target.files?.[0]; event.target.value = ''; if (!file)
    return; try {
    startDraft(JSON.parse(await file.text()));
}
catch (e) {
    error.value = 'Не удалось импортировать: ' + e.message;
} }
// Не перезаписываем модель при конфликте редакций: пользователь может сохранить копию.
async function saveProject(asCopy = false) { if (modal.value) { error.value = 'Сначала примените или отмените изменения в свойствах объекта.'; return; } if (!auth.isEditor || scenario.value || busy.value)
    return; busy.value = true; resetMessages(); try {
    const originalTab = tab.value;
    const oldRun = run.value;
    const body = copy(plan.value);
    validateFields(modelFields, body.model);
    if (asCopy)
        body.model.name = body.model.name + ' — копия';
    const row = project.value && !asCopy ? await planning.save(project.value.id, body, project.value.revision) : await planning.create(body);
    accept(row);
    tab.value = originalTab;
    run.value = asCopy ? null : oldRun;
    notice.value = 'Модель сохранена.';
    await refreshProjects();
    return true;
}
catch (e) {
    error.value = e.message;
    return false;
}
finally {
    busy.value = false;
} }
async function deleteProject(row) { if (auth.user?.role !== 'administrator')
    return; const name = window.prompt('Для удаления модели введите её точное название. История расчётов сохранится.', row.name); if (name === null)
    return; busy.value = true; resetMessages(); try {
    await planning.remove(row.id, name);
    await refreshProjects();
    notice.value = 'Модель удалена';
}
catch (e) {
    error.value = e.message;
}
finally {
    busy.value = false;
} }
// При переходе между блоками спрашиваем подтверждение только при несохранённом изменении формы.
function formChanged() { return modal.value && (modal.value.index === null || JSON.stringify(modal.value.record) !== JSON.stringify(model.value[modal.value.group][modal.value.index])); }
function openEntity(group, index = null, inline = false) {
    if (modal.value && index !== null && modal.value.group === group && modal.value.index === index) return true;
    if (editable.value && formChanged() && !window.confirm('Закрыть текущие свойства без применения?')) return;
    closeModal(); inspector.value = inline; modalError.value = ''; modal.value = { group, index, record: index === null ? newEntity(group) : copy(model.value[group][index]) }; if (!inline) modalDialog.value?.showModal(); return true; }
// Боковая панель и модальное окно используют одну форму, валидацию и черновик.
// На узком экране открываем свойства в диалоге, чтобы они не терялись под схемой.
function useInspector() { return !window.matchMedia('(max-width: 980px)').matches; }
function inspectEntity(group, index = null) { openEntity(group, index, useInspector()); }
// Связь, выбранная на схеме, открывается в той же форме для уточнения времени.
function switchProcessView(id) { if (editable.value && formChanged() && !window.confirm('Закрыть свойства без применения?')) return; closeModal(); processView.value = id; }
function closeModal() { modalDialog.value?.close(); inspector.value = false; modal.value = null; modalError.value = ''; }
// Основные параметры показываем первыми; идентификатор и источник остаются доступными.
const modalFields = computed(() => {
    if (!modal.value) return [];
    const fields = schemas[modal.value.group].fields.filter(f => !scenario.value || f.key !== 'source');
    return [...fields.filter(f => !['id','source'].includes(f.key)), ...fields.filter(f => ['id','source'].includes(f.key))];
});
// Быстрые проверки формы. Окончательная валидация модели выполняется в FastAPI.
function validateFields(fields, record) { for (const f of fields) {
    const v = record[f.key];
    if (f.required && (v == null || v === ''))
        throw new Error(`Заполните: ${f.label}`);
    if (f.type === 'number' && v != null) {
        if (!Number.isFinite(v) || f.positive && v <= 0 || f.min != null && v < f.min || f.max != null && v > f.max || f.integer && !Number.isInteger(v))
            throw new Error(`Некорректное значение: ${f.label}`);
    }
    if (f.type === 'rows') {
        if ((v || []).length < (f.minRows || 0))
            throw new Error(`Добавьте строки: ${f.label}`);
        for (const row of v || [])
            validateFields(f.fields, row);
    }
} }
function commitEntity() { if (!editable.value)
    return; try {
    const { group, index, record } = modal.value;
    validateFields(schemas[group].fields, record);
    const rows = model.value[group];
    if (group !== 'precedence' && rows.some((r, i) => i !== index && r.id === record.id))
        throw new Error('Такой идентификатор уже существует');
    if (group === 'operations') {
        if ((record.cycle_seconds == null) === !record.steps.length)
            throw new Error('Задайте время цикла или элементы, но не оба способа');
        if ((record.cycle_seconds ?? record.steps.reduce((s, x) => s + x.seconds, 0)) + record.setup_seconds <= 0)
            throw new Error('Длительность цикла должна быть положительной');
    }
    if (group === 'routes') {
        if (record.from_location_id === record.to_location_id)
            throw new Error('Начало и конец маршрута должны различаться');
        if (record.trip_seconds == null && ([record.distance_m, record.speed_mps, record.handling_seconds, record.return_distance_m].some(x => x == null) || record.return_distance_m > 0 && record.return_speed_mps == null))
            throw new Error('Введите время рейса либо параметры движения и возврата');
    }
    if (group === 'cost_rules') {
        if (record.basis === 'external_quantity') {
            record.target_id = null;
            if (record.quantity == null)
                throw new Error('Укажите внешнее количество');
        }
        else {
            record.quantity = null;
            if (!record.target_id)
                throw new Error('Укажите целевой объект');
        }
    }
    if (group === 'precedence') {
        if (record.before_id === record.after_id) throw new Error('Операция не может предшествовать себе');
        if (rows.some((r,i) => i !== index && r.before_id === record.before_id && r.after_id === record.after_id)) throw new Error('Такая связь уже существует');
    }
    if (group === 'stocks' && record.end_capacity != null && record.reserve > record.end_capacity)
        throw new Error('Резерв превышает вместимость');
    if (index === null)
        rows.push(copy(record));
    else
        rows[index] = copy(record);
    closeModal();
}
catch (e) {
    modalError.value = e.message;
} }
// Планировка задаёт координаты, но не изменяет длину или время логистических маршрутов.
function moveLocation(index, x, y) {
    if (!editable.value || !Number.isFinite(x) || !Number.isFinite(y)) return;
    const place = model.value.locations[index];
    if (place) { place.x_m = x; place.y_m = y; }
}
function removeEntity(group, index) { if (editable.value && window.confirm('Удалить объект? Связанные назначения необходимо обновить вручную.')) {
    closeModal(); model.value[group].splice(index, 1);
} }
// Исходная модель не изменяется. Отправляем на сервер только фактические изменения.
function beginScenario() { closeModal(); if (!auth.canCalculate || busy.value)
    return; if (!project.value || dirty.value) {
    error.value = 'Сначала сохраните базовую модель и все изменения. Затем создайте сценарий.';
    return;
} scenario.value = copy(plan.value); reason.value = ''; run.value = null; tab.value = 'scenario'; resetMessages(); }
function cancelScenario() { if (window.confirm('Закрыть сценарий? Изменения не попадут в исходную модель.')) {
    closeModal(); scenario.value = null;
    reason.value = '';
    tab.value = 'overview';
    run.value = null;
} }
// Математические показатели рассчитывает только бэкенд, а интерфейс отображает сохранённый результат.
async function calculate(compare = false) { if (modal.value) { error.value = 'Сначала примените или отмените изменения в свойствах объекта.'; return; } if (!auth.canCalculate || busy.value)
    return; resetMessages(); if (!project.value) { error.value = 'Сначала сохраните новую модель один раз, чтобы расчёты были связаны с её историей.'; return; } if (compare && (!reason.value.trim() || !changes.value.length)) {
    error.value = 'Укажите причину и измените хотя бы один параметр';
    return;
} if (compare && changes.value.length > 100) {
    error.value = 'За один сценарий разрешено не более 100 изменений';
    return;
} busy.value = true; try {
    run.value = compare ? await planning.compare({ base: copy(plan.value), changes: changes.value }) : await planning.analyze(copy(plan.value));
    tab.value = 'analysis';
    notice.value = 'Расчёт сохранён в истории.' + (!compare && dirty.value ? ' Изменения модели ещё не сохранены.' : '');
    await refreshHistory();
}
catch (e) {
    error.value = e.message;
}
finally {
    busy.value = false;
} }
async function openRun(id) { busy.value = true; resetMessages(); try {
    run.value = await planning.run(id);
    if (plan.value)
        tab.value = 'analysis';
    else
        showHistory.value = true;
    notice.value = 'Открыт сохранённый снимок. Рабочая модель не изменена.';
}
catch (e) {
    error.value = e.message;
}
finally {
    busy.value = false;
} }
function showGlobalHistory() { if (!canLeave())
    return; closeModal(); project.value = null; plan.value = null; scenario.value = null; run.value = null; saved.value = ''; showHistory.value = true; showAccounts.value = false; mobileMenu.value = false; showAllHistory.value = true; refreshHistory(); }
function showUsers() { if (!canLeave())
    return; closeModal(); project.value = null; plan.value = null; scenario.value = null; run.value = null; saved.value = ''; showHistory.value = false; showAccounts.value = true; mobileMenu.value = false; resetMessages(); }
function logout() { if (!canLeave())
    return; closeModal(); saved.value = JSON.stringify(plan.value); scenario.value = null; auth.logout(); router.replace('/login'); }
function expire() { closeModal(); auth.logout(); saved.value = JSON.stringify(plan.value); scenario.value = null; router.replace('/login'); }
function beforeUnload(event) { if (dirty.value || scenario.value || modal.value) {
    event.preventDefault();
    event.returnValue = '';
} }
onBeforeRouteLeave(() => canLeave());
onMounted(async () => { window.addEventListener('udt:unauthorized', expire); window.addEventListener('beforeunload', beforeUnload); await refreshProjects(); loading.value = false; });
onBeforeUnmount(() => { window.removeEventListener('udt:unauthorized', expire); window.removeEventListener('beforeunload', beforeUnload); });
</script>
<template>
  <div class="workspace">
    <button v-if="mobileMenu" class="ws-overlay" aria-label="Закрыть меню" @click="mobileMenu=false"/>
      <header class="ws-top">
        <button class="ws-btn mobile-menu" @click="mobileMenu=!mobileMenu" aria-label="Меню" :aria-expanded="mobileMenu"><Menu :size="19"/></button>
        <button class="top-brand" @click="goHome" aria-label="Все модели"><Boxes :size="23"/> UDT</button>
        <div class="breadcrumbs">
          <button class="ws-link" @click="goHome">Модели</button>
          <template v-if="plan">
            <span>/</span>
            <strong>{{current.label}}</strong>
          </template>
          <template v-else-if="showHistory">
            <span>/</span>
            <strong>История</strong>
          </template>
          <template v-else-if="showAccounts">
            <span>/</span>
            <strong>Пользователи</strong>
          </template>
        </div>
        <div class="top-tools"><button class="top-help" @click="showGuide=!showGuide" :aria-expanded="showGuide" title="Как пользоваться приложением">? <span>Помощь</span></button><ThemePicker/><span class="top-status">{{auth.user?.login}}</span></div>
      </header>
    <aside class="ws-sidebar" :class="{open:mobileMenu}">
      <div class="sidebar-label">Рабочее пространство</div>
      <button class="ws-nav" :class="{active:!plan&&!showHistory&&!showAccounts}" @click="goHome">
        <LayoutGrid class="nav-index" :size="16"/> Все модели</button>
      <button class="ws-nav" :class="{active:!plan&&showHistory}" @click="showGlobalHistory">
        <History class="nav-index" :size="16"/> История расчётов</button>
      <button v-if="auth.user?.role==='administrator'" class="ws-nav" :class="{active:showAccounts}" @click="showUsers">
        <Users class="nav-index" :size="16"/> Пользователи</button>
      <template v-if="plan">
        <div class="sidebar-label model-label" :title="model.name">{{model.name}}</div>
        <template v-for="group in navGroups" :key="group.label"><div class="sidebar-label nav-group-label">{{group.label}}</div>
          <button v-for="section in sections.filter(s=>group.ids.includes(s.id))" :key="section.id" class="ws-nav" :class="{active:tab===section.id}" :aria-current="tab===section.id?'page':undefined" @click="switchTab(section.id)"><component :is="navIcons[section.id]" class="nav-index" :size="16"/><span>{{section.label}}</span></button>
        </template>
      </template>
      <div class="sidebar-bottom">
        <RouterLink class="ws-nav legacy-link" to="/models">
          <ArrowUpRight class="nav-index" :size="16"/> Архив базовых моделей</RouterLink>
        <a v-if="auth.user?.role==='administrator'" class="ws-nav legacy-link" href="/docs" target="_blank" rel="noreferrer"><FileCode class="nav-index" :size="16"/> Документация API</a>
        <div class="profile">
          <span class="profile-avatar">{{auth.user?.login?.slice(0,1).toUpperCase()}}</span>
          <div>
            <strong>{{auth.user?.login}}</strong>
            <small>{{roleNames[auth.user?.role]}}</small>
          </div>
          <button class="exit-btn" @click="logout" title="Выйти" aria-label="Выйти"><LogOut :size="15"/></button>
        </div>
        
      </div>
    </aside>
    <div class="ws-main">

      <main class="ws-content">
        <div v-if="error" class="ws-notice error" role="alert">
          <div>
            <strong>Не удалось выполнить действие</strong>
            <p>{{error}}</p>
          </div>
          <button class="ws-link" @click="error=''">Закрыть</button>
        </div>
        <div v-if="notice" class="ws-notice success" role="status">{{notice}}<button class="ws-link" @click="notice=''">×</button>
        </div>
        <div v-if="busy" class="busy-line" role="status">Выполняется запрос к серверу…</div>
        <input ref="fileInput" type="file" accept=".json,application/json" hidden @change="importFile"/>
        <section v-if="showGuide" class="ws-panel usage-guide">
          <div class="panel-head"><h2>Как работать с UDT</h2><button class="ws-btn small" @click="showGuide=false">Закрыть</button></div>
          <ol><li><strong>Откройте пример или создайте модель.</strong> Пример фабрики уже содержит исходные параметры.</li><li><strong>Процессы:</strong> выберите блок, измените время цикла, каналы, материалы или ресурсы. Нажмите «Применить».</li><li><strong>Материалы, ресурсы, логистика, экономика:</strong> измените запасы, работников, маршруты и заказы.</li><li><strong>Планировка:</strong> разместите рабочие места на плане; координаты сохраняются с моделью.</li><li><strong>Рассчитать:</strong> получите план и ограничения по текущим параметрам. Результат появится в аналитике и истории; «Сохранить» записывает модель отдельно.</li><li><strong>Сценарии:</strong> сохраните базовую модель, создайте копию, измените параметры и сравните с базой.</li></ol>
          <p>«Применить» сохраняет объект в рабочей форме, «Сохранить» — всю модель в базе. Схема предшествований и маршруты материалов задаются отдельно.</p>
        </section><Accounts v-if="showAccounts"/>
        <template v-if="!plan&&!showHistory&&!showAccounts">
          <div class="workspace-heading">
            <div><h1>Производственные модели</h1><p>{{projects.length}} моделей в рабочем пространстве</p></div>
            <div v-if="auth.isEditor" class="heading-actions">
              <button class="ws-btn" :disabled="busy" @click="fileInput.click()">Импорт JSON</button>
              <button class="ws-btn primary" :disabled="busy" @click="startDraft(emptyPlan())">+ Новая модель</button>
            </div>
          </div>
          <section class="ws-panel">
            <div class="table-toolbar">
              <input v-model="query" type="search" placeholder="Поиск модели" aria-label="Поиск модели"/>
              <button class="ws-btn small" :disabled="busy" @click="refreshProjects">Обновить</button>
            </div>
            <div v-if="loading" class="empty-block">Загрузка…</div>
            <div v-else-if="!filteredProjects.length" class="empty-block">
              <strong>{{query?'Модели не найдены':'Создайте первую модель'}}</strong>
              <p>Начните с чистого листа, импорта или демонстрационного примера.</p>
            </div>
            <div v-else class="ws-table-wrap">
              <table class="ws-table project-list-table"><thead><tr><th>Название</th><th>Обновлено</th><th>Действия</th></tr></thead>
                <tbody><tr v-for="row in filteredProjects" :key="row.id">
                  <td><button class="ws-link record-name" :disabled="busy" @click="loadProject(row.id)">{{row.name}}</button></td>
                  <td>{{new Date(row.updated_at).toLocaleDateString('ru-RU')}}</td>
                  <td class="actions-cell"><button class="ws-link" :disabled="busy" @click="loadProject(row.id)">Открыть</button><button v-if="auth.user?.role==='administrator'" class="ws-link danger" :disabled="busy" @click="deleteProject(row)">Удалить</button></td>
                </tr></tbody>
              </table>
            </div>
          </section>
          <h2 v-if="auth.isEditor">Примеры моделей</h2>
          <div v-if="auth.isEditor" class="example-grid">
            <article class="example-card">
              <span class="section-code">Синтетические данные</span>
              <h3>Фабрика процессов</h3>
              <p>Сборочная линия, логистика, контроль качества и ограничение по рабочим местам.</p>
              <button class="ws-link" :disabled="busy" @click="demo('factory_planning_demo.json')">Открыть модель →</button>
            </article>
            <article class="example-card">
              <span class="section-code">Синтетические данные</span>
              <h3>Мебельная мастерская</h3>
              <p>Два изделия, общие материалы, ресурсы и оптимизация прибыли.</p>
              <button class="ws-link" :disabled="busy" @click="demo('workshop_planning_demo.json')">Открыть модель →</button>
            </article>
          </div>
          <p class="muted legacy-note">Старые модели хранятся отдельно в <RouterLink to="/models">архиве базовых моделей</RouterLink>. Для новых расчётов используйте это рабочее пространство.</p>
        </template>
        <template v-if="plan">
          <div class="workspace-heading model-heading">
            <div>
              <div class="section-code">{{scenario?'Сценарий · изменяемая копия':project?'Производственная модель':'Новая модель'}}</div>
              <h1>{{current.label}}</h1>
              <div class="meta-row">
                <strong>{{model.name}}</strong><span class="source-tag">{{sourceKinds[model.source_kind]}}</span>
                <span>{{format(model.period_seconds)}} с</span>
                <span>{{model.currency}}</span>
                <span v-if="dirty&&!scenario" class="unsaved">● Не сохранено</span>
              </div>
            </div>
            <div class="heading-actions">
              <button class="ws-btn" @click="download(active,'udt-model.json')">Экспорт</button>
              <button v-if="auth.isEditor&&!scenario" class="ws-btn" :disabled="busy" @click="saveProject(false)">Сохранить</button>
              <button v-if="auth.isEditor&&project&&!scenario" class="ws-btn" :disabled="busy" @click="saveProject(true)">Копия</button>
              <button v-if="auth.canCalculate&&!scenario" class="ws-btn primary" :disabled="busy" @click="calculate(false)">Рассчитать</button>
              <button v-if="scenario&&tab!=='scenario'" class="ws-btn primary" :disabled="busy||!changes.length||!reason.trim()" @click="calculate(true)">Сравнить с базой</button>
            </div>
          </div>
          <div v-if="scenario" class="ws-notice scenario-banner">
            <div>
              <strong>Режим сценария</strong>
              <p>Меняйте параметры во всех разделах. Базовая модель остаётся неизменной.</p>
            </div>
            <button class="ws-btn small" :disabled="busy" @click="cancelScenario">Закрыть сценарий</button>
          </div>
          <div v-if="tab==='overview'" class="section-stack">
            <section class="ws-panel overview-start"><div><h2>Работа с моделью</h2><p>Откройте редактор, измените параметры и выполните расчёт. Настройки периода находятся ниже.</p></div><button class="ws-btn primary" @click="switchTab('process')">Открыть редактор процессов →</button></section>
            <div class="overview-stats">
              <button v-for="[group,label,to] in [['operations','Операций','process'],['items','Материалов','materials'],['resources','Ресурсов','resources'],['routes','Маршрутов','logistics'],['orders','Заказов','economics']]" :key="group" @click="switchTab(to)">
                <span>{{label}}</span>
                <strong>{{String(model[group].length).padStart(2,'0')}}</strong>
                <small>Открыть →</small>
              </button>
            </div>
            <details class="ws-panel period-settings" :open="!project||scenario?true:undefined">
              <summary>Настройки модели и расчёта</summary>
              <div class="panel-head">
                <div>
                  <h2>Основные настройки</h2>
                  <p>Неизвестные стоимости и времена оставляйте пустыми. Чтобы сохранить новую модель, заполните минимум одно место, материал, операцию с выходом и заказ. Сервер проверит структуру и полноту данных при расчёте.</p>
                </div>
              </div>
              <div class="field-grid">
                <FieldInput v-for="f in summaryFields" :key="f.key" :field="f" :record="model" :model="model" :disabled="!editable"/>
              </div>
              <div class="settings-row">
                <label class="ws-field">
                  <span>Цель оптимизации</span>
                  <select v-model="active.objective" :disabled="!editable||!!scenario">
                    <option value="max_output">Максимум выпуска (взвешенный)</option>
                    <option value="max_profit">Максимум прибыли</option>
                  </select>
                </label>
                <label class="check">
                  <input type="checkbox" v-model="active.integer_batches" :disabled="!editable||!!scenario"/> Целочисленные циклы и рейсы</label>
              </div>
            </details>
          </div>
          <div v-if="current.groups.length" class="section-stack">
            <template v-if="tab==='process'">
              <div class="editor-tabs"><button v-for="[id,label] in [['graph','Схема процесса'],['operations','Операции'],['precedence','Связи']]" :key="id" :class="{active:processView===id}" @click="switchProcessView(id)">{{label}}</button></div>
              <div v-if="processView==='graph'" class="process-editor" :class="{'no-inspector':!inspector||!modal}">
                <ProcessGraph :model="model" :editable="editable" :selected="inspector&&modal?.group==='operations'?model.operations[modal.index]?.id:null" @edit="inspectEntity" @add="inspectEntity" :selected-edge="inspector&&modal?.group==='precedence'?modal.index:null"/>
                <aside v-if="inspector&&modal" class="ws-inspector">
                <form @submit.prevent="commitEntity">
                  <div class="dialog-head"><div><h2>{{modal.index===null?'Добавление объекта':'Свойства объекта'}}</h2><p>{{modal.record.name||schemas[modal.group].title}}</p></div><button type="button" class="ws-btn small" @click="closeModal" aria-label="Закрыть свойства">×</button></div>
                  <div class="dialog-body"><div v-if="modalError" class="ws-notice error" role="alert">{{modalError}}</div><div class="field-grid"><FieldInput v-for="f in modalFields" :key="f.key" :field="f" :record="modal.record" :model="model" :disabled="!editable" :existing="modal.index!==null"/></div></div>
                  <div class="dialog-footer"><button type="button" class="ws-btn small" @click="closeModal">{{editable?'Отмена':'Закрыть'}}</button><button v-if="editable" type="submit" class="ws-btn small primary">Применить</button></div>
                </form>
              </aside>
              </div>
            </template>
            <template v-if="tab==='layout'"><div class="editor-tabs"><button :class="{active:layoutView==='plan'}" @click="layoutView='plan'">План предприятия</button><button :class="{active:layoutView==='table'}" @click="layoutView='table'">Список мест</button></div><SiteLayout v-if="layoutView==='plan'" :model="model" :editable="editable" @add="openEntity" @edit="openEntity" @move="moveLocation" @remove="removeEntity"/></template>
            <LogisticsGraph v-if="tab==='logistics'" :model="model" @edit="openEntity"/>
            <EntityTable v-for="group in (tab==='process'?(processView==='graph'?[]:[processView]):tab==='layout'&&layoutView==='plan'?[]:current.groups)" :key="group" :group="group" :model="model" :editable="editable" @add="openEntity" @edit="openEntity" @remove="removeEntity"/>
          </div>
          <div v-if="tab==='scenario'" class="section-stack">
            <section class="ws-panel">
              <div class="panel-head">
                <div>
                  <div class="section-code">Сравнение сценариев</div>
                  <h2>Проверка решений</h2>
                  <p>Сценарий сравнивается с текущей базой по одинаковым настройкам решателя.</p>
                </div>
                <button v-if="!scenario&&auth.canCalculate" class="ws-btn primary" :disabled="busy" @click="beginScenario">+ Новый сценарий</button>
              </div>
              <template v-if="scenario">
                <label class="ws-field">
                  <span>Причина изменений *</span>
                  <input v-model="reason" maxlength="500" :disabled="busy" placeholder="Например: добавить второго оператора"/>
                </label>
                <div class="scenario-shortcuts">
                  <button v-for="s in sections.filter(s=>s.groups.length||s.id==='overview')" :key="s.id" class="ws-btn small" @click="switchTab(s.id)">{{s.label}} →</button>
                </div>
                <h3>Изменения ({{changes.length}})</h3>
                <div v-if="!changes.length" class="empty-block">Откройте раздел и измените параметр, добавьте или удалите объект.</div>
                <ChangeSummary v-if="changes.length" :changes="changes" :base="plan.model" :projected="scenario.model"/>
                <button class="ws-btn primary" :disabled="busy||!changes.length||!reason.trim()" @click="calculate(true)">Сравнить с базой →</button>
              </template>
              <p v-else class="muted">{{auth.canCalculate?'Создайте изменяемую копию. Например, увеличьте количество операторов и каналов, измените поступление деталей, цену или маршрут.':'Роль наблюдателя позволяет просматривать сохранённые результаты.'}}</p>
            </section>
          </div>
          <div v-if="tab==='analysis'" class="section-stack">
            <p v-if="run" class="ws-notice">Показатели относятся к сохранённому входному снимку, а не к последующим изменениям формы.</p>
            <PlanReport :run="run" :model="model"/>
            <button v-if="run&&auth.isEditor" class="ws-btn" @click="startDraft(run.input_snapshot.base||run.input_snapshot)">Создать модель из входного снимка</button>
          </div>
        </template>
        <template v-if="showHistory||plan&&tab==='history'">
          <div class="workspace-heading">
            <div>
              <div class="section-code">Сохранённые результаты</div>
              <h2>История расчётов</h2>
              <p>Снимки сохраняются на сервере. Открытие результата не изменяет текущую модель.</p>
            </div>
            <button class="ws-btn" :disabled="busy" @click="refreshHistory">Обновить</button>
          </div>
          <section class="ws-panel">
            <label v-if="project" class="check">
              <input type="checkbox" v-model="showAllHistory"/> Показать все модели</label>
            <div class="ws-table-wrap">
              <table class="ws-table">
                <thead>
                  <tr>
                    <th>Модель</th>
                    <th>Тип</th>
                    <th>Дата</th>
                    <th>Действие</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="row in filteredHistory" :key="row.id">
                    <td>{{row.model_name}}</td>
                    <td>{{row.mode==='compare'?'Сценарий':'План'}}</td>
                    <td>{{new Date(row.created_at).toLocaleString('ru-RU')}}</td>
                    <td>
                      <button class="ws-link" :disabled="busy" @click="openRun(row.id)">Открыть →</button>
                    </td>
                  </tr>
                </tbody>
              </table>
              <div v-if="!filteredHistory.length" class="empty-block">Нет сохранённых расчётов</div>
            </div>
          </section>
          <div v-if="!plan&&run" class="section-stack">
            <PlanReport :run="run" :model="run.input_snapshot.base?.model||run.input_snapshot.model"/>
            <button v-if="auth.isEditor" class="ws-btn" @click="startDraft(run.input_snapshot.base||run.input_snapshot)">Создать модель из входного снимка</button>
          </div>
        </template>

      </main>
    </div>
    <dialog ref="modalDialog" class="ws-dialog" @cancel="closeModal" @click.self="closeModal">
      <form v-if="modal&&!inspector" @submit.prevent="commitEntity">
        <div class="dialog-head">
          <div>
            <div class="section-code">{{modal.index===null?'Новая запись':'Параметры объекта'}}</div>
            <h2>{{schemas[modal.group].title}}</h2>
          </div>
          <button type="button" class="ws-btn small" @click="closeModal" aria-label="Закрыть">×</button>
        </div>
        <div class="dialog-body">
          <div v-if="modalError" class="ws-notice error" role="alert">{{modalError}}</div>
          <div class="field-grid">
            <FieldInput v-for="f in modalFields" :key="f.key" :field="f" :record="modal.record" :model="model" :disabled="!editable" :existing="modal.index!==null"/>
          </div>
        </div>
        <div class="dialog-footer">
          <button type="button" class="ws-btn" @click="closeModal">{{editable?'Отмена':'Закрыть'}}</button>
          <button v-if="editable" type="submit" class="ws-btn primary">Применить изменения</button>
        </div>
      </form>
    </dialog>
  </div>
</template>
