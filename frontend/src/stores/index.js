import { defineStore } from 'pinia'
import {
  getSessions,
  getMessages,
  getDiagnoses,
  createDiagnosis,
  getDiagnosis,
  getExerciseSets,
  getExerciseSet,
  generateExercises,
  submitExercise,
  repracticeMistakes,
  getMistakes,
  getMistakeStats,
  getLearningContext,
  getLearningReport,
  setMistake
} from '../api'

// 兼容旧数据：之前误把 undefined 写进了 localStorage
function storedUsername() {
  const value = localStorage.getItem('username')
  return value && value !== 'undefined' ? value : ''
}

// 用户状态：登录信息存到 localStorage，刷新页面不丢失
export const useUserStore = defineStore('user', {
  state: () => ({
    token: localStorage.getItem('token') || '',
    username: storedUsername()
  }),
  actions: {
    setLogin(token, username) {
      this.token = token
      this.username = username || ''
      localStorage.setItem('token', token)
      if (this.username) {
        localStorage.setItem('username', this.username)
      } else {
        localStorage.removeItem('username')
      }
    },
    logout() {
      this.token = ''
      this.username = ''
      localStorage.removeItem('token')
      localStorage.removeItem('username')
    }
  }
})

// 聊天状态：当前角色、会话列表、消息、加载标记
export const useChatStore = defineStore('chat', {
  state: () => ({
    role: 'math_tutor',          // 默认数学导师
    sessions: [],                // 历史会话列表
    currentSessionId: null,      // 当前会话 id，null 表示新对话
    messages: [],                // 当前显示的消息 [{role, content, is_mistake}]
    diagnosis: null,             // 当前学情诊断记录
    diagnoses: [],               // 诊断历史列表
    exercises: [],               // 练习列表
    currentExercise: null,       // 当前打开的练习
    submitResult: null,          // 最近一次自动判题结果
    exercisesLoading: false,     // 习题加载标记
    mistakes: [],                // 错题列表（仅来自习题）
    mistakeStats: null,          // 错题统计
    learningContext: null,       // 最近错题知识点摘要，用于 Prompt 注入提示
    report: null,                // 学习报告汇总
    reportLoading: false,        // 学习报告加载标记
    mistakesLoading: false,      // 错题加载标记
    diagnosing: false,           // 是否正在生成学情诊断
    loading: false,              // 是否正在等 AI 回复
    controller: null             // AbortController，用于停止生成
  }),
  actions: {
    async loadSessions(token) {
      this.sessions = await getSessions(token)
    },
    async loadDiagnoses(token) {
      this.diagnoses = await getDiagnoses(token)
    },
    async loadMistakeStats(token) {
      this.mistakeStats = await getMistakeStats(token)
    },
    async loadLearningContext(token) {
      this.learningContext = await getLearningContext(token)
    },
    async loadReport(token) {
      this.reportLoading = true
      try {
        this.report = await getLearningReport(token)
        return this.report
      } finally {
        this.reportLoading = false
      }
    },
    async loadMistakes(token, params = {}) {
      this.mistakesLoading = true
      try {
        this.mistakes = await getMistakes(token, params)
      } finally {
        this.mistakesLoading = false
      }
    },
    async loadDashboard(token) {
      await Promise.all([
        this.loadSessions(token),
        this.loadDiagnoses(token),
        this.loadExercises(token),
        this.loadMistakeStats(token),
        this.loadLearningContext(token)
      ])
    },
    async loadExercises(token, params = {}) {
      this.exercisesLoading = true
      try {
        this.exercises = await getExerciseSets(token, params)
      } finally {
        this.exercisesLoading = false
      }
    },
    async openExercise(token, id) {
      const detail = await getExerciseSet(token, id)
      const results = (detail.questions || [])
        .filter((question) => question.has_attempt)
        .map((question) => ({
          question_id: question.id,
          question: question.question,
          user_answer: question.user_answer || '',
          correct_answer: question.correct_answer || '',
          is_correct: Boolean(question.is_correct),
          analysis: question.analysis || '',
          knowledge_point: question.knowledge_point
        }))
      this.currentExercise = detail
      this.submitResult = detail.submitted
        ? {
            set_id: detail.id,
            correct_count:
              detail.correct_count ?? results.filter((item) => item.is_correct).length,
            total: detail.total ?? results.length,
            results
          }
        : null
      return this.currentExercise
    },
    async createExercises(token, payload) {
      const record = await generateExercises(token, payload)
      this.currentExercise = record
      this.submitResult = null
      await this.loadExercises(token)
      return record
    },
    async submitAnswers(token, setId, answers) {
      const result = await submitExercise(token, setId, answers)
      this.submitResult = result
      await Promise.all([
        this.loadExercises(token),
        this.loadMistakes(token),
        this.loadMistakeStats(token),
        this.loadLearningContext(token)
      ])
      return result
    },
    async createRepractice(token, payload) {
      const record = await repracticeMistakes(token, payload)
      this.currentExercise = record
      this.submitResult = null
      await Promise.all([this.loadExercises(token), this.loadMistakes(token)])
      return record
    },
    async openSession(token, id) {
      this.currentSessionId = id
      this.messages = await getMessages(token, id)
      const session = this.sessions.find((s) => s.id === id)
      this.diagnosis = session?.diagnosis_id
        ? await getDiagnosis(token, session.diagnosis_id)
        : null
    },
    async startDiagnosis(token, form) {
      this.diagnosing = true
      try {
        const data = await createDiagnosis(token, form)
        await Promise.all([
          this.loadSessions(token),
          this.loadDiagnoses(token),
          this.loadLearningContext(token)
        ])
        const session = this.sessions.find((s) => s.diagnosis_id === data.id)
        if (session) {
          await this.openSession(token, session.id)
        }
        return data
      } finally {
        this.diagnosing = false
      }
    },
    async setMessageMistake(token, messageId, marked) {
      const result = await setMistake(token, messageId, marked)
      const local = this.messages.find((m) => m.id === messageId)
      if (local) local.is_mistake = marked
      await Promise.all([
        this.loadMistakes(token),
        this.loadMistakeStats(token),
        this.loadLearningContext(token)
      ])
      return result
    },
    newSession() {
      this.currentSessionId = null
      this.messages = []
      this.diagnosis = null
    }
  }
})
