import { defineStore } from 'pinia'
import { getSessions, getMessages } from '../api'

// 用户状态：登录信息存到 localStorage，刷新页面不丢失
export const useUserStore = defineStore('user', {
  state: () => ({
    token: localStorage.getItem('token') || '',
    username: localStorage.getItem('username') || '',
    // 新增：学生年级（初一/初二/初三）和当前选择的数学服务
    grade: localStorage.getItem('grade') || '',
    service: localStorage.getItem('service') || ''
  }),
  actions: {
    setLogin(token, username) {
      this.token = token
      this.username = username
      localStorage.setItem('token', token)
      localStorage.setItem('username', username)
    },
    // 保存引导页选择的年级和服务
    setProfile(grade, service) {
      this.grade = grade
      this.service = service
      localStorage.setItem('grade', grade)
      localStorage.setItem('service', service)
    },
    logout() {
      this.token = ''
      this.username = ''
      this.grade = ''
      this.service = ''
      localStorage.removeItem('token')
      localStorage.removeItem('username')
      localStorage.removeItem('grade')
      localStorage.removeItem('service')
    }
  }
})

// 聊天状态：当前角色、会话列表、消息、加载标记
export const useChatStore = defineStore('chat', {
  state: () => ({
    role: 'math_tutor',          // 默认数学导师
    sessions: [],                // 历史会话列表
    currentSessionId: null,      // 当前会话 id，null 表示新对话
    messages: [],                // 当前显示的消息 [{role, content}]
    loading: false,              // 是否正在等 AI 回复
    controller: null             // AbortController，用于停止生成
  }),
  actions: {
    async loadSessions(token) {
      this.sessions = await getSessions(token)
    },
    async openSession(token, id) {
      this.currentSessionId = id
      this.messages = await getMessages(token, id)
    },
    newSession() {
      this.currentSessionId = null
      this.messages = []
    }
  }
})
