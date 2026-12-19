// 后端 FastAPI 的地址。等 A 的服务跑起来后，按实际端口改这里。
const BASE = 'http://localhost:8000'

// 统一的鉴权失败处理：token 可能未过期但签名无效，必须清理并重新登录
async function ensureOk(res, fallbackMessage) {
  if (res.ok) return
  if (res.status === 401) {
    localStorage.removeItem('token')
    localStorage.removeItem('username')
    const redirect = window.location.pathname + window.location.search
    window.location.replace(`/login?redirect=${encodeURIComponent(redirect)}`)
    throw new Error('登录状态已失效，请重新登录')
  }
  const err = await res.json().catch(() => ({}))
  throw new Error(err.detail || fallbackMessage)
}

// 通用的 POST 请求（登录、注册用）
async function post(path, body) {
  let res
  try {
    res = await fetch(BASE + path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body)
    })
  } catch {
    throw new Error('无法连接服务器，请确认后端服务已启动')
  }
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || '请求失败')
  }
  return res.json()
}

// 通用的 GET 请求（需要登录态）
async function get(path, token, params = {}) {
  const query = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== null && value !== undefined && value !== '') {
      query.append(key, String(value))
    }
  })
  const suffix = query.toString() ? `?${query.toString()}` : ''
  const res = await fetch(BASE + path + suffix, {
    headers: { Authorization: 'Bearer ' + token }
  })
  await ensureOk(res, '请求失败')
  return res.json()
}

// 通用的带登录态 POST 请求
async function authPost(path, token, body = {}) {
  const res = await fetch(BASE + path, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: 'Bearer ' + token
    },
    body: JSON.stringify(body)
  })
  await ensureOk(res, '请求失败')
  return res.json()
}

// 注册
export const register = (username, password) =>
  post('/api/auth/register', { username, password })

// 登录
export const login = (username, password) =>
  post('/api/auth/login', { username, password })

// 拿会话列表（侧边栏历史记录用）
export async function getSessions(token) {
  const res = await fetch(BASE + '/api/sessions', {
    headers: { Authorization: 'Bearer ' + token }
  })
  await ensureOk(res, '会话列表加载失败')
  return res.json()
}

// 拿某个会话里的历史消息
export async function getMessages(token, sessionId) {
  const res = await fetch(BASE + `/api/sessions/${sessionId}/messages`, {
    headers: { Authorization: 'Bearer ' + token }
  })
  await ensureOk(res, '历史消息加载失败')
  return res.json()
}

// 创建学情诊断：年级必填，薄弱点和帮助目标可留空
export async function createDiagnosis(token, payload) {
  const res = await fetch(BASE + '/api/diagnosis', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: 'Bearer ' + token
    },
    body: JSON.stringify(payload)
  })
  await ensureOk(res, '学情诊断生成失败')
  return res.json()
}

// 重新打开历史诊断
export async function getDiagnosis(token, id) {
  const res = await fetch(BASE + '/api/diagnosis/' + id, {
    headers: { Authorization: 'Bearer ' + token }
  })
  if (res.status === 404) return null   // 普通答疑会话没有关联诊断
  await ensureOk(res, '诊断记录加载失败')
  return res.json()
}

// 诊断历史列表（学情诊断页用）
export const getDiagnoses = (token) => get('/api/diagnoses', token)

// 习题练习
export const getExerciseSets = (token, params = {}) =>
  get('/api/exercises', token, params)
export const getExerciseSet = (token, setId) =>
  get(`/api/exercises/${setId}`, token)
export const generateExercises = (token, payload) =>
  authPost('/api/exercises/generate', token, payload)
export const submitExercise = (token, setId, answers) =>
  authPost(`/api/exercises/${setId}/submit`, token, { answers })
export const repracticeMistakes = (token, payload) =>
  authPost('/api/exercises/repractice', token, payload)

// 错题查询（只来自习题自动判题，支持按练习筛选和分页）
export const getMistakes = (token, params = {}) =>
  get('/api/mistakes', token, params)

// 错题统计（学习档案首页用）
export const getMistakeStats = (token) => get('/api/mistakes/stats', token)

// 最近错题知识点摘要（诊断页 / 错题本页展示 Prompt 注入依据）
export const getLearningContext = (token) => get('/api/learning-context', token)

// 学习报告汇总
export const getLearningReport = (token) => get('/api/report', token)

// 标记 / 取消标记错题
export async function setMistake(token, messageId, marked) {
  const res = await fetch(BASE + `/api/messages/${messageId}/mistake`, {
    method: marked ? 'POST' : 'DELETE',
    headers: { Authorization: 'Bearer ' + token }
  })
  await ensureOk(res, '错题标记失败')
  return res.json()
}

// 普通 JSON 发送问题：后端 /api/chat 返回 { reply, model, usage }
// 把整段回复一次性交给 onChunk，页面仍走同一个渲染逻辑
export async function streamChat({ token, message, role, sessionId, onChunk, signal }) {
  const res = await fetch(BASE + '/api/chat', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: 'Bearer ' + token
    },
    body: JSON.stringify({ message, role, session_id: sessionId }),
    signal // 用于「停止生成」按钮
  })
  await ensureOk(res, '网络开小差，请稍后重试')

  const data = await res.json()
  const text = data.reply ?? data.content ?? data.message ?? ''
  if (text) onChunk(text)
  return data
}
