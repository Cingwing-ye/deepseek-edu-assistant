import { createRouter, createWebHistory } from 'vue-router'
import Login from '../views/Login.vue'
import Guide from '../views/Guide.vue'
import Home from '../views/Home.vue'
import Difficult from '../views/Difficult.vue'
import Plan from '../views/Plan.vue'
import Chat from '../views/Chat.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', component: Login },
    { path: '/guide', component: Guide, meta: { requiresAuth: true } },
    { path: '/home', component: Home, meta: { requiresAuth: true } },
    { path: '/difficult', component: Difficult, meta: { requiresAuth: true } },
    { path: '/plan', component: Plan, meta: { requiresAuth: true } },
    { path: '/chat', component: Chat, meta: { requiresAuth: true } },
    { path: '/', redirect: '/login' }
  ]
})

// 全局守卫：需要登录的页面如果没 token，跳回登录页
router.beforeEach((to) => {
  const token = localStorage.getItem('token')
  if (to.meta.requiresAuth && !token) return '/login'
})

export default router
