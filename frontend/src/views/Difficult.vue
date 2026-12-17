<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getDifficultPoints } from '../api'
import { useUserStore } from '../stores'

const router = useRouter()
const user = useUserStore()

const loading = ref(false)
const points = ref([])

async function load() {
  if (!user.grade) return ElMessage.warning('请先选择年级')
  loading.value = true
  try {
    const data = await getDifficultPoints(user.grade)
    points.value = data.points || []
  } catch (e) {
    ElMessage.error(e.message || '加载重难点失败')
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="page-bg">
    <div class="topbar">
      <el-button text @click="router.push('/home')">← 返回工作台</el-button>
      <div class="brand">📌 {{ user.grade }}数学 · 重难点罗列</div>
      <el-button text @click="load" :loading="loading">刷新</el-button>
    </div>

    <div class="content">
      <div class="header-row">
        <div>
          <h2>{{ user.grade }}数学核心重难点</h2>
          <p class="sub">帮你看清本学期的重点与难点，学习更有方向</p>
        </div>
      </div>

      <el-skeleton v-if="loading" :rows="6" animated />

      <el-empty v-else-if="!points.length" description="暂无数据，后端接口接入后会显示" />

      <div v-else class="point-list">
        <el-card v-for="(p, i) in points" :key="i" class="point-card" shadow="hover">
          <div class="point-head">
            <span class="point-num">{{ i + 1 }}</span>
            <h3>{{ p.title }}</h3>
          </div>
          <p class="point-detail">{{ p.detail }}</p>
        </el-card>
      </div>
    </div>
  </div>
</template>

<style scoped>
.page-bg { min-height: 100vh; background: linear-gradient(135deg, #eef3ff 0%, #f5f7fa 100%); }
.topbar {
  height: 58px; background: #fff; border-bottom: 1px solid #eaeaea;
  display: flex; align-items: center; justify-content: space-between; padding: 0 24px;
}
.brand { font-size: 15px; font-weight: 600; color: #303133; }
.content { max-width: 900px; margin: 0 auto; padding: 32px 20px; }
.header-row h2 { margin: 0 0 6px; color: #303133; }
.sub { margin: 0 0 24px; font-size: 13px; color: #909399; }
.point-list { display: flex; flex-direction: column; gap: 14px; }
.point-card { padding: 6px 18px; }
.point-head { display: flex; align-items: center; gap: 12px; }
.point-num {
  width: 26px; height: 26px; border-radius: 50%; background: #409eff; color: #fff;
  display: inline-flex; align-items: center; justify-content: center; font-size: 13px; flex-shrink: 0;
}
.point-head h3 { margin: 0; font-size: 16px; color: #303133; }
.point-detail { margin: 10px 0 4px 38px; font-size: 14px; color: #606266; line-height: 1.7; white-space: pre-wrap; }
</style>
