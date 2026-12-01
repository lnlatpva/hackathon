import { test } from 'node:test';
import assert from 'node:assert/strict';
import { wrapLabel, arrangeNodes } from '../src/workspace/graphLayout.js';
test('Длинное название переносится без потери слов', () => {
  const name='Сборка корпуса пилота и крышки нижней';
  const lines=wrapLabel(name);
  assert.equal(lines.join(' '),name);
  assert.ok(lines.length>1 && lines.every(x=>x.length<=22));
});
test('Длинный идентификатор без пробелов не обрезается', () => {
  const name='Оченьдлинноеназваниебезпробеловипереносов';
  assert.equal(wrapLabel(name).join(''),name);
});
test('Блоки не пересекаются при автоматической расстановке и длинных названиях', () => {
  const ops=[{id:'a',name:'Очень длинное название операции которое должно отображаться на нескольких строках'},{id:'b',name:'Б'},{id:'c',name:'В'}];
  const graph=arrangeNodes(ops,[{before_id:'a',after_id:'c'}]);
  assert.ok(graph.byId.b.y>graph.byId.a.y+graph.byId.a.height);
  assert.ok(graph.byId.c.x>graph.byId.a.x+200);
});
test('Ручные координаты не меняют входную модель и учитываются в границах схемы', () => {
  const ops=[{id:'a',name:'А'}];
  const graph=arrangeNodes(ops,[],{a:{x:800,y:600}});
  assert.equal(graph.byId.a.x,800);
  assert.ok(graph.width>=1000 && graph.height>=680);
  assert.deepEqual(ops,[{id:'a',name:'А'}]);
});
test('Незавершённый граф и циклическая связь не блокируют отрисовку', () => {
  const ops=[{id:'a',name:'А'},{id:'b',name:'Б'}];
  assert.equal(arrangeNodes(ops,[{before_id:'a',after_id:'b'},{before_id:'b',after_id:'a'},{before_id:'z',after_id:'a'}]).nodes.length,2);
});
