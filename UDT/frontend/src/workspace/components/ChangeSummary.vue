<script setup>
import { changeRows, changeLabel } from '../reportView.js';
const props = defineProps({ changes:Array, base:Object, projected:Object });
</script>
<template>
  <div class="change-summary" v-if="changes?.length">
    <article v-for="(c,i) in changes" :key="i" class="change-entry">
      <div class="change-title"><strong>{{changeLabel(c,base,projected)}}</strong><span :class="['change-type',c.action]">{{{add:'Добавлено',update:'Изменено',remove:'Удалено'}[c.action]}}</span></div>
      <div v-for="row in changeRows(c,base,projected)" :key="row.key" class="change-value"><span>{{row.label}}</span><span class="before-value">{{row.before}}</span><span aria-hidden="true">→</span><strong>{{row.after}}</strong><details v-if="row.details"><summary>Состав параметра</summary><div class="change-detail"><div><strong>До</strong><p v-if="!row.details.before.length">Нет записей</p><p v-for="(line,j) in row.details.before" :key="j">{{line}}</p></div><div><strong>После</strong><p v-if="!row.details.after.length">Нет записей</p><p v-for="(line,j) in row.details.after" :key="j">{{line}}</p></div></div></details></div>
      <p v-if="c.reason" class="change-reason">{{c.reason}}</p>
    </article>
  </div>
  <p v-else class="muted">Изменений пока нет.</p>
</template>
