import { test } from 'node:test';
import assert from 'node:assert/strict';
import { resolveTheme, readTheme, applyTheme, initTheme, setTheme, themeKey } from '../src/workspace/theme.js';

test('Явный выбор светлой и тёмной темы не зависит от ОС', () => {
  assert.equal(resolveTheme('light', true), 'light');
  assert.equal(resolveTheme('dark', false), 'dark');
});
test('Системная тема соответствует настройкам ОС', () => {
  assert.equal(resolveTheme('system', true), 'dark');
  assert.equal(resolveTheme('system', false), 'light');
});
test('Сохранённый режим восстанавливается, неизвестный заменяется системным', () => {
  assert.equal(readTheme({ getItem: key => key === themeKey ? 'dark' : null }), 'dark');
  assert.equal(readTheme({ getItem: () => 'invalid' }), 'system');
  assert.equal(readTheme({ getItem: () => { throw new Error('blocked'); } }), 'system');
});
test('Режим и итоговая тема сохраняются раздельно в DOM', () => {
  const root = { dataset: {} };
  applyTheme('system', root, true);
  assert.deepEqual(root.dataset, { theme: 'dark', themeMode: 'system' });
});
test('Изменение системной настройки, ручной режим, сохранение и синхронизация', () => {
  const root = { dataset: {} }, values = new Map(), events = {};
  const media = { matches: false, addEventListener: (_, fn) => { events.media = fn; } };
  globalThis.document = { documentElement: root, querySelector: () => null };
  globalThis.window = { localStorage: { getItem: k => values.get(k), setItem: (k,v) => values.set(k,v) }, matchMedia: () => media, addEventListener: (k,fn) => { events[k] = fn; } };
  try {
    initTheme(); assert.equal(root.dataset.theme, 'light');
    media.matches = true; events.media(); assert.equal(root.dataset.theme, 'dark');
    setTheme('light'); assert.equal(values.get(themeKey), 'light');
    events.media(); assert.equal(root.dataset.theme, 'light');
    events.storage({ key: themeKey, newValue: 'dark' }); assert.equal(root.dataset.theme, 'dark');
    events.storage({ key: themeKey, newValue: 'system' }); media.matches = false; events.media(); assert.equal(root.dataset.theme, 'light');
    setTheme('invalid'); assert.equal(root.dataset.themeMode, 'system');
  } finally { delete globalThis.window; delete globalThis.document; }
});
