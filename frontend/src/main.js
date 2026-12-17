import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import 'katex/dist/katex.min.css'
import router from './router'
import App from './App.vue'
import './style.css'

const app = createApp(App)
app.use(createPinia())   // 装状态管理
app.use(router)          // 装路由
app.use(ElementPlus)     // 装 UI 组件库
app.mount('#app')
