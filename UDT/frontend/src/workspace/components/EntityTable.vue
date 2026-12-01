<script setup>
import { computed, ref } from 'vue';
import { schemas, labelFor } from '../schema.js';
import { format } from '../api.js';
const props = defineProps({ group: String, model: Object, editable: Boolean });
const emit = defineEmits(['edit', 'add', 'remove']);
const search = ref('');
const schema = computed(() => schemas[props.group]);
const visible = computed(() => props.model[props.group].map((row, index) => ({ row, index })).filter(({ row }) => Object.values(row).filter(x => typeof x === 'string').join(' ').toLowerCase().includes(search.value.toLowerCase())));
function display(row, key, group) { let value = row[key]; if (group)
    return labelFor(props.model, group, value); const f = schema.value.fields.find(f => f.key === key); if (f?.values)
    return f.values[value] || format(value); if (key === 'cycle_seconds' && value == null && row.steps?.length)
    return format(row.steps.reduce((s, x) => s + x.seconds, 0)) + ' (элементы)'; return format(value); }
</script>
<template>
  <section class="ws-panel entity-panel">
    <div class="panel-head">
      <div>
        
        <h2>{{schema.title}}</h2>
        <p>{{schema.description}}</p>
      </div>
      <button v-if="editable" class="ws-btn primary" @click="emit('add',group)">+ Добавить {{schema.singular}}</button>
    </div>
    <div class="table-toolbar">
      <input v-model="search" type="search" placeholder="Поиск по названию или ID" aria-label="Поиск"/>
      <span class="muted">{{visible.length}} из {{model[group].length}}</span>
    </div>
    <div class="ws-table-wrap">
      <table class="ws-table">
        <thead>
          <tr>
            <th v-if="group!=='precedence'">Название</th>
            <th v-for="col in schema.columns" :key="col[0]">{{col[1]}}</th>
            <th>Действия</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="{row,index} in visible" :key="row.id||index">
            <td v-if="group!=='precedence'">
              <button class="ws-link record-name" @click="emit('edit',group,index)">{{row.name}}</button>
              
            </td>
            <td v-for="col in schema.columns" :key="col[0]">{{display(row,col[0],col[2])}}</td>
            <td class="actions-cell">
              <button class="ws-link" @click="emit('edit',group,index)">{{editable?'Изменить':'Открыть'}}</button>
              <button v-if="editable" class="ws-link danger" @click="emit('remove',group,index)">Удалить</button>
            </td>
          </tr>
        </tbody>
      </table>
      <div v-if="!visible.length" class="empty-block">{{search?'Ничего не найдено':'Здесь пока нет данных'}}</div>
    </div>
  </section>
</template>
