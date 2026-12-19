<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useUserStore, useChatStore } from '../stores'
import { renderMarkdown } from '../utils/markdown'

const route = useRoute()
const router = useRouter()
const user = useUserStore()
const chat = useChatStore()

const LAST_EXERCISE_KEY = 'last_exercise_set_id'
const DRAFT_PREFIX = 'exercise_draft_'
const grades = ['初一', '初二', '初三']
const grade = ref('初二')
const count = ref(5)
const answers = reactive({})
const focusPoints = ref([])

const currentExercise = computed(() => chat.currentExercise)
const resultMap = computed(() => {
  if (!chat.submitResult || chat.submitResult.set_id !== currentExercise.value?.id) {
    return {}
  }
  return Object.fromEntries(
    (chat.submitResult.results || []).map((item) => [item.question_id, item])
  )
})
const allPoints = computed(() => {
  const points = new Set([
    ...(chat.learningContext?.knowledge_points || []),
    ...(chat.learningContext?.question_points || [])
  ])
  return [...points]
})

onMounted(async () => {
  try {
    await Promise.all([
      chat.loadExercises(user.token),
      chat.loadDiagnoses(user.token),
      chat.loadLearningContext(user.token)
    ])
    if (chat.diagnoses[0]?.grade) grade.value = chat.diagnoses[0].grade
    focusPoints.value = [...(chat.learningContext?.knowledge_points || [])]
    const requested = Number(route.query.set_id)
    const stored = Number(localStorage.getItem(LAST_EXERCISE_KEY))
    const findSet = (id) => chat.exercises.find((item) => item.id === id)

    const target =
      findSet(requested) ||
      findSet(stored) ||
      chat.exercises[0]
    if (target) {
      await selectSet(target.id)
    }
  } catch (e) {
    ElMessage.error(e.message || '习题加载失败')
  }
})

function normalizeFullwidth(value) {
  return String(value ?? '').replace(
    /[Ａ-Ｚａ-ｚ]/g,
    (char) => String.fromCharCode(char.charCodeAt(0) - 0xfee0)
  )
}

