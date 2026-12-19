<script setup>
import { computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { useUserStore, useChatStore } from '../stores'
import { renderMarkdown } from '../utils/markdown'

const user = useUserStore()
const chat = useChatStore()

const report = computed(() => chat.report)
const loading = computed(() => chat.reportLoading)
const trend = computed(() => report.value?.accuracy_trend || [])
const distribution = computed(() => report.value?.knowledge_distribution || [])
const diagnosis = computed(() => report.value?.latest_diagnosis)
const maxCount = computed(() =>
  Math.max(1, ...distribution.value.map((item) => item.count || 0))
)

function accuracyColor(value) {
  if (value >= 80) return '#67c23a'
  if (value >= 60) return '#e6a23c'
  return '#f56c6c'
}

function barPercentage(count) {
  return Math.round(((count || 0) / maxCount.value) * 100)
}

async function refresh() {
  try {
    await chat.loadReport(user.token)
  } catch (e) {
    ElMessage.error(e.message || '学习报告加载失败')
  }
}

onMounted(refresh)
</script>

<template>
  <div class="report-page">
    <div class="page-head">
      <div>
        <h2>学习报告</h2>
        <p>汇总最近 14 天的练习表现、错题知识点和诊断结果，生成下一步学习建议。</p>
      </div>
      <el-button size="small" :loading="loading" @click="refresh">刷新报告</el-button>
    </div>

    <div v-loading="loading" class="report-body">
      <el-alert
        v-if="!loading && !report"
        class="context-alert"
        type="info"
        show-icon
        :closable="false"
        title="暂无学习报告数据"
        description="完成一组习题或生成一次学情诊断后，这里会自动汇总你的学习情况。"
      />

      <el-row :gutter="16" class="summary-row">
        <el-col :span="12">
          <el-card shadow="never" class="panel">
            <p class="stat-label">最近练习（14 天）</p>
            <p class="stat-value">{{ report?.recent_practice_count ?? 0 }}</p>
            <p class="stat-hint">有作答记录的练习次数</p>
          </el-card>
        </el-col>
        <el-col :span="12">
          <el-card shadow="never" class="panel">
            <p class="stat-label">最近错题（14 天）</p>
            <p class="stat-value">{{ report?.recent_mistake_count ?? 0 }}</p>
            <p class="stat-hint">当前待复习错题数</p>
          </el-card>
        </el-col>
      </el-row>

      <el-row :gutter="16">
        <el-col :span="14">
          <el-card shadow="never" class="panel">
            <template #header>
              <div class="card-head">
                <span>正确率趋势</span>
                <span class="card-note">最近 10 次练习</span>
              </div>
            </template>
            <el-table v-if="trend.length" :data="trend" size="small" class="trend-table">
              <el-table-column prop="practice_id" label="练习" width="80" />
              <el-table-column label="时间" min-width="160">
                <template #default="{ row }">
                  <span class="muted">{{ row.created_at || '未知时间' }}</span>
                </template>
              </el-table-column>
              <el-table-column label="正确率" min-width="230">
                <template #default="{ row }">
                  <div class="accuracy-cell">
                    <el-progress
                      :percentage="row.accuracy"
                      :color="accuracyColor(row.accuracy)"
                      :stroke-width="10"
                    />
                    <span class="accuracy-text">
                      {{ row.correct_count }}/{{ row.total }} · {{ row.accuracy }}%
                    </span>
                  </div>
                </template>
              </el-table-column>
            </el-table>
            <el-empty
              v-else
              description="暂无已作答练习，完成一组习题后即可看到趋势"
              :image-size="70"
            />
          </el-card>
        </el-col>

        <el-col :span="10">
          <el-card shadow="never" class="panel">
            <template #header>
              <div class="card-head">
                <span>错题知识点分布</span>
                <span class="card-note">按当前待复习错题统计</span>
              </div>
            </template>
            <div v-if="distribution.length" class="point-bars">
              <div
                v-for="item in distribution"
                :key="item.knowledge_point"
                class="point-row"
              >
                <div class="point-line">
                  <span class="point-name">{{ item.knowledge_point }}</span>
                  <span class="point-count">{{ item.count }} 次</span>
                </div>
                <el-progress
                  :percentage="barPercentage(item.count)"
                  :stroke-width="8"
                  :show-text="false"
                />
              </div>
            </div>
            <el-empty
              v-else
              description="当前没有待巩固错题知识点"
              :image-size="70"
            />
          </el-card>
        </el-col>
      </el-row>

      <el-row :gutter="16">
        <el-col :span="12">
          <el-card shadow="never" class="panel">
            <template #header><span>最近一次诊断摘要</span></template>
            <template v-if="diagnosis">
              <p class="diagnosis-meta">
                年级：{{ diagnosis.grade }}
                <span class="divider">|</span>
                {{ diagnosis.created_at || '未知时间' }}
              </p>
              <div v-if="diagnosis.weak_points?.length" class="point-tags">
                <el-tag
                  v-for="point in diagnosis.weak_points"
                  :key="point"
                  size="small"
                  type="warning"
                  effect="plain"
                >
                  {{ point }}
                </el-tag>
              </div>
              <p v-else class="muted">本次诊断未标记薄弱点</p>
              <div
                class="markdown-body summary-text"
                v-html="renderMarkdown(diagnosis.summary || '')"
              />
            </template>
            <el-empty
              v-else
              description="还没有诊断记录，先去做一次学情诊断吧"
              :image-size="70"
            />
          </el-card>
        </el-col>

        <el-col :span="12">
          <el-card shadow="never" class="panel">
            <template #header>
              <div class="card-head">
                <span>下一步建议</span>
                <el-tag
                  v-if="report?.advice_source"
                  size="small"
                  :type="report.advice_source === 'rule' ? 'info' : 'success'"
                  effect="plain"
                >
                  {{ report.advice_source === 'rule' ? '规则生成' : '模型生成' }}
                </el-tag>
              </div>
            </template>
            <p class="advice-text">
              {{ report?.next_step_advice || '暂无建议，完成练习和诊断后会生成学习建议。' }}
            </p>
            <p class="advice-foot">
              当前来源：{{ report?.advice_source || 'none' }}
            </p>
          </el-card>
        </el-col>
      </el-row>
    </div>
  </div>
</template>

<style scoped>
.report-page {
  padding: 24px;
  box-sizing: border-box;
}

.page-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
  text-align: left;
}

