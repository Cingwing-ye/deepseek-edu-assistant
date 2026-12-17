<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useUserStore } from '../stores'

const router = useRouter()
const user = useUserStore()

// 第一步选年级，第二步选服务
const step = ref(0)                       // 0=选年级 1=选服务
const grade = ref(user.grade || '')       // 回填上次选择
const service = ref(user.service || '')

const grades = [
  { value: '初一', desc: '七年级 · 基础夯实' },
  { value: '初二', desc: '八年级 · 能力提升' },
  { value: '初三', desc: '九年级 · 中考冲刺' }
]

const services = [
  { value: 'difficult', title: '重难点罗列', desc: '列出本年级数学核心重难点', icon: '📌' },
  { value: 'plan', title: '制定学习计划', desc: '生成计划并可按学习情况修改', icon: '📅' },
  { value: 'chat', title: '智能问答辅导', desc: '随时提问，AI 分步骤解答', icon: '💬' }
]

function next() {
  if (!grade.value) return ElMessage.warning('请先选择年级')
  step.value = 1
}

function finish() {
  if (!service.value) return ElMessage.warning('请选择需要的数学服务')
  user.setProfile(grade.value, service.value)
  // 按所选服务跳到对应功能页
  router.push('/' + service.value)
}
</script>

<template>
  <div class="guide-bg">
    <el-card class="guide-box">
      <h2 class="title">欢迎，{{ user.username }} 同学</h2>
      <p class="subtitle">先告诉我们你的情况，为你定制数学学习助手</p>

      <el-steps :active="step" align-center finish-status="success" class="steps">
        <el-step title="选择年级" />
        <el-step title="选择服务" />
      </el-steps>

      <!-- 第一步：选年级 -->
      <div v-if="step === 0" class="panel">
        <div class="panel-title">你现在读初中几年级？</div>
        <div class="card-grid">
          <div
            v-for="g in grades"
            :key="g.value"
            class="choice-card"
            :class="{ active: grade === g.value }"
            @click="grade = g.value"
          >
            <div class="choice-main">{{ g.value }}</div>
            <div class="choice-desc">{{ g.desc }}</div>
          </div>
        </div>
        <el-button type="primary" class="next-btn" @click="next">下一步</el-button>
      </div>

      <!-- 第二步：选服务 -->
      <div v-else class="panel">
        <div class="panel-title">你在数学学科需要什么服务？（{{ grade }}）</div>
        <div class="card-grid">
          <div
            v-for="s in services"
            :key="s.value"
            class="choice-card service-card"
            :class="{ active: service === s.value }"
            @click="service = s.value"
          >
            <div class="choice-icon">{{ s.icon }}</div>
            <div class="choice-main">{{ s.title }}</div>
            <div class="choice-desc">{{ s.desc }}</div>
          </div>
        </div>
        <div class="btn-row">
          <el-button @click="step = 0">上一步</el-button>
          <el-button type="primary" @click="finish">进入系统</el-button>
        </div>
      </div>
    </el-card>
  </div>
</template>

<style scoped>
.guide-bg {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #e8f0fe 0%, #f5f7fa 100%);
}
.guide-box { width: 720px; padding: 28px 32px; }
.title { text-align: center; margin: 0 0 6px; font-size: 21px; color: #303133; }
.subtitle { text-align: center; margin: 0 0 24px; font-size: 13px; color: #909399; }
.steps { margin-bottom: 28px; }
.panel-title { text-align: center; font-size: 16px; font-weight: 600; margin-bottom: 20px; color: #606266; }
.card-grid { display: flex; gap: 16px; justify-content: center; flex-wrap: wrap; }
.choice-card {
  width: 180px;
  min-height: 110px;
  border: 2px solid #e4e7ed;
  border-radius: 12px;
  padding: 18px 12px;
  text-align: center;
  cursor: pointer;
  transition: all .2s;
  background: #fff;
}
.choice-card:hover { border-color: #409eff; transform: translateY(-2px); }
.choice-card.active { border-color: #409eff; background: #ecf5ff; box-shadow: 0 4px 12px rgba(64,158,255,.2); }
.choice-icon { font-size: 28px; margin-bottom: 6px; }
.choice-main { font-size: 17px; font-weight: 600; color: #303133; margin-bottom: 6px; }
.choice-desc { font-size: 12px; color: #909399; line-height: 1.5; }
.next-btn { display: block; margin: 24px auto 0; width: 160px; }
.btn-row { display: flex; justify-content: center; gap: 12px; margin-top: 24px; }
</style>