function optionLetter(option) {
  const text = normalizeFullwidth(option).trim()
  const match = text.match(/^[（(]?\s*([A-Da-d])\s*(?:[）.、:：\-]|\s|$)/)
  return match ? match[1].toUpperCase() : text
}

function normalizeComparable(value) {
  return normalizeFullwidth(value).replace(/\s+/g, '').toLowerCase()
}

// 历史作答可能存的是选项全文（如 "A. m < 1"），单选框需要的是字母（如 "A"）
function normalizeChoiceAnswer(question, raw) {
  const value = normalizeFullwidth(raw).trim()
  if (!value || question.answer_type !== 'choice' || !question.options?.length) {
    return value
  }
  const options = question.options.map((option) => String(option))
  const letters = options.map(optionLetter)

  let index = letters.findIndex((letter) => letter.toUpperCase() === value.toUpperCase())
  if (index < 0) index = options.findIndex((option) => option.trim() === value)
  if (index < 0) {
    const target = normalizeComparable(value)
    index = options.findIndex((option) => normalizeComparable(option) === target)
  }
  return index >= 0 ? letters[index] : value
}

function resetAnswers() {
  Object.keys(answers).forEach((key) => delete answers[key])
}

function draftKey(id) {
  return `${DRAFT_PREFIX}${id}`
}

function saveDraft() {
  const id = currentExercise.value?.id
  if (!id) return
  localStorage.setItem(draftKey(id), JSON.stringify({ ...answers }))
}

function restoreDraft(id) {
  try {
    const raw = localStorage.getItem(draftKey(id))
    if (!raw) return
    const draft = JSON.parse(raw)
    if (draft && typeof draft === 'object') {
      Object.entries(draft).forEach(([key, value]) => {
        answers[key] = value
      })
    }
  } catch {
    localStorage.removeItem(draftKey(id))
  }
}

function clearDraft(id) {
  localStorage.removeItem(draftKey(id))
}

async function selectSet(id) {
  const detail = await chat.openExercise(user.token, id)
  resetAnswers()

  for (const question of detail?.questions || []) {
    if (question.has_attempt) {
      answers[question.id] = normalizeChoiceAnswer(question, question.user_answer || '')
    }
  }
  if (!detail?.submitted) restoreDraft(id)
  for (const question of detail?.questions || []) {
    answers[question.id] = normalizeChoiceAnswer(question, answers[question.id] || '')
  }

  localStorage.setItem(LAST_EXERCISE_KEY, String(id))
  router.replace({ path: '/exercises', query: { set_id: id } })
}

watch(answers, saveDraft, { deep: true })

async function generate() {
  try {
    const record = await chat.createExercises(user.token, {
      grade: grade.value,
      count: count.value,
      focus_points: focusPoints.value
    })
    if (!record?.id) throw new Error('生成结果格式异常')
    await selectSet(record.id)
    ElMessage.success('习题已生成，作答后会自动判题')
  } catch (e) {
    ElMessage.error(e.message || '习题生成失败')
  }
}

async function submit() {
  if (!currentExercise.value) return
  try {
    const result = await chat.submitAnswers(
      user.token,
      currentExercise.value.id,
      { ...answers }
    )
    if (!result) throw new Error('判题结果格式异常')
    clearDraft(currentExercise.value.id)
    ElMessage.success(
      `批阅完成：答对 ${result.correct_count ?? 0}/${result.total ?? 0}，错题已自动进入错题本`
    )
  } catch (e) {
    ElMessage.error(e.message || '提交失败')
  }
}

async function practiceMistakes() {
  try {
    const record = await chat.createRepractice(user.token, { count: count.value })
    if (!record?.id) throw new Error('再练结果格式异常')
    await selectSet(record.id)
    ElMessage.success('已按错题知识点生成再练题')
  } catch (e) {
    ElMessage.error(e.message || '再练生成失败')
  }
}
</script>

<template>
  <div class="exercise-page">
    <div class="page-head">
      <div>
        <h2>习题练习</h2>
        <p>系统根据诊断、最近错题和答疑提问知识点出题；提交后自动判题，做错的题自动进入错题本。</p>
      </div>
    </div>

    <el-alert
      class="context-alert"
      type="info"
      show-icon
      :closable="false"
      :title="`出题已参考最近 ${chat.learningContext?.mistake_count || 0} 道错题`"
      :description="chat.learningContext?.summary || '暂无错题记录，将按年级和诊断生成基础练习。'"
    />
    <div v-if="allPoints.length" class="point-tags">
      <el-tag v-for="point in allPoints" :key="point" size="small" type="info">
        {{ point }}
      </el-tag>
    </div>

    <el-row :gutter="16">
      <el-col :span="7">
        <el-card shadow="never" class="panel">
          <template #header><span>生成习题</span></template>
          <el-form label-position="top">
            <el-form-item label="年级">
              <el-select v-model="grade" style="width: 100%">
                <el-option v-for="item in grades" :key="item" :label="item" :value="item" />
              </el-select>
            </el-form-item>
            <el-form-item label="题目数量">
              <el-input-number v-model="count" :min="1" :max="10" style="width: 100%" />
            </el-form-item>
            <el-form-item label="重点知识点（可多选，留空则自动判断）">
              <el-select
                v-model="focusPoints"
                multiple
                filterable
                allow-create
                placeholder="选择或输入知识点"
                style="width: 100%"
              >
                <el-option v-for="point in allPoints" :key="point" :label="point" :value="point" />
              </el-select>
            </el-form-item>
            <el-button
              type="primary"
              style="width: 100%"
              :loading="chat.exercisesLoading"
              @click="generate"
            >
              生成一组习题
            </el-button>
          </el-form>
        </el-card>

        <el-card shadow="never" class="panel">
          <template #header><span>练习记录</span></template>
          <div v-if="chat.exercises.length" class="set-list">
            <div
              v-for="item in chat.exercises"
              :key="item.id"
              class="set-item"
              :class="{ active: item.id === currentExercise?.id }"
              @click="selectSet(item.id)"
            >
              <div class="set-title">{{ item.title }}</div>
              <div class="set-meta">
                {{ item.created_at || '' }} · 已答 {{ item.answered_count }}/{{ item.question_count }}
              </div>
            </div>
          </div>
          <el-empty v-else description="还没有练习记录" :image-size="60" />
        </el-card>
      </el-col>

      <el-col :span="17">
        <el-card v-loading="chat.exercisesLoading" shadow="never" class="panel">
          <template #header>
            <div class="result-head">
              <span>
                {{ currentExercise?.title || '尚未选择练习' }}
                <span
                  v-if="chat.submitResult && chat.submitResult.set_id === currentExercise?.id"
                  class="score"
                >
                  得分 {{ chat.submitResult.correct_count ?? 0 }}/{{ chat.submitResult.total ?? 0 }}
                </span>
              </span>
              <div class="head-actions">
                <el-button text size="small" @click="practiceMistakes">针对错题再练</el-button>
                <el-button
                  v-if="currentExercise"
                  type="primary"
                  size="small"
                  @click="submit"
                >
                  提交并自动判题
                </el-button>
              </div>
            </div>
          </template>

          <template v-if="currentExercise">
            <div
              v-for="(question, index) in currentExercise.questions || []"
              :key="question.id"
              class="question-block"
            >
              <div class="question-title">
                <strong>{{ index + 1 }}.</strong>
                <span>{{ question.question }}</span>
                <el-tag size="small" effect="plain">{{ question.knowledge_point }}</el-tag>
                <el-tag
                  v-if="resultMap[question.id]"
                  size="small"
                  :type="resultMap[question.id].is_correct ? 'success' : 'danger'"
                >
                  {{ resultMap[question.id].is_correct ? '答对' : '答错' }}
                </el-tag>
              </div>

              <el-radio-group
                v-if="question.answer_type === 'choice' && question.options?.length"
                v-model="answers[question.id]"
                class="answer-options"
              >
                <el-radio
                  v-for="(option, optionIndex) in question.options"
                  :key="optionIndex"
                  :value="optionLetter(option)"
                >
                  {{ option }}
                </el-radio>
              </el-radio-group>
              <el-input
                v-else
                v-model="answers[question.id]"
                placeholder="请输入你的答案"
              />

              <div v-if="resultMap[question.id]" class="feedback">
                <p>
                  <strong>你的答案：</strong>{{ resultMap[question.id].user_answer || '（未作答）' }}
                  <span class="divider">|</span>
                  <strong>正确答案：</strong>{{ resultMap[question.id].correct_answer }}
                </p>
                <div class="markdown-body" v-html="renderMarkdown(resultMap[question.id].analysis)" />
              </div>
            </div>
          </template>
          <el-empty v-else description="生成或选择一组习题开始练习" />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<style scoped>
.exercise-page {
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
  margin-bottom: 12px;
}

.point-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 16px;
}

