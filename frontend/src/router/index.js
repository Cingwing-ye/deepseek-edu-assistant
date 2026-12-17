import { createRouter, createWebHistory } from 'vue-router'
import Login from '../views/Login.vue'
import Chat from '../views/Chat.vue'

// 后端签发的 token 形如 base64url(payload).signature，payload 中带 exp
function isTokenValid() {
  const token = localStorage.getItem('token')
  if (!token) return false
  try {
    const parts = token.split('.')
    if (parts.length < 1 || parts.length > 3) return false
    const raw = parts[parts.length === 3 ? 1 : 0]
    const base64 = raw.replace(/-/g, '+').replace(/_/g, '/')
    const padded = base64 + '='.repeat((4 - (base64.length % 4)) % 4)
    const payload = JSON.parse(atob(padded))
    if (!payload.exp) return true
    return payload.exp * 1000 > Date.now()
  } catch {
    return false
  }
}

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', component: Login },
    { path: '/chat', component: Chat, meta: { requiresAuth: true } },
    { path: '/', redirect: '/chat' }
  ]
})

router.beforeEach((to, from, next) => {
  const loggedIn = isTokenValid()
  if (to.meta.requiresAuth && !loggedIn) {
    return next({ path: '/login', query: { redirect: to.fullPath } })
  }
  if (to.path === '/login' && loggedIn) {
    return next('/chat')
  }
  next()
})

export default router
