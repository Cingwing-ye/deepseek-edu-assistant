<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { streamChat } from '../api'
import { useUserStore, useChatStore } from '../stores'
import { renderMarkdown } from '../utils/markdown'

const route = useRoute()
const router = useRouter()
const user = useUserStore()
const chat = useChatStore()
const input = ref('')
const scrollBox = ref(null)
let suppressRouteSync = false

const targetMessageId = computed(() => queryNumber('message_id'))

function queryNumber(key) {
  const raw = route.query[key]
  const value = Array.isArray(raw) ? raw[0] : raw
  const number = Number(value)
  return value && Number.isFinite(number) ? number : null
}

async function scrollToBottom() {
  await nextTick()
  if (scrollBox.value) scrollBox.value.scrollTop = scrollBox.value.scrollHeight
}

async function focusTargetMessage() {
  const id = targetMessageId.value
  if (!id) return
  await nextTick()
  const element = document.querySelector(`[data-message-id="${id}"]`)
  if (element) element.scrollIntoView({ block: 'center', behavior: 'smooth' })
}

async function openSession(id, updateQuery = true) {
  await chat.openSession(user.token, id)
  if (updateQuery) {
    router.replace({ path: '/chat', query: { session_id: id } })
  }
  await scrollToBottom()
  await focusTargetMessage()
}

async function applyRouteQuery() {
  if (suppressRouteSync) {
    suppressRouteSync = false
    return
  }
  const id = queryNumber('session_id')
  if (id && chat.sessions.some((s) => s.id === id) && id !== chat.currentSessionId) {
    await openSession(id, false)
  }
  await focusTargetMessage()
}

function newChat() {
  suppressRouteSync = true
  chat.newSession()
  input.value = ''
  router.replace({ path: '/chat' })
}

async function send() {
  const text = input.value.trim()
  if (!text) return ElMessage.warning('请输入有效问题')
  if (text.length > 2000) return ElMessage.warning('问题不能超过 2000 字符')
  if (chat.loading) return

  chat.messages.push({ role: 'user', content: text })
  chat.messages.push({ role: 'assistant', content: '' })
  input.value = ''
  chat.loading = true
  await scrollToBottom()

  chat.controller = new AbortController()
  try {
    const result = await streamChat({
      token: user.token,
      message: text,
      role: chat.role,
      sessionId: chat.currentSessionId,
      signal: chat.controller.signal,
      onChunk: (chunk) => {
        const last = chat.messages[chat.messages.length - 1]
        if (last) last.content += chunk
        scrollToBottom()
      }
    })
    if (result?.session_id) {
      chat.currentSessionId = result.session_id
      await chat.loadSessions(user.token)
      if (queryNumber('session_id') !== result.session_id) {
        router.replace({ path: '/chat', query: { session_id: result.session_id } })
      }
    }
  } catch (e) {
    const last = chat.messages[chat.messages.length - 1]
    if (last && !last.content) {
      last.content = '网络开小差，请稍后重试'
    } else {
      ElMessage.error(e.message || '网络开小差，请稍后重试')
    }
  } finally {
    chat.loading = false
    chat.controller = null
  }
}

function stop() {
  if (chat.controller) chat.controller.abort()
}

onMounted(async () => {
  if (!user.token) return router.push('/login')
  try {
    await chat.loadSessions(user.token)
    const id = queryNumber('session_id')
    if (id && chat.sessions.some((s) => s.id === id)) {
      await openSession(id, false)
    } else if (chat.sessions.length) {
      await openSession(chat.sessions[0].id)
    } else {
      chat.newSession()
    }
    await focusTargetMessage()
  } catch (e) {
    ElMessage.error(e.message || '历史会话加载失败')
  }
})

watch(() => route.query.session_id, applyRouteQuery)
watch(() => route.query.message_id, focusTargetMessage)
</script>