.panel {
  margin-bottom: 16px;
}

.set-list {
  max-height: 320px;
  overflow: auto;
}

.set-item {
  padding: 10px 12px;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  margin-bottom: 8px;
  cursor: pointer;
}

.set-item:hover,
.set-item.active {
  border-color: #409eff;
  background: #f5faff;
}

.set-title {
  font-size: 14px;
  color: #303133;
  text-align: left;
}

.set-meta {
  margin-top: 4px;
  font-size: 11px;
  color: #909399;
  text-align: left;
}

.result-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.score {
  margin-left: 8px;
  font-size: 13px;
  color: #409eff;
}

.head-actions {
  display: flex;
  gap: 6px;
}

.question-block {
  padding: 16px 0;
  border-bottom: 1px solid #ebeef5;
  text-align: left;
}

.question-block:last-child {
  border-bottom: none;
}

.question-title {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 14px;
  color: #303133;
  line-height: 1.6;
}

.answer-options {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin: 12px 0 0 22px;
}

.question-block :deep(.el-input) {
  margin: 12px 0 0 22px;
  width: calc(100% - 22px);
}

.feedback {
  margin: 12px 0 0 22px;
  padding: 10px 12px;
  background: #f8f8fb;
  border-radius: 6px;
  font-size: 13px;
  color: #606266;
}

.divider {
  margin: 0 8px;
  color: #c0c4cc;
}

.markdown-body :deep(p) {
  margin: 6px 0 0;
}

@media (max-width: 900px) {
  .exercise-page {
    padding: 16px;
  }
}
</style>
