import { defineStore } from 'pinia'
import { getSessions, getMessages } from '../api'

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
