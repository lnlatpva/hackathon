<script setup>
import { ref, computed } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useAuthStore } from '../stores/auth';
import { errorMessage } from '../api/client';
import './workspace.css';
import ThemePicker from './components/ThemePicker.vue';
const auth = useAuthStore(), route = useRoute(), router = useRouter();
const login = ref(''), password = ref(''), setup = ref(false), show = ref(false), busy = ref(false), error = ref('');
const ready = computed(() => login.value.trim().length >= 3 && password.value.length >= (setup.value ? 12 : 1));
async function submit() { if (!ready.value || busy.value)
    return; busy.value = true; error.value = ''; try {
    await auth.login(login.value.trim(), password.value, setup.value);
    const target = route.query.redirect;
    await router.replace(typeof target === 'string' && target.startsWith('/') && !target.startsWith('//') ? target : '/workspace');
}
catch (e) {
    error.value = errorMessage(e);
}
finally {
    busy.value = false;
} }
</script>
<template>
  <main class="ws-login">
    <section class="login-art">
      <div class="ws-brand">
        <span class="brand-emblem">
          <svg viewBox="0 0 32 32">
            <path d="M4 10 16 3 28 10 28 22 16 29 4 22Z M4 10 16 17 28 10 M16 17V29" stroke="currentColor" fill="none" stroke-width="1.7"/>
          </svg>
        </span>
        <span>
          <b>UDT<span>.</span>
          </b>
          <small>ПРОИЗВОДСТВЕННАЯ СИСТЕМА</small>
        </span>
      </div>
      <div><h1>Универсальный цифровой двойник</h1><p>Моделирование и планирование производственных процессов.</p></div>

    </section>
    <section class="login-form-new">
      <div class="login-theme"><ThemePicker/></div>
      <form @submit.prevent="submit">
        <h2>{{setup?'Создать администратора':'Вход в систему'}}</h2>
        <p>{{setup?'Создайте первую учётную запись администратора.':'Введите данные вашей учётной записи.'}}</p>
        <label class="ws-field">
          <span>Логин</span>
          <input v-model="login" required minlength="3" autocomplete="username" autofocus :disabled="busy"/>
        </label>
        <label class="ws-field">
          <span>Пароль</span>
          <input v-model="password" :type="show?'text':'password'" required :minlength="setup?12:1" :autocomplete="setup?'new-password':'current-password'" :disabled="busy"/>
        </label>
        <label class="check">
          <input type="checkbox" v-model="show"/> Показать пароль</label>
        <div v-if="error" class="ws-notice error" role="alert">{{error}}</div>
        <button class="ws-btn primary" :disabled="!ready||busy" type="submit">{{busy?'Подключение…':setup?'Создать администратора':'Войти'}}</button>
        <button type="button" class="ws-link" :disabled="busy" @click="setup=!setup;error=''">{{setup?'Вернуться ко входу':'Первый запуск? Создать администратора'}}</button>
      </form>
    </section>
  </main>
</template>
