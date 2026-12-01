// Тема хранится в браузере; системная тема обновляется без перезагрузки.
export const themeKey = 'udt.theme';
export const themeModes = ['light', 'dark', 'system'];
let currentMode = 'system';
export function resolveTheme(mode, systemDark) {
  return mode === 'dark' || (mode === 'system' && systemDark) ? 'dark' : 'light';
}
export function readTheme(storage) {
  try { const mode = storage.getItem(themeKey); return themeModes.includes(mode) ? mode : 'system'; }
  catch { return 'system'; }
}
export function applyTheme(mode, root, systemDark) {
  root.dataset.theme = resolveTheme(mode, systemDark);
  root.dataset.themeMode = mode;
}
function refreshTheme() {
  applyTheme(currentMode, document.documentElement, window.matchMedia('(prefers-color-scheme: dark)').matches);
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', document.documentElement.dataset.theme === 'dark' ? '#101722' : '#12315b');
}
export function initTheme() {
  try { currentMode = readTheme(window.localStorage); } catch { currentMode = 'system'; }
  refreshTheme();
  window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', refreshTheme);
  window.addEventListener('storage', event => {
    if (event.key === themeKey || event.key === null) {
      currentMode = themeModes.includes(event.newValue) ? event.newValue : 'system';
      refreshTheme();
    }
  });
}
export function setTheme(mode) {
  if (!themeModes.includes(mode)) return;
  currentMode = mode;
  try { window.localStorage.setItem(themeKey, mode); } catch { /* Выбор действует до закрытия страницы. */ }
  refreshTheme();
}
