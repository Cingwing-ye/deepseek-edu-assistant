<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useUserStore, useChatStore } from '../stores'
import { getDiagnosis, getExerciseSets } from '../api'
import { renderMarkdown, toPlainText } from '../utils/markdown'

const router = useRouter()
const user = useUserStore()
const chat = useChatStore()

const grades = ['初一', '初二', '初三']
const form = ref({ grade: '', weak_points: '', help_goal: '' })
const activeId = ref(null)
const result = ref(null)
const practiceSets = ref([])

const history = computed(() => chat.diagnoses)
const learningContext = computed(() => chat.learningContext)

onMounted(async () => {
  try {
    await Promise.all([
      chat.loadDiagnoses(user.token),
      chat.loadSessions(user.token),
      chat.loadLearningContext(user.token)
    ])
    if (history.value.length) {
      await selectDiagnosis(history.value[0])
    }
  } catch (e) {
    ElMessage.error(e.message || '诊断历史加载失败')
  }
})

async function submitDiagnosis() {
  if (!form.value.grade) return ElMessage.warning('请选择年级')
  try {
    const data = await chat.startDiagnosis(user.token, {
      grade: form.value.grade,
      weak_points: form.value.weak_points.trim(),
      help_goal: form.value.help_goal.trim()
    })
    result.value = data
    activeId.value = data.id
    await loadPracticeSets(data.id)
    ElMessage.success('学情诊断已生成')
  } catch (e) {
    ElMessage.error(e.message || '学情诊断生成失败')
  }
}

async function loadPracticeSets(diagnosisId) {
  try {
    practiceSets.value = await getExerciseSets(user.token, { diagnosis_id: diagnosisId })
  } catch (e) {
    practiceSets.value = []
  }
}

async function selectDiagnosis(item) {
  activeId.value = item.id
  try {
    result.value = await getDiagnosis(user.token, item.id)
    await loadPracticeSets(item.id)
  } catch (e) {
    ElMessage.error(e.message || '诊断详情加载失败')
  }
}

function openChat(item) {
  const session = chat.sessions.find((s) => s.diagnosis_id === item.id)
  router.push({ path: '/chat', query: session ? { session_id: session.id } : {} })
}
</script>

<template>
  <div class="diagnosis-page">
    <div class="page-head">
      <h2>学情诊断</h2>
      <p>填写学习情况，生成知识点梳理、薄弱环节建议与针对性练习。</p>
    </div>

    <el-alert
      v-if="learningContext?.mistake_count"
      class="context-alert"
      type="info"
      show-icon
      :closable="false"
      :title="`本次诊断将参考最近 ${learningContext.mistake_count} 道错题`"
      :description="learningContext.summary"
    />
    <el-alert
      v-else
      class="context-alert"
      type="info"
      show-icon
      :closable="false"
      title="暂无近期错题记录"
      description="在习题练习中做错的题会自动进入错题本，并用于下一次诊断和学习建议。"
    />

    <el-row :gutter="16">
      <el-col :span="8">
        <el-card shadow="never" class="form-card">
          <template #header><span>新建诊断</span></template>
          <el-form label-position="top" @submit.prevent="submitDiagnosis">
            <el-form-item label="你现在初几？">
              <el-select v-model="form.grade" placeholder="请选择年级" style="width: 100%">
                <el-option v-for="grade in grades" :key="grade" :label="grade" :value="grade" />
              </el-select>
            </el-form-item>
            <el-form-item label="数学薄弱知识点（可留空）">
              <el-input
                v-model="form.weak_points"
                type="textarea"
                :rows="3"
                placeholder="例如：一元二次方程、函数图像"
              />
            </el-form-item>
            <el-form-item label="希望获得什么帮助？（可留空）">
              <el-input
                v-model="form.help_goal"
                type="textarea"
                :rows="3"
                placeholder="例如：帮我梳理知识点并出题练习"
              />
            </el-form-item>
            <el-button
              type="primary"
              native-type="submit"
              :loading="chat.diagnosing"
              style="width: 100%"
            >
              生成学情诊断
            </el-button>
          </el-form>
        </el-card>

        <el-card shadow="never" class="history-card">
          <template #header><span>历史诊断</span></template>
          <div v-if="history.length" class="history-list">
            <div
              v-for="item in history"
              :key="item.id"
              class="history-item"
              :class="{ active: item.id === activeId }"
              @click="selectDiagnosis(item)"
            >
              <div class="history-top">
                <strong>{{ item.grade }}数学诊断</strong>
                <span class="history-date">{{ item.created_at || '' }}</span>
              </div>
              <p class="history-summary">{{ toPlainText(item.content, 70) }}</p>
              <el-button text size="small" @click.stop="openChat(item)">
                进入对话
              </el-button>
            </div>
          </div>
          <el-empty v-else description="暂无诊断记录" :image-size="60" />
        </el-card>
      </el-col>

      <el-col :span="16">
        <el-card v-loading="chat.diagnosing" shadow="never" class="result-card">
          <template #header>
            <div class="result-head">
              <span>诊断结果</span>
              <div class="result-actions">
                <el-tag
                  v-if="learningContext?.mistake_count"
                  type="info"
                  size="small"
                >
                  已结合 {{ learningContext.mistake_count }} 道错题
                </el-tag>
                <el-button v-if="result" text size="small" @click="openChat(result)">
                  基于此诊断答疑
                </el-button>
              </div>
            </div>
          </template>
          <div v-if="result" class="markdown-body" v-html="renderMarkdown(result.content)" />
          <el-empty v-else description="填写左侧表单后生成诊断报告" />

          <div v-if="practiceSets.length" class="practice-panel">
            <div class="practice-head">
              <strong>本次诊断配套练习</strong>
              <span>至少覆盖一个高频错题知识点，提交后自动判题并收录错题。</span>
            </div>
            <div v-for="set in practiceSets" :key="set.id" class="practice-item">
              <div>
                <div class="practice-title">{{ set.title }}</div>
                <div class="practice-meta">
                  {{ set.created_at || '' }} · {{ set.question_count }} 道题
                </div>
              </div>
              <el-button
                type="primary"
                size="small"
                @click="router.push({ path: '/exercises', query: { set_id: set.id } })"
              >
                去练习
              </el-button>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<style scoped>
