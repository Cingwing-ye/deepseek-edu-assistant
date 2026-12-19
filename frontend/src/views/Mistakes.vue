<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useUserStore, useChatStore } from '../stores'
import { renderMarkdown } from '../utils/markdown'

const router = useRouter()
const user = useUserStore()
const chat = useChatStore()
const filterSet = ref('')

const stats = computed(() => chat.mistakeStats)
const learningContext = computed(() => chat.learningContext)
const visibleMistakes = computed(() =>
  filterSet.value
    ? chat.mistakes.filter((item) => item.exercise_set_id === Number(filterSet.value))
    : chat.mistakes
)

onMounted(async () => {
  try {
    await Promise.all([
      chat.loadMistakes(user.token),
      chat.loadMistakeStats(user.token),
      chat.loadExercises(user.token),
      chat.loadLearningContext(user.token)
    ])
  } catch (e) {
    ElMessage.error(e.message || '错题本加载失败')
  }
})

function openOriginalExercise(item) {
  router.push({ path: '/exercises', query: { set_id: item.exercise_set_id } })
}

async function practiceMistakes() {
  const ids = visibleMistakes.value.map((item) => item.id)
  if (!ids.length) return ElMessage.warning('暂无可再练的错题')
  try {
    const record = await chat.createRepractice(user.token, { mistake_ids: ids, count: 5 })
    router.push({ path: '/exercises', query: { set_id: record.id } })
    ElMessage.success('已按错题知识点生成再练题')
  } catch (e) {
    ElMessage.error(e.message || '再练生成失败')
  }
}
</script>

<template>
  <div class="mistakes-page">
    <div class="page-head">
      <div>
        <h2>错题本</h2>
        <p>只展示习题中真正做错的题。做错自动收录，答对后不再显示；可按知识点再练或跳回原练习。</p>
      </div>
      <div class="head-actions">
        <el-select
          v-model="filterSet"
          placeholder="全部练习"
          clearable
          style="width: 220px"
        >
          <el-option
            v-for="exercise in chat.exercises"
            :key="exercise.id"
            :label="exercise.title || `练习 ${exercise.id}`"
            :value="exercise.id"
          />
        </el-select>
        <el-button type="primary" @click="practiceMistakes">针对错题再练</el-button>
      </div>
    </div>

    <el-alert
      v-if="learningContext?.mistake_count"
      class="context-alert"
      type="info"
      show-icon
      :closable="false"
      :title="`最近 ${learningContext.mistake_count} 道错题将进入下一次出题与诊断`"
      :description="learningContext.summary"
    />
    <el-alert
      v-else
      class="context-alert"
      type="info"
      show-icon
      :closable="false"
      title="暂无错题知识点"
      description="在习题练习中做错的题会自动进入错题本，并用于调整后续出题方向。"
    />
    <div v-if="learningContext?.knowledge_points?.length" class="point-tags">
      <el-tag
        v-for="point in learningContext.knowledge_points"
        :key="point"
        size="small"
        type="info"
      >
        {{ point }}
      </el-tag>
    </div>

    <el-row :gutter="16" class="stats-row">
      <el-col :span="8">
        <el-card shadow="never">
          <p class="stat-label">待复习错题</p>
          <p class="stat-value">{{ stats?.total ?? 0 }}</p>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="never">
          <p class="stat-label">近 7 天新增</p>
          <p class="stat-value">{{ stats?.recent_count ?? 0 }}</p>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="never">
          <p class="stat-label">涉及练习</p>
          <p class="stat-value">{{ stats?.exercise_count ?? 0 }}</p>
        </el-card>
      </el-col>
    </el-row>

    <div v-loading="chat.mistakesLoading" class="mistake-list">
      <el-card
        v-for="item in visibleMistakes"
        :key="item.id"
        shadow="never"
        class="mistake-card"
      >
        <template #header>
          <div class="card-head">
            <div>
              <strong>{{ item.exercise_title }}</strong>
              <el-tag size="small" effect="plain" class="point-tag">
                {{ item.knowledge_point }}
              </el-tag>
              <el-tag
                size="small"
                effect="plain"
                class="status-tag"
                :type="item.repractice_status === 'repracticed' ? 'success' : 'warning'"
              >
                {{ item.repractice_status === 'repracticed' ? '已再练' : '待再练' }}
              </el-tag>
              <el-tag
                v-if="item.consolidated"
                size="small"
                class="status-tag"
                type="success"
              >
                已巩固
              </el-tag>
              <span class="card-date">{{ item.created_at || '' }}</span>
            </div>
            <el-button text size="small" @click="openOriginalExercise(item)">
              跳回原练习
            </el-button>
          </div>
        </template>

        <div class="mistake-section">
          <p class="section-label">题干</p>
          <p class="plain-text">{{ item.question }}</p>
        </div>
        <el-row :gutter="12" class="answer-row">
          <el-col :span="12">
            <div class="mistake-section">
              <p class="section-label">你的答案</p>
              <p class="plain-text wrong">{{ item.user_answer }}</p>
            </div>
          </el-col>
          <el-col :span="12">
            <div class="mistake-section">
              <p class="section-label">正确答案</p>
              <p class="plain-text right">{{ item.correct_answer }}</p>
            </div>
          </el-col>
        </el-row>
        <div class="mistake-section">
          <p class="section-label">解析</p>
          <div class="markdown-body" v-html="renderMarkdown(item.analysis)" />
        </div>
      </el-card>

      <el-empty
        v-if="!chat.mistakesLoading && !visibleMistakes.length"
        description="错题本是空的，完成习题练习后做错的题会自动出现在这里"
      />
    </div>
  </div>
