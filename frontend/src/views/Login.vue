<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { login, register } from '../api'
import { useUserStore } from '../stores'

const router = useRouter()
const user = useUserStore()
const mode = ref('login')            // 'login' 或 'register'
const form = ref({ username: '', password: '' })

async function submit() {
  if (!form.value.username.trim() || !form.value.password) {
    return ElMessage.warning('请填写用户名和密码')
  }
  try {
    if (mode.value === 'register') {
      await register(form.value.username, form.value.password)
      ElMessage.success('注册成功，请登录')
      mode.value = 'login'
      return
    }
    const data = await login(form.value.username, form.value.password)
    user.setLogin(data.token, data.username)
    router.push('/guide')
  } catch (e) {
    ElMessage.error(e.message || '登录失败，请检查账号密码')
  }
}
</script>

<template>
  <div class="login-bg">
    <el-card class="login-box">
      <h2 class="title">初中生数学智能助学系统</h2>
      <p class="subtitle">初一初二初三 · 重难点 · 学习计划 · 智能答疑</p>

      <el-tabs v-model="mode" class="tabs">
        <el-tab-pane label="登录" name="login" />
        <el-tab-pane label="注册" name="register" />
      </el-tabs>

      <el-form @submit.prevent="submit">
        <el-form-item label="用户名">
          <el-input v-model="form.username" placeholder="请输入用户名" clearable />
        </el-form-item>
        <el-form-item label="密码">
          <el-input
            v-model="form.password"
            type="password"
            show-password
            placeholder="请输入密码"
            @keyup.enter="submit"
          />
        </el-form-item>
        <el-button type="primary" style="width: 100%" @click="submit">
          {{ mode === 'login' ? '登录' : '注册' }}
        </el-button>
      </el-form>
    </el-card>
  </div>
</template>

<style scoped>
.login-bg {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #e0ecff 0%, #f5f7fa 100%);
}
.login-box { width: 420px; padding: 24px 28px; }
.title { text-align: center; margin: 0 0 6px; font-size: 17px; color: #303133; line-height: 1.4; }
.subtitle { text-align: center; margin: 0 0 18px; font-size: 13px; color: #909399; }
.tabs :deep(.el-tabs__nav-wrap) { display: flex; justify-content: center; }
</style>
