// 后端 FastAPI 的地址。等 A 的服务跑起来后，按实际端口改这里。
const BASE = 'http://localhost:8000'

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
  if (!res.ok) throw new Error('会话列表加载失败')
  return res.json()
}

// 拿某个会话里的历史消息
export async function getMessages(token, sessionId) {
  const res = await fetch(BASE + `/api/sessions/${sessionId}/messages`, {
    headers: { Authorization: 'Bearer ' + token }
  })
  if (!res.ok) throw new Error('历史消息加载失败')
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
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || '学情诊断生成失败')
  }
  return res.json()
}

// 重新打开历史诊断
export async function getDiagnosis(token, id) {
  const res = await fetch(BASE + '/api/diagnosis/' + id, {
    headers: { Authorization: 'Bearer ' + token }
  })
  if (!res.ok) throw new Error('诊断记录加载失败')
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
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || '网络开小差，请稍后重试')
  }

  const data = await res.json()
  const text = data.reply ?? data.content ?? data.message ?? ''
  if (text) onChunk(text)
}
