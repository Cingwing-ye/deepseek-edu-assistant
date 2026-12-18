<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { login, register } from '../api'
import { useUserStore } from '../stores'

const router = useRouter()
const route = useRoute()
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
      form.value.password = ''
      ElMessage.success('注册成功，请登录')
      mode.value = 'login'
      return
    }
    const data = await login(form.value.username, form.value.password)
    user.setLogin(data.token, form.value.username.trim())
    const redirect = route.query.redirect
    const target = typeof redirect === 'string' ? redirect : '/home'
    router.push(target.startsWith('/') && !target.startsWith('//') ? target : '/home')
  } catch (e) {
    if (mode.value === 'register') {
      if (e.message === '用户名已存在') {
        form.value.password = ''
        ElMessage.error('用户名已存在，请直接登录')
        mode.value = 'login'
      } else {
        ElMessage.error(e.message || '注册失败')
      }
      return
    }

    form.value.username = ''
    form.value.password = ''
    ElMessage.error('用户名或密码错误，若未注册请先注册')
  }
}
</script>

<template>
  <div class="login-bg">
    <el-card class="login-box">
      <h2 class="title">智数课堂</h2>
      <p class="subtitle">初中数学 · 智能辅导 · 主动学情建议</p>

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
.title { text-align: center; margin: 0 0 6px; font-size: 20px; color: #303133; }
.subtitle { text-align: center; margin: 0 0 18px; font-size: 13px; color: #909399; }
.tabs :deep(.el-tabs__nav-wrap) { display: flex; justify-content: center; }
</style>