.page-head p {
  margin-top: 6px;
  font-size: 13px;
  color: #909399;
}

.report-body {
  min-height: 240px;
}

.context-alert {
  margin-bottom: 16px;
}

.summary-row {
  margin-bottom: 16px;
}

.panel {
  margin-bottom: 16px;
}

.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.card-note {
  font-size: 12px;
  color: #909399;
}

.stat-label {
  margin: 0;
  font-size: 13px;
  color: #909399;
}

.stat-value {
  margin: 8px 0 4px;
  font-size: 30px;
  font-weight: 600;
  color: #303133;
}

.stat-hint {
  margin: 0;
  font-size: 12px;
  color: #a8abb2;
}

.trend-table {
  width: 100%;
}

.accuracy-cell {
  display: flex;
  align-items: center;
  gap: 12px;
}

.accuracy-cell :deep(.el-progress) {
  flex: 1;
}

.accuracy-text {
  flex: 0 0 auto;
  font-size: 12px;
  color: #606266;
}

.point-bars {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.point-line {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 6px;
}

.point-name {
  font-size: 13px;
  color: #303133;
  text-align: left;
}

.point-count {
  flex: 0 0 auto;
  font-size: 12px;
  color: #909399;
}

.point-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 10px 0;
}

.diagnosis-meta {
  margin: 0;
  font-size: 12px;
  color: #909399;
  text-align: left;
}

.divider {
  margin: 0 8px;
  color: #c0c4cc;
}

.summary-text {
  max-height: 220px;
  overflow: auto;
  padding: 10px 12px;
  background: #f8f8fb;
  border-radius: 6px;
  font-size: 13px;
  line-height: 1.7;
  color: #606266;
  white-space: normal;
  word-break: break-word;
  text-align: left;
}

.summary-text :deep(h1),
.summary-text :deep(h2),
.summary-text :deep(h3),
.summary-text :deep(h4),
.summary-text :deep(h5),
.summary-text :deep(h6) {
  margin: 8px 0 6px;
  font-size: 14px;
  line-height: 1.5;
  color: #303133;
}

.summary-text :deep(p) {
  margin: 0 0 8px;
}

.summary-text :deep(p:last-child) {
  margin-bottom: 0;
}

.summary-text :deep(ul),
.summary-text :deep(ol) {
  margin: 6px 0 8px;
  padding-left: 1.5em;
}

.summary-text :deep(li) {
  margin: 2px 0;
}

.summary-text :deep(strong) {
  color: #303133;
  font-weight: 600;
}

.summary-text :deep(code) {
  padding: 1px 4px;
  background: #eef0f5;
  border-radius: 3px;
  font-size: 12px;
}

.summary-text :deep(pre) {
  margin: 6px 0 8px;
  padding: 10px 12px;
  background: #1d1e1f;
  color: #d4d4d4;
  border-radius: 6px;
  overflow: auto;
}

.summary-text :deep(.katex-display) {
  overflow-x: auto;
  overflow-y: hidden;
  padding: 2px 0;
}

.advice-text {
  margin: 0;
  padding: 14px;
  background: #f5faff;
  border-left: 3px solid #409eff;
  border-radius: 4px;
  font-size: 14px;
  line-height: 1.8;
  color: #303133;
  text-align: left;
}

.advice-foot {
  margin: 10px 0 0;
  font-size: 12px;
  color: #909399;
  text-align: left;
}

.muted {
  color: #909399;
}

@media (max-width: 1100px) {
  .report-page :deep(.el-col) {
    margin-bottom: 4px;
  }
}

@media (max-width: 900px) {
  .report-page {
    padding: 16px;
  }
  .page-head {
    flex-direction: column;
  }
  .accuracy-cell {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
