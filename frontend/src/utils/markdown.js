import MarkdownIt from 'markdown-it'
import markdownItKatex from 'markdown-it-katex'
import DOMPurify from 'dompurify'

// markdown-it 负责 Markdown → HTML，markdown-it-katex 负责 $...$ / $$...$$ 公式
const md = new MarkdownIt({
  html: false,      // 不信任 AI 返回的原始 HTML
  linkify: true,
  breaks: true
}).use(markdownItKatex, {
  strict: 'ignore',
  throwOnError: false
})

// 把 AI 返回的 Markdown 文本转成安全的 HTML（支持数学公式）
export function renderMarkdown(text) {
  if (!text) return ''
  const html = md.render(text)
  // 放行 KaTeX 生成的 MathML，同时保留 HTML 清洗以防 XSS
  return DOMPurify.sanitize(html, {
    USE_PROFILES: { html: true, mathMl: true }
  })
}

// 把诊断报告压成一段纯文本摘要，供学习档案和历史列表展示
export function toPlainText(text, maxLength = 160) {
  if (!text) return ''
  const plain = text
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/\$\$[\s\S]*?\$\$/g, ' 公式 ')
    .replace(/\$[^$]+\$/g, ' 公式 ')
    .replace(/[#>*_~`|\-]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
  return plain.length > maxLength ? `${plain.slice(0, maxLength)}…` : plain
}
