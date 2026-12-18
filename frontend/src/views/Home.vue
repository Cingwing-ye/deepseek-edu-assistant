<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useUserStore, useChatStore } from '../stores'
import { toPlainText } from '../utils/markdown'

const router = useRouter()
const user = useUserStore()
const chat = useChatStore()
const loading = ref(false)

const latestDiagnosis = computed(() => chat.diagnoses[0] || null)
const grade = computed(() => latestDiagnosis.value?.grade || '未记录')
const weakPoints = computed(() => latestDiagnosis.value?.weak_points || '暂未填写')
const diagnosisSummary = computed(() =>
  latestDiagnosis.value
    ? toPlainText(latestDiagnosis.value.content, 180)
    : '还没有诊断记录。完成一次学情诊断后，这里会显示最近一次的摘要。'
)
const mistakeTotal = computed(() => chat.mistakeStats?.total ?? 0)
const recentMistakes = computed(() => chat.mistakeStats?.recent_count ?? 0)
const exerciseCount = computed(() => chat.exercises.length)

onMounted(async () => {
  loading.value = true
  try {
    await chat.loadDashboard(user.token)
  } catch (e) {
    ElMessage.error(e.message || '学习档案加载失败')
  } finally {
    loading.value = false
  }
})

function go(path, query) {
  router.push(query ? { path, query } : { path })
}

function continueChat() {
  const session = chat.sessions[0]
  go('/chat', session ? { session_id: session.id } : {})
}
</script>

<template>
  <div v-loading="loading" class="home">
    <section class="welcome">
      <div>
        <p class="eyebrow">学习档案</p>
        <h1>你好，{{ user.username || '同学' }}</h1>
        <p class="welcome-desc">从最近一次诊断和错题记录开始，安排今天的数学学习。</p>
      </div>
      <el-button type="primary" size="large" @click="go('/diagnosis')">
        开始学情诊断
      </el-button>
    </section>

    <el-row :gutter="16">
      <el-col :span="6">
        <el-card shadow="never" class="stat-card">
          <p class="stat-label">当前年级</p>
          <p class="stat-value">{{ grade }}</p>
          <p class="stat-hint">来自最近一次诊断</p>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="stat-card">
          <p class="stat-label">薄弱知识点</p>
          <p class="stat-value stat-text">{{ weakPoints }}</p>
          <p class="stat-hint">{{ latestDiagnosis ? '诊断时填写' : '待诊断后生成' }}</p>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="stat-card">
          <p class="stat-label">错题数量</p>
          <p class="stat-value">{{ mistakeTotal }}</p>
          <p class="stat-hint">近 7 天新增 {{ recentMistakes }} 道</p>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="stat-card">
          <p class="stat-label">练习记录</p>
          <p class="stat-value">{{ exerciseCount }}</p>
          <p class="stat-hint">习题自动判题后归档</p>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16" class="detail-row">
      <el-col :span="16">
        <el-card shadow="never" class="panel">
          <template #header>
            <div class="panel-head">
              <span>最近诊断摘要</span>
              <el-button v-if="latestDiagnosis" text size="small" @click="go('/diagnosis')">
                查看完整报告
              </el-button>
            </div>
          </template>
          <p class="summary">{{ diagnosisSummary }}</p>
          <p v-if="latestDiagnosis" class="meta">
            生成时间：{{ latestDiagnosis.created_at || '未知' }}
          </p>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="never" class="panel">
          <template #header><span>快捷入口</span></template>
          <div class="quick-list">
            <el-button class="quick-btn" type="primary" plain @click="go('/exercises')">
              开始习题练习
            </el-button>
            <el-button class="quick-btn" @click="go('/diagnosis')">
              生成新的学情诊断
            </el-button>
            <el-button class="quick-btn" @click="continueChat">
              继续上次答疑
            </el-button>
            <el-button class="quick-btn" @click="go('/chat')">
              发起新对话
            </el-button>
            <el-button class="quick-btn" @click="go('/mistakes')">
              复习错题本（{{ mistakeTotal }}）
            </el-button>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<style scoped>
.home {
  padding: 24px;
  box-sizing: border-box;
}

.home h1 {
  font-size: 28px;
  letter-spacing: 0;
  margin: 4px 0 8px;
}

.welcome {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 22px 26px;
  margin-bottom: 16px;
  background: linear-gradient(135deg, #eaf3ff 0%, #f5f7fa 100%);
  border: 1px solid #e4e7ed;
  border-radius: 12px;
  text-align: left;
}

.eyebrow {
  font-size: 12px;
  color: #409eff;
  letter-spacing: 2px;
  margin-bottom: 4px;
}

.welcome-desc {
  font-size: 14px;
  color: #606266;
}

.stat-card {
  min-height: 132px;
}

.stat-label {
  font-size: 13px;
  color: #909399;
  margin-bottom: 10px;
}

.stat-value {
  font-size: 28px;
  font-weight: 600;
  color: #303133;
  line-height: 1.2;
  margin-bottom: 8px;
}

.stat-text {
  font-size: 18px;
  word-break: break-all;
}

.stat-hint,
.meta {
  font-size: 12px;
  color: #909399;
}

.detail-row {
  margin-top: 16px;
}

.panel {
  min-height: 220px;
}

.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.summary {
  font-size: 14px;
  line-height: 1.8;
  color: #606266;
  white-space: pre-wrap;
}

.meta {
  margin-top: 14px;
}

.quick-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.quick-btn {
  width: 100%;
  margin: 0;
}

@media (max-width: 900px) {
  .home {
    padding: 16px;
  }
  .welcome {
    flex-direction: column;
    align-items: flex-start;
  }
  .detail-row :deep(.el-col) {
    margin-bottom: 16px;
  }
}
</style>
