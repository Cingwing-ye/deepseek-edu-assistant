<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { generatePlan, revisePlan } from '../api'
import { useUserStore } from '../stores'
import { renderMarkdown } from '../utils/markdown'

const router = useRouter()
const user = useUserStore()

// 阶段 1：制定计划
const goal = ref('')
const plan = ref('')
const generating = ref(false)

// 阶段 2：按学习情况修改
const situation = ref('')
const revising = ref(false)

async function createPlan() {
  if (!goal.value.trim()) return ElMessage.warning('请先填写你的学习目标')
  generating.value = true
  try {
    const data = await generatePlan(user.grade, goal.value.trim())
    plan.value = data.plan || ''
    ElMessage.success('学习计划已生成')
  } catch (e) {
    ElMessage.error(e.message || '生成计划失败')
  } finally {
    generating.value = false
  }
}

async function modifyPlan() {
  if (!situation.value.trim()) return ElMessage.warning('请填写你当前的学习情况')
  revising.value = true
  try {
    const data = await revisePlan(user.grade, plan.value, situation.value.trim())
    plan.value = data.plan || ''
    ElMessage.success('计划已根据你的学习情况调整')
  } catch (e) {
    ElMessage.error(e.message || '修改计划失败')
  } finally {
    revising.value = false
  }
}
</script>

<template>
  <div class="page-bg">
    <div class="topbar">
      <el-button text @click="router.push('/home')">← 返回工作台</el-button>
      <div class="brand">📅 {{ user.grade }}数学 · 学习计划</div>
    </div>

    <div class="content">
      <!-- 第一步：制定计划 -->
      <el-card class="section">
        <template #header>
          <div class="sec-title"><span class="step-badge">1</span> 制定学习计划</div>
        </template>
        <p class="label">你的年级：<b>{{ user.grade }}</b></p>
        <p class="label">你的学习目标（例如：期末提高到 90 分、补上函数薄弱点）：</p>
        <el-input
          v-model="goal"
          type="textarea"
          :rows="3"
          maxlength="500"
          show-word-limit
          placeholder="请描述你想达到的目标…"
        />
        <el-button type="primary" class="action" :loading="generating" @click="createPlan">
          生成学习计划
        </el-button>
      </el-card>

      <!-- 计划结果 -->
      <el-card v-if="plan" class="section plan-result">
        <template #header><div class="sec-title">📋 你的学习计划</div></template>
        <div class="markdown-body" v-html="renderMarkdown(plan)" />
      </el-card>

      <!-- 第二步：根据学习情况修改 -->
      <el-card v-if="plan" class="section">
        <template #header>
          <div class="sec-title"><span class="step-badge">2</span> 按学习情况修改计划</div>
        </template>
        <p class="label">说明你当前的学习情况（例如：函数听不懂、每天只有 1 小时、几何掌握较好）：</p>
        <el-input
          v-model="situation"
          type="textarea"
          :rows="3"
          maxlength="500"
          show-word-limit
          placeholder="请描述你的实际学习情况，AI 会据此调整计划…"
        />
        <el-button type="success" class="action" :loading="revising" @click="modifyPlan">
          调整计划
        </el-button>
      </el-card>
    </div>
  </div>
</template>

<style scoped>
.page-bg { min-height: 100vh; background: linear-gradient(135deg, #eef3ff 0%, #f5f7fa 100%); }
.topbar {
  height: 58px; background: #fff; border-bottom: 1px solid #eaeaea;
  display: flex; align-items: center; padding: 0 24px;
}
.brand { font-size: 15px; font-weight: 600; color: #303133; margin-left: 16px; }
.content { max-width: 860px; margin: 0 auto; padding: 28px 20px; }
.section { margin-bottom: 20px; }
.sec-title { font-size: 16px; font-weight: 600; color: #303133; display: flex; align-items: center; gap: 8px; }
.step-badge {
  width: 22px; height: 22px; border-radius: 50%; background: #409eff; color: #fff;
  display: inline-flex; align-items: center; justify-content: center; font-size: 13px;
}
.label { font-size: 14px; color: #606266; margin: 0 0 10px; }
.action { margin-top: 14px; }
.plan-result { background: #fbfdff; }
.markdown-body { font-size: 14px; line-height: 1.8; color: #303133; }
.markdown-body :deep(h2), .markdown-body :deep(h3) { color: #409eff; }
.markdown-body :deep(ul) { padding-left: 22px; }
</style>
