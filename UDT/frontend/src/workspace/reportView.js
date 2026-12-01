import { schemas, modelFields, labelFor } from './schema.js';
import { format } from './api.js';
// Отображаем параметры понятными названиями из форм, а не техническими ключами JSON.
export function changeLabel(change, base, projected) {
  const group = change.entity;
  if (group === 'model') return 'Настройки модели';
  const found = projected?.[group]?.find(row => row.id === change.entity_id) || base?.[group]?.find(row => row.id === change.entity_id);
  return `${schemas[group]?.title || group} · ${found?.name || change.entity_id}`;
}
export function fieldLabel(group, key) {
  if (group==='model' && key==='precedence') return 'Связи между операциями';
  return (group === 'model' ? modelFields : schemas[group]?.fields || []).find(f => f.key === key)?.label || key;
}
export function fieldValue(group, key, value, model) {
  const f = (group === 'model' ? modelFields : schemas[group]?.fields || []).find(f=>f.key===key);
  if (value == null) return 'Не задано';
  if (typeof value === 'boolean') return value?'Да':'Нет';
  if (f?.values) return f.values[value] || format(value);
  if (f?.type==='reference' && f.group) return labelFor(model,f.group,value);
  if (Array.isArray(value)) return `${value.length} записей`;
  if (typeof value==='object') return 'Составной параметр';
  return format(value);
}
// Восстанавливаем названия из снимка сценария, не используем текущую рабочую модель.
export function projectedNames(base, changes) {
  if (!base) return null;
  const model = JSON.parse(JSON.stringify(base));
  for (const c of changes || []) {
    if (c.entity==='model') { Object.assign(model,c.values); continue; }
    const rows=model[c.entity]; if(!Array.isArray(rows)) continue;
    const i=rows.findIndex(r=>r.id===c.entity_id);
    if(c.action==='add') rows.push({id:c.entity_id,...c.values});
    if(c.action==='update'&&i>=0) Object.assign(rows[i],c.values);
    if(c.action==='remove'&&i>=0) rows.splice(i,1);
  }
  return model;
}
// Детализация составных изменений: названия материалов и полей вместо JSON-ключей.
function detailLines(group,key,value,model) {
  if (value==null) return ['Не задано'];
  const field=(group==='model'?modelFields:schemas[group]?.fields||[]).find(f=>f.key===key);
  if (field?.type==='many') return value.map(id=>labelFor(model,field.group,id));
  if (!Array.isArray(value)) return [format(value)];
  const fields=group==='model'&&key==='precedence'?schemas.precedence.fields:field?.fields;
  if (!fields) return value.map(v=>format(v));
  return value.map(row=>fields.filter(f=>!['id','source'].includes(f.key)).map(f=>{
    const v=row[f.key];
    const shown=v==null?'—':f.group?labelFor(model,f.group,v):f.values?f.values[v]||format(v):typeof v==='boolean'?(v?'Да':'Нет'):format(v);
    return `${f.label}: ${shown}`;
  }).join(' · '));
}
export function changeRows(change, base, projected) {
  const group=change.entity;
  const before=group==='model'?base:base?.[group]?.find(r=>r.id===change.entity_id);
  const after=group==='model'?projected:projected?.[group]?.find(r=>r.id===change.entity_id);
  const keys=Object.keys(change.values || {});
  return keys.map(key=>({key,label:fieldLabel(group,key),before:before?fieldValue(group,key,before[key],base):'—',after:after?fieldValue(group,key,after[key],projected):'—',details: Array.isArray(change.values[key]) || typeof change.values[key]==='object'&&change.values[key]!==null ? {before:detailLines(group,key,before?.[key],base),after:detailLines(group,key,after?.[key],projected)} : null}));
}
export function deltaClass(key,value) {
  if (value==null||!Number.isFinite(value)||value===0) return '';
  // Рост выручки, выпуска и прибыли — положительный; рост затрат или времени — отрицательный.
  const good=['total_cost','unit_cost','lead_seconds'].includes(key)?value<0:value>0;
  return good?'positive':'negative';
}
export function percentWidth(value, max=100) { return value==null||!Number.isFinite(value)||!Number.isFinite(max)||max<=0?0:Math.min(100,Math.max(0,100*value/max)); }
