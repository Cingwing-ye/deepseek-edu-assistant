<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore, useChatStore } from './stores'

const route = useRoute()
const router = useRouter()
const user = useUserStore()
const chat = useChatStore()

const navItems = [
  { path: '/home', label: '学习档案' },
  { path: '/exercises', label: '习题练习' },
  { path: '/chat', label: '答疑聊天' },
  { path: '/mistakes', label: '错题本' },
  { path: '/diagnosis', label: '学情诊断' },
  { path: '/report', label: '学习报告' }
]

const showShell = computed(() => Boolean(user.token) && route.name !== 'login')

function logout() {
  user.logout()
  chat.$reset()
  router.push('/login')
}
</script>

<template>
  <div v-if="showShell" class="shell">
    <header class="topbar">
      <div class="brand">智数课堂</div>
      <nav class="nav">
        <router-link
          v-for="item in navItems"
          :key="item.path"
          :to="item.path"
          class="nav-link"
          :class="{ active: route.path === item.path }"
        >
          {{ item.label }}
        </router-link>
      </nav>
      <div class="user-area">
        <span class="username">{{ user.username || '已登录用户' }}</span>
        <el-button text size="small" @click="logout">退出</el-button>
      </div>
    </header>
    <main class="content">
      <router-view />
    </main>
  </div>
  <router-view v-else />
</template>

<style scoped>
.shell {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

.topbar {
  position: sticky;
  top: 0;
  z-index: 20;
  height: 64px;
  flex: 0 0 64px;
  display: flex;
  align-items: center;
  gap: 28px;
  padding: 0 24px;
  background: #fff;
  border-bottom: 1px solid #e4e7ed;
  box-sizing: border-box;
}

.brand {
  font-size: 17px;
  font-weight: 600;
  color: #303133;
  white-space: nowrap;
}

.nav {
  display: flex;
  gap: 6px;
  flex: 1;
}

.nav-link {
  padding: 8px 14px;
  border-radius: 6px;
  color: #606266;
  font-size: 14px;
  text-decoration: none;
  white-space: nowrap;
}

.nav-link:hover {
  background: #f5f7fa;
}

.nav-link.active {
  color: #409eff;
  background: #ecf5ff;
  font-weight: 500;
}

.user-area {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: #606266;
  white-space: nowrap;
}

.content {
  flex: 1;
  min-height: 0;
}

@media (max-width: 900px) {
  .topbar {
    gap: 12px;
    padding: 0 12px;
  }
  .username {
    display: none;
  }
  .nav-link {
    padding: 8px 10px;
  }
}
</style>
