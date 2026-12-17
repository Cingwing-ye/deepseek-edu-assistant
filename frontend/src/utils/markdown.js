import MarkdownIt from 'markdown-it'
import markdownItKatex from 'markdown-it-katex'
import DOMPurify from 'dompurify'

// markdown-it 负责 Markdown → HTML，markdown-it-katex 负责 $...$ / $$...$$ 公式
const md = new MarkdownIt({
  html: false,      // 不信任 AI 返回的原始 HTML
  linkify: true,
  breaks: true
}).use(markdownItKatex)

// 把 AI 返回的 Markdown 文本转成安全的 HTML（支持数学公式）
export function renderMarkdown(text) {
  if (!text) return ''
  const html = md.render(text)
  // 放行 KaTeX 生成的 MathML，同时保留 HTML 清洗以防 XSS
  return DOMPurify.sanitize(html, {
    USE_PROFILES: { html: true, mathMl: true }
  })
}
