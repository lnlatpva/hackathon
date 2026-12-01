<script setup lang="ts">
import { ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import * as echarts from 'echarts/core'
import { BarChart, LineChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, LegendComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { EChartsCoreOption, EChartsType } from 'echarts/core'
echarts.use([BarChart, LineChart, GridComponent, TooltipComponent, LegendComponent, CanvasRenderer])
const props = defineProps<{ option: EChartsCoreOption; height?: number }>()
const chart = ref<HTMLElement | null>(null)
let instance: EChartsType | undefined
let observer: ResizeObserver | undefined
let themeObserver: MutationObserver | undefined
// Цвета подписей и сетки следуют общей теме, значения графиков остаются неизменными.
function render() {
  if (!instance && chart.value) instance = echarts.init(chart.value)
  const styles = getComputedStyle(document.documentElement)
  const muted = styles.getPropertyValue('--udt-muted').trim()
  const line = styles.getPropertyValue('--udt-line').trim()
  const accent = styles.getPropertyValue('--udt-accent').trim()
  const palette: Record<string, string> = {
    '#718096': muted, '#8691a6': muted, '#8792a5': muted,
    '#e9edf4': line, '#e2e8f0': line, '#617cf0': accent,
    'rgba(97,124,240,.08)': document.documentElement.dataset.theme === 'dark' ? 'rgba(96,165,250,.13)' : 'rgba(35,100,210,.08)'
  }
  // Опции этих графиков содержат только сериализуемые данные и параметры ECharts.
  const themed = JSON.parse(JSON.stringify(props.option), (_key, value) => typeof value === 'string' ? palette[value] ?? value : value)
  instance?.setOption(themed, { notMerge: true })
}
onMounted(async () => { await nextTick(); render(); if (chart.value) { observer = new ResizeObserver(() => instance?.resize()); observer.observe(chart.value) }; themeObserver = new MutationObserver(render); themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] }) })
watch(() => props.option, render, { deep: true })
onBeforeUnmount(() => { observer?.disconnect(); themeObserver?.disconnect(); instance?.dispose(); instance = undefined })
</script>
<template><div ref="chart" class="kpi-chart" :style="{height: `${height || 300}px`}" role="img" aria-label="График производственных показателей" /></template>