<template>
  <el-container class="layout">
    <el-aside width="220px" class="aside">
      <el-button class="new-chat" @click="newChat">＋ 新对话</el-button>
      <div class="aside-title">历史对话</div>
      <el-menu class="session-menu">
        <el-menu-item
          v-for="session in chat.sessions"
          :key="session.id"
          :index="String(session.id)"
          @click="openSession(session.id)"
        >
          {{ session.title || `会话 ${session.id}` }}
        </el-menu-item>
      </el-menu>
    </el-aside>

    <el-main class="main">
      <div class="header">
        <strong>答疑聊天</strong>
        <span class="header-hint">初中数学 · 问答与追问 · 提问知识点将用于后续出题</span>
      </div>

      <div ref="scrollBox" class="message-list">
        <div
          v-for="(message, index) in chat.messages"
          :key="message.id || index"
          :data-message-id="message.id || ''"
          class="message-row"
          :class="{ 'target-message': message.id === targetMessageId }"
          :style="{ justifyContent: message.role === 'user' ? 'flex-end' : 'flex-start' }"
        >
          <div v-if="message.role === 'user'" class="bubble bubble-user">
            {{ message.content }}
          </div>
          <div
            v-else
            class="bubble bubble-ai"
            v-html="renderMarkdown(message.content || (chat.loading ? '思考中…' : ''))"
          />
        </div>
        <div v-if="!chat.messages.length" class="empty-tip">
          输入问题开始答疑；追问会自动沿用当前会话上下文。
        </div>
      </div>

      <div class="input-bar">
        <el-input
          v-model="input"
          type="textarea"
          :rows="2"
          maxlength="2000"
          show-word-limit
          placeholder="请输入你的问题，Enter 发送，Shift+Enter 换行"
          @keydown.enter.exact.prevent="send"
        />
        <div class="buttons">
          <el-button type="primary" :loading="chat.loading" @click="send">发送</el-button>
          <el-button v-if="chat.loading" @click="stop">停止</el-button>
        </div>
      </div>
    </el-main>
  </el-container>
</template>

<style scoped>
.layout {
  height: calc(100vh - 64px);
  padding: 0;
}

.aside {
  border-right: 1px solid #e4e7ed;
  padding: 12px;
  display: flex;
  flex-direction: column;
  background: #fafafa;
}

.new-chat {
  width: 100%;
  margin-bottom: 12px;
}

.aside-title {
  font-size: 12px;
  color: #909399;
  padding: 0 4px 6px;
}

.session-menu {
  flex: 1;
  overflow: auto;
  background: transparent;
  border-right: none;
}

.main {
  padding: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.header {
  padding: 12px 20px;
  border-bottom: 1px solid #e4e7ed;
  display: flex;
  align-items: center;
  gap: 12px;
  background: #fff;
  text-align: left;
}

.header strong {
  color: #303133;
}

.header-hint {
  font-size: 12px;
  color: #909399;
}

.message-list {
  flex: 1;
  overflow: auto;
  padding: 20px;
  background: #f5f7fa;
  text-align: left;
}

.message-row {
  margin-bottom: 16px;
  display: flex;
}

.bubble {
  max-width: 70%;
  padding: 10px 14px;
  border-radius: 12px;
  line-height: 1.6;
  word-break: break-word;
  text-align: left;
}

.bubble-user {
  background: #409eff;
  color: #fff;
}

.bubble-ai {
  background: #fff;
  color: #303133;
  border: 1px solid #e4e7ed;
}

.target-message .bubble {
  outline: 2px solid #409eff;
  outline-offset: 2px;
}

.empty-tip {
  text-align: center;
  color: #c0c4cc;
  margin-top: 30vh;
  font-size: 14px;
}

.input-bar {
  padding: 12px 20px;
  border-top: 1px solid #e4e7ed;
  display: flex;
  gap: 12px;
  align-items: flex-end;
  background: #fff;
}

.input-bar :deep(.el-textarea) {
  flex: 1;
}

.buttons {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.bubble-ai :deep(p) {
  margin: 0 0 8px;
}

.bubble-ai :deep(p:last-child) {
  margin-bottom: 0;
}

.bubble-ai :deep(ul),
.bubble-ai :deep(ol) {
  margin: 6px 0 8px;
  padding-left: 1.5em;
}

.bubble-ai :deep(pre) {
  background: #1d1e1f;
  color: #d4d4d4;
  padding: 10px 12px;
  border-radius: 6px;
  overflow: auto;
}
</style>
