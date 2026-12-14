import { marked } from 'marked'
import DOMPurify from 'dompurify'

// 把 AI 返回的 Markdown 文本转成安全的 HTML
// marked: Markdown → HTML；DOMPurify: 过滤危险标签，防止 XSS 注入
export function renderMarkdown(text) {
  if (!text) return ''
  return DOMPurify.sanitize(marked.parse(text))
}