.diagnosis-page {
  padding: 24px;
  box-sizing: border-box;
}

.page-head {
  margin-bottom: 16px;
  text-align: left;
}

.page-head p {
  margin-top: 6px;
  font-size: 13px;
  color: #909399;
}

.context-alert {
  margin-bottom: 16px;
}

.form-card,
.history-card,
.result-card {
  margin-bottom: 16px;
}

.result-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.practice-panel {
  margin-top: 20px;
  padding: 14px 16px;
  background: #f5faff;
  border: 1px solid #d9ecff;
  border-radius: 8px;
  text-align: left;
}

.practice-head {
  margin-bottom: 10px;
  font-size: 13px;
  color: #606266;
}

.practice-head strong {
  display: block;
  margin-bottom: 4px;
  color: #303133;
}

.practice-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 0;
  border-top: 1px dashed #d9ecff;
}

.practice-title {
  font-size: 14px;
  color: #303133;
}

.practice-meta {
  margin-top: 4px;
  font-size: 11px;
  color: #909399;
}

.history-list {
  max-height: 260px;
  overflow: auto;
}

.history-item {
  padding: 10px 12px;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  margin-bottom: 8px;
  cursor: pointer;
  text-align: left;
}

.history-item:hover,
.history-item.active {
  border-color: #409eff;
  background: #f5faff;
}

.history-top {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  align-items: center;
  font-size: 14px;
  color: #303133;
}

.history-date {
  font-size: 11px;
  color: #909399;
  white-space: nowrap;
}

.history-summary {
  font-size: 12px;
  color: #606266;
  line-height: 1.6;
  margin: 6px 0 2px;
}

.result-card {
  min-height: 560px;
}

.result-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.markdown-body {
  text-align: left;
  line-height: 1.7;
  color: #303133;
}

.markdown-body :deep(p) {
  margin: 0 0 10px;
}

.markdown-body :deep(h2),
.markdown-body :deep(h3) {
  margin: 18px 0 8px;
}

.markdown-body :deep(ul),
.markdown-body :deep(ol) {
  padding-left: 22px;
}

.markdown-body :deep(pre) {
  background: #1d1e1f;
  color: #d4d4d4;
  padding: 10px 12px;
  border-radius: 6px;
  overflow: auto;
}

@media (max-width: 900px) {
  .diagnosis-page {
    padding: 16px;
  }
}
</style>
