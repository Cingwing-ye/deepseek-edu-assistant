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

// ===== 新功能：面向初中生的数学助学 =====

// 获取某年级数学重难点。后端应返回 { points: [{title, detail}, ...] }
export const getDifficultPoints = (grade) =>
  post('/api/math/difficult-points', { grade })

// 制定学习计划。后端应返回 { plan: '计划正文（Markdown）' }
export const generatePlan = (grade, goal) =>
  post('/api/math/plan/generate', { grade, goal })

// 根据学习情况修改计划。后端应返回 { plan: '修改后的计划正文' }
export const revisePlan = (grade, plan, situation) =>
  post('/api/math/plan/revise', { grade, plan, situation })

// 流式发送问题：这是全文件最关键的函数
// onChunk 是一个回调函数，后端每吐出一段文字就调用它一次 → 实现打字机效果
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
  if (!res.ok || !res.body) throw new Error('网络开小差，请稍后重试')

  const reader = res.body.getReader()          // 拿到数据流的读取器
  const decoder = new TextDecoder('utf-8')     // 把字节转成文字
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })

    // SSE 协议：每条消息以换行分隔，形如 "data: {...}\n\n"
    const lines = buffer.split('\n')
    buffer = lines.pop() || ''   // 最后一行可能不完整，留到下一轮

    for (const line of lines) {
      if (!line.startsWith('data:')) continue
      const data = line.slice(5).trim()
      if (!data) continue
      if (data === '[DONE]' || data === 'DONE') return  // 结束标记

      try {
        const obj = JSON.parse(data)
        // 兼容三种常见格式：A 自定义的 {chunk}、DeepSeek/OpenAI 的 {choices[0].delta.content}、{content}
        const text = obj.chunk ?? obj.content ?? obj.choices?.[0]?.delta?.content ?? ''
        if (text) onChunk(text)
      } catch {
        // 不是 JSON 的纯文本帧，直接当文字显示
        onChunk(data)
      }
    }
  }
}
