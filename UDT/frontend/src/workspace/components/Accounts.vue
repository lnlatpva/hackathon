<script setup>
import { ref } from 'vue';
import { request } from '../api.js';
const login = ref(''), password = ref(''), role = ref('observer'), busy = ref(false), error = ref(''), created = ref(null);
async function submit() { busy.value = true; error.value = ''; created.value = null; try {
    created.value = await request('/users', 'POST', { login: login.value.trim(), password: password.value, role: role.value });
    login.value = '';
    password.value = '';
    role.value = 'observer';
}
catch (e) {
    error.value = e.message;
}
finally {
    busy.value = false;
} }
</script>
<template>
  <div class="workspace-heading">
    <div>
      <div class="section-code">УПРАВЛЕНИЕ ДОСТУПОМ</div>
      <h1>Пользователи</h1>
      <p>Создание учётной записи через действующий API администратора.</p>
    </div>
  </div>
  <section class="ws-panel">
    <div class="panel-head">
      <div>
        <h2>Новый пользователь</h2>
        <p>В текущем API есть создание, но нет списка, смены роли и удаления пользователей.</p>
      </div>
    </div>
    <form class="field-grid" @submit.prevent="submit">
      <label class="ws-field">
        <span>Логин *</span>
        <input v-model="login" required minlength="3" maxlength="120" autocomplete="off" :disabled="busy"/>
      </label>
      <label class="ws-field">
        <span>Пароль *</span>
        <input v-model="password" required minlength="12" maxlength="256" type="password" autocomplete="new-password" :disabled="busy"/>
      </label>
      <label class="ws-field">
        <span>Роль</span>
        <select v-model="role" :disabled="busy">
          <option value="observer">Наблюдатель</option>
          <option value="manager">Руководитель</option>
          <option value="technologist">Технолог</option>
          <option value="administrator">Администратор</option>
        </select>
      </label>
      <div class="field-wide ws-notice error" v-if="error" role="alert">{{error}}</div>
      <div class="field-wide ws-notice success" v-if="created" role="status">Пользователь {{created.login}} создан.</div>
      <div class="field-wide">
        <button class="ws-btn primary" :disabled="busy||login.trim().length<3||password.length<12">{{busy?'Создаём…':'Создать пользователя'}}</button>
      </div>
    </form>
  </section>
</template>
