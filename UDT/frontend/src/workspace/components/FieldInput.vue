<script setup>
// Универсальное поле формы: вложенные списки, ссылки на объекты и явные неизвестные значения.
import { computed } from 'vue';
import { copy } from '../api.js';
defineOptions({ name: 'FieldInput' });
const props = defineProps({ field: Object, record: Object, model: Object, disabled: Boolean, existing: Boolean });
const f = computed(() => props.field);
const group = computed(() => f.value.dynamic ? f.value.dynamic.groups[props.record[f.value.dynamic.field]] : f.value.group);
const options = computed(() => props.model[group.value] || []);
const value = computed(() => props.record[f.value.key]);
const locked = computed(() => props.disabled || (props.existing && f.value.immutable));
function set(v) { props.record[f.value.key] = v; }
function add() { if (f.value.key === 'steps')
    props.record.cycle_seconds = null; set([...(value.value || []), copy(typeof f.value.defaults === 'function' ? f.value.defaults() : f.value.defaults)]); }
function remove(i) { set(value.value.filter((_, index) => index !== i)); }
function toggle(id, checked) { set(checked ? [...(value.value || []), id] : (value.value || []).filter(x => x !== id)); }
</script>
<template>
  <div v-if="f.type==='rows'" class="field-wide nested-field">
    <div class="nested-head">
      <strong>{{f.label}}</strong>
      <button v-if="!locked" type="button" class="ws-btn small" @click="add">+ Добавить</button>
    </div>
    <p v-if="!value?.length" class="muted">{{f.minRows?'Требуется хотя бы одна строка.':'Нет назначений'}}</p>
    <div v-for="(row,i) in value" :key="i" class="nested-row">
      <div class="field-grid">
        <FieldInput v-for="child in f.fields" :key="child.key" :field="child" :record="row" :model="model" :disabled="locked" :existing="true"/>
      </div>
      <button v-if="!locked" class="ws-link danger" type="button" @click="remove(i)">Удалить строку</button>
    </div>
  </div>
  <fieldset v-else-if="f.type==='many'" class="field-wide many-field" :disabled="locked">
    <legend>{{f.label}}</legend>
    <label v-if="f.nullable" class="check">
      <input type="checkbox" :checked="value===null" @change="set($event.target.checked?null:[])"/> Не задано (неизвестно)</label>
    <div v-if="value!==null" class="check-list">
      <label v-for="o in options" :key="o.id" class="check">
        <input type="checkbox" :checked="(value||[]).includes(o.id)" @change="toggle(o.id,$event.target.checked)"/>{{o.name}}</label>
      <span v-if="!options.length" class="muted">Сначала добавьте объекты</span>
      <label v-for="id in (value||[]).filter(x=>!options.some(o=>o.id===x))" :key="id" class="check danger">
        <input type="checkbox" checked @change="toggle(id,false)"/>Удалённый объект: {{id}}</label>
    </div>
  </fieldset>
  <label v-else-if="f.type==='flag'" class="field-wide check flag-field">
    <input type="checkbox" :checked="value" :disabled="locked" @change="set($event.target.checked)"/>
    <span>{{f.label}}<small v-if="f.help">{{f.help}}</small>
    </span>
  </label>
  <label v-else class="ws-field">
    <span>{{f.label}}{{f.required?' *':''}}</span>
    <select v-if="f.type==='choice'||f.type==='reference'" :value="value==null?'':String(value)" :required="f.required" :disabled="locked" @change="set($event.target.value===''?(f.nullable?null:''):f.boolean?$event.target.value==='true':$event.target.value)">
      <option value="">{{f.nullable?'Не задано':'Выберите'}}</option>
      <template v-if="f.type==='reference'">
        <option v-if="value&&!options.some(o=>o.id===value)" :value="value">Не найден: {{value}}</option>
        <option v-for="o in options" :key="o.id" :value="o.id">{{o.name}}</option>
      </template>
      <template v-else>
        <option v-for="(label,key) in f.values" :key="key" :value="key">{{label}}</option>
      </template>
    </select>
    <input v-else-if="f.type==='number'" type="number" :value="value??''" :required="f.required" :min="f.positive?(f.integer?1:0):f.min" :max="f.max" :step="f.integer?1:'any'" :disabled="locked" :placeholder="f.nullable?'Неизвестно':'0'" @input="set($event.target.value===''?null:Number($event.target.value))"/>
    <input v-else :value="value??''" :required="f.required" :maxlength="f.max" :pattern="f.pattern" :disabled="locked" @input="set($event.target.value)"/>
    <small v-if="f.help">{{f.help}}</small>
  </label>
</template>
