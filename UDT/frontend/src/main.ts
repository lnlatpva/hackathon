import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import { router } from './router'
import './style.css'
import './workspace/theme.css'
import './workspace/legacy-theme.css'
import { initTheme } from './workspace/theme.js'

initTheme()

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.mount('#app')
