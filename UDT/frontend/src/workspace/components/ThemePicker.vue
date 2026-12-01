<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue';
import { Sun, Moon, Monitor } from 'lucide-vue-next';
import { setTheme } from '../theme.js';
const mode = ref(document.documentElement.dataset.themeMode || 'system');
const icons = { light: Sun, dark: Moon, system: Monitor };
function change(event) { mode.value = event.target.value; setTheme(mode.value); }
function sync() { mode.value = document.documentElement.dataset.themeMode || 'system'; }
let observer;
onMounted(() => { observer = new MutationObserver(sync); observer.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme-mode'] }); });
onBeforeUnmount(() => observer?.disconnect());
</script>
<template>
  <label class="theme-picker" title="Тема оформления">
    <component :is="icons[mode]" :size="16" aria-hidden="true"/>
    <select :value="mode" @change="change" aria-label="Тема оформления">
      <option value="light">Светлая</option><option value="dark">Тёмная</option><option value="system">Системная</option>
    </select>
  </label>
</template>
