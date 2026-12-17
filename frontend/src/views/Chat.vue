<script setup>
import { ref, onMounted, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { streamChat } from '../api'
import { useUserStore, useChatStore } from '../stores'
import { renderMarkdown } from '../utils/markdown'

const router = useRouter()
const user = useUserStore()
const chat = useChatStore()
const input = ref('')
const scrollBox = ref(null)

// 辅导角色列表：当前只保留初中数学
const roles = [
  { value: 'math_tutor', label: '初中数学' }
]

// 学情引导表单：年级必填，薄弱点和帮助目标可留空
const grades = ['初一', '初二', '初三']
const grade = ref('')
const weakPoints = ref('')
const helpGoal = ref('')

async function submitDiagnosis() {
  if (!grade.value) return ElMessage.warning('请选择年级')
  try {
    await chat.startDiagnosis(user.token, {
      grade: grade.value,
      weak_points: weakPoints.value.trim(),
      help_goal: helpGoal.value.trim()
    })
    ElMessage.success('学情诊断已生成，可以继续提问')
    scrollToBottom()
  } catch (e) {
    ElMessage.error(e.message || '学情诊断生成失败')
  }
}

// 滚动到底部（新消息或文字变长时）
function scrollToBottom() {
  nextTick(() => {
    if (scrollBox.value) scrollBox.value.scrollTop = scrollBox.value.scrollHeight
  })
}

// 发送消息
async function send() {
  const text = input.value.trim()
  // 需求 3.2.1：空消息拦截，提示语固定为"请输入有效问题"
  if (!text) return ElMessage.warning('请输入有效问题')
  if (text.length > 2000) return ElMessage.warning('问题不能超过 2000 字符')
  if (chat.loading) return

  // 先把用户的问题气泡加进去，再加一个空的 AI 气泡（等流式文字填充）
  chat.messages.push({ role: 'user', content: text })
  chat.messages.push({ role: 'assistant', content: '' })
  input.value = ''
  chat.loading = true
  scrollToBottom()

  chat.controller = new AbortController()
  try {
    await streamChat({
      token: user.token,
      message: text,
      role: chat.role,
      sessionId: chat.currentSessionId,
      signal: chat.controller.signal,
      // 后端每吐一段文字，就追加到最后一个 AI 气泡里 → 打字机效果
      onChunk: (chunk) => {
        chat.messages[chat.messages.length - 1].content += chunk
        scrollToBottom()
      }
    })
  } catch (e) {
    const last = chat.messages[chat.messages.length - 1]
    if (last && !last.content) {
      last.content = '网络开小差，请稍后重试'
    } else {
      ElMessage.error('网络开小差，请稍后重试')
    }
  } finally {
    chat.loading = false
    chat.controller = null
  }
}

// 停止生成：掐断正在进行的请求
function stop() {
  if (chat.controller) chat.controller.abort()
}

// 打开某个历史会话
async function openSession(id) {
  await chat.openSession(user.token, id)
  scrollToBottom()
}

// 退出登录
function logout() {
  user.logout()
  router.push('/login')
}

// 页面加载时：未登录跳登录页；已有诊断则打开最新一条，否则显示引导卡片
onMounted(async () => {
  if (!user.token) return router.push('/login')
  try {
    await chat.loadSessions(user.token)
    if (chat.sessions.length) {
      await chat.openSession(user.token, chat.sessions[0].id)
      scrollToBottom()
    } else {
      chat.newSession()
    }
  } catch (e) {
    ElMessage.error(e.message)
  }
})
</script>

<template>
  <el-container class="layout">
    <!-- 左侧：历史会话栏 -->
    <el-aside width="240px" class="aside">
      <el-button class="new-chat" @click="chat.newSession()">学情诊断</el-button>
      <el-button class="new-chat" @click="chat.newSession()">＋ 新对话</el-button>
      <div class="aside-title">历史记录</div>
      <el-menu class="session-menu">
        <el-menu-item
          v-for="s in chat.sessions"
          :key="s.id"
          :index="String(s.id)"
          @click="openSession(s.id)"
        >
          {{ s.title || ('会话 ' + s.id) }}
        </el-menu-item>
      </el-menu>
      <div class="user-bar">
        <span>{{ user.username || '已登录用户' }}</span>
        <el-button text size="small" @click="logout">退出</el-button>
      </div>
    </el-aside>

    <!-- 右侧：主聊天区 -->
    <el-main class="main">
      <!-- 顶部：站点名称与角色切换 -->
      <div class="header">
        <strong class="app-title">智数课堂</strong>
        <span>辅导角色：</span>
        <el-select v-model="chat.role" style="width: 170px">
          <el-option
            v-for="r in roles"
            :key="r.value"
            :label="r.label"
            :value="r.value"
          />
        </el-select>
      </div>

      <!-- 中间：消息气泡列表 -->
      <div ref="scrollBox" class="message-list">
        <div
          v-for="(m, i) in chat.messages"
          :key="i"
          class="message-row"
          :style="{ justifyContent: m.role === 'user' ? 'flex-end' : 'flex-start' }"
        >
          <div v-if="m.role === 'user'" class="bubble bubble-user">{{ m.content }}</div>
          <div v-else class="bubble bubble-ai" v-html="renderMarkdown(m.content || (chat.loading ? '思考中…' : ''))" />
        </div>
        <div v-if="!chat.messages.length" class="guide-card">
          <h3>学习引导 · 学情诊断</h3>
          <p class="guide-desc">
            先回答下面三个问题，智数课堂会为你生成初中数学核心知识点梳理、薄弱点学习建议、3 道针对性练习题（含答案与解析）以及推荐学习资源类型。
          </p>
          <el-form label-position="top" @submit.prevent="submitDiagnosis">
            <el-form-item label="你现在初几？">
              <el-select v-model="grade" placeholder="请选择年级" style="width: 100%">
                <el-option v-for="g in grades" :key="g" :label="g" :value="g" />
              </el-select>
            </el-form-item>
            <el-form-item label="数学薄弱知识点（可留空）">
              <el-input
                v-model="weakPoints"
                type="textarea"
                :rows="2"
                placeholder="例如：一元二次方程、函数图像"
              />
            </el-form-item>
            <el-form-item label="希望获得什么帮助？（可留空）">
              <el-input
                v-model="helpGoal"
                type="textarea"
                :rows="2"
                placeholder="例如：帮我梳理知识点并出题练习"
              />
            </el-form-item>
            <el-button type="primary" native-type="submit" :loading="chat.diagnosing">
              生成学情诊断
            </el-button>
          </el-form>
        </div>
      </div>

      <!-- 底部：输入框 + 发送按钮 -->
      <div class="input-bar">
        <el-input
          v-model="input"
          type="textarea"
          :rows="2"
          maxlength="2000"
          show-word-limit
          placeholder="请输入你的问题，Enter 发送，Shift+Enter 换行"
          :disabled="false"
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
.layout { height: 100vh; padding: 0; }
.aside {
  border-right: 1px solid #e4e7ed;
  padding: 12px;
  display: flex;
  flex-direction: column;
  background: #fafafa;
}
.new-chat { width: 100%; margin-bottom: 12px; }
.aside-title { font-size: 12px; color: #909399; padding: 0 4px 6px; }
.session-menu { flex: 1; overflow: auto; background: transparent; border-right: none; }
.user-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13px;
  color: #606266;
  border-top: 1px solid #e4e7ed;
  padding-top: 10px;
}
.main { padding: 0; display: flex; flex-direction: column; overflow: hidden; }
.header {
  padding: 12px 20px;
  border-bottom: 1px solid #e4e7ed;
  display: flex;
  align-items: center;
  gap: 10px;
  background: #fff;
}
.app-title { font-size: 16px; font-weight: 600; color: #303133; margin-right: 8px; }
.message-list { flex: 1; overflow: auto; padding: 20px; background: #f5f7fa; text-align: left; }
.message-row { margin-bottom: 16px; display: flex; }
.bubble {
  max-width: 70%;
  padding: 10px 14px;
  border-radius: 12px;
  line-height: 1.6;
  word-break: break-word;
  text-align: left; /* 覆盖全局 #app 的 text-align: center */
}
.bubble-user { background: #409eff; color: #fff; }
.bubble-ai { background: #fff; color: #303133; border: 1px solid #e4e7ed; }
.empty-tip {
  text-align: center;
  color: #c0c4cc;
  margin-top: 30vh;
  font-size: 15px;
}
.guide-card {
  max-width: 640px;
  margin: 0 auto;
  padding: 22px 24px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 12px;
  text-align: left;
}
.guide-card h3 { margin: 0 0 8px; font-size: 18px; color: #303133; }
.guide-desc { margin: 0 0 16px; font-size: 13px; color: #606266; line-height: 1.6; }
.input-bar {
  padding: 12px 20px;
  border-top: 1px solid #e4e7ed;
  display: flex;
  gap: 12px;
  align-items: flex-end;
  background: #fff;
}
.input-bar :deep(.el-textarea) { flex: 1; }
.buttons { display: flex; flex-direction: column; gap: 6px; }
/* Markdown 正文排版：左对齐、正常列表缩进、合理段落间距 */
.bubble-ai { line-height: 1.6; }
.bubble-ai :deep(p) { margin: 0 0 8px; }
.bubble-ai :deep(p:last-child) { margin-bottom: 0; }
.bubble-ai :deep(ul),
.bubble-ai :deep(ol) {
  margin: 6px 0 8px;
  padding-left: 1.5em;
  list-style-position: outside;
}
.bubble-ai :deep(li) { margin: 2px 0; line-height: 1.6; }
.bubble-ai :deep(.katex-display) { overflow-x: auto; overflow-y: hidden; padding: 4px 0; }
.bubble-ai :deep(pre) {
  background: #1d1e1f;
  color: #d4d4d4;
  padding: 10px 12px;
  border-radius: 6px;
  overflow: auto;
}
.bubble-ai :deep(code) { font-family: Consolas, Monaco, monospace; }
</style>
