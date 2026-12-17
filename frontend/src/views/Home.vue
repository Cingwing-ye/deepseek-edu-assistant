<script setup>
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useUserStore } from '../stores'

const router = useRouter()
const user = useUserStore()

function go(path) {
  router.push(path)
}

function reselect() {
  // 重新走引导流程
  router.push('/guide')
}

function logout() {
  user.logout()
  router.push('/login')
}
</script>

<template>
  <div class="home-bg">
    <div class="topbar">
      <div class="brand">初中生数学智能助学系统</div>
      <div class="top-right">
        <span class="user-info">{{ user.username }} · {{ user.grade || '未选年级' }}</span>
        <el-button text @click="reselect">重新选择</el-button>
        <el-button text @click="logout">退出</el-button>
      </div>
    </div>

    <div class="content">
      <h1 class="greeting">你好，{{ user.username }} 同学 👋</h1>
      <p class="hint">当前年级：<b>{{ user.grade }}</b> · 根据需要选择数学服务</p>

      <div class="feature-grid">
        <el-card class="feature-card" shadow="hover" @click="go('/difficult')">
          <div class="feature-icon">📌</div>
          <h3>重难点罗列</h3>
          <p>快速掌握 {{ user.grade }} 数学的核心重难点，学有方向</p>
          <el-button type="primary" plain>查看详情</el-button>
        </el-card>

        <el-card class="feature-card" shadow="hover" @click="go('/plan')">
          <div class="feature-icon">📅</div>
          <h3>学习计划</h3>
          <p>定制专属学习计划，并可根据你的学习情况灵活调整</p>
          <el-button type="success" plain>制定计划</el-button>
        </el-card>

        <el-card class="feature-card" shadow="hover" @click="go('/chat')">
          <div class="feature-icon">💬</div>
          <h3>智能问答</h3>
          <p>遇到不会的题随时提问，AI 分步骤耐心解答</p>
          <el-button type="warning" plain>开始提问</el-button>
        </el-card>
      </div>
    </div>
  </div>
</template>

<style scoped>
.home-bg { min-height: 100vh; background: linear-gradient(135deg, #eef3ff 0%, #f5f7fa 100%); }
.topbar {
  height: 60px; background: #fff; border-bottom: 1px solid #eaeaea;
  display: flex; align-items: center; justify-content: space-between; padding: 0 28px;
}
.brand { font-size: 16px; font-weight: 600; color: #303133; }
.top-right { display: flex; align-items: center; gap: 8px; }
.user-info { font-size: 13px; color: #606266; margin-right: 8px; }
.content { max-width: 1000px; margin: 0 auto; padding: 48px 20px; }
.greeting { font-size: 26px; color: #303133; margin: 0 0 8px; }
.hint { font-size: 14px; color: #909399; margin: 0 0 32px; }
.feature-grid { display: flex; gap: 24px; flex-wrap: wrap; }
.feature-card { width: 290px; cursor: pointer; text-align: center; padding: 20px 16px; transition: transform .2s; }
.feature-card:hover { transform: translateY(-4px); }
.feature-icon { font-size: 44px; margin-bottom: 12px; }
.feature-card h3 { font-size: 18px; margin: 0 0 10px; color: #303133; }
.feature-card p { font-size: 13px; color: #909399; line-height: 1.6; min-height: 62px; margin: 0 0 16px; }
</style>