</template>

<style scoped>
.mistakes-page {
  padding: 24px;
  box-sizing: border-box;
}

.page-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
  text-align: left;
}

.page-head p {
  margin-top: 6px;
  font-size: 13px;
  color: #909399;
}

.head-actions {
  display: flex;
  gap: 10px;
  align-items: center;
}

.context-alert {
  margin-bottom: 12px;
}

.point-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 16px;
}

.stats-row {
  margin-bottom: 16px;
}

.stat-label {
  font-size: 13px;
  color: #909399;
  margin-bottom: 8px;
}

.stat-value {
  font-size: 26px;
  font-weight: 600;
  color: #303133;
}

.mistake-card {
  margin-bottom: 16px;
}

.card-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.point-tag {
  margin-left: 10px;
}

.status-tag {
  margin-left: 8px;
}

.card-date {
  margin-left: 10px;
  font-size: 11px;
  color: #909399;
}

.answer-row {
  border-bottom: 1px dashed #ebeef5;
}

.mistake-section {
  padding: 8px 0;
  border-bottom: 1px dashed #ebeef5;
  text-align: left;
}

.answer-row .mistake-section,
.mistake-section:last-child {
  border-bottom: none;
}

.section-label {
  font-size: 12px;
  color: #409eff;
  font-weight: 600;
  margin-bottom: 6px;
}

.plain-text {
  font-size: 14px;
  line-height: 1.7;
  color: #303133;
  white-space: pre-wrap;
}

.wrong {
  color: #f56c6c;
}

.right {
  color: #67c23a;
}

.markdown-body {
  font-size: 14px;
  line-height: 1.7;
  color: #303133;
}

.markdown-body :deep(p) {
  margin: 0 0 8px;
}

.markdown-body :deep(pre) {
  background: #1d1e1f;
  color: #d4d4d4;
  padding: 10px 12px;
  border-radius: 6px;
  overflow: auto;
}

@media (max-width: 900px) {
  .mistakes-page {
    padding: 16px;
  }
  .head-actions {
    flex-direction: column;
    align-items: stretch;
  }
  .stats-row :deep(.el-col) {
    margin-bottom: 12px;
  }
}
</style>
