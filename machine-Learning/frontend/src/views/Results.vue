<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import apiClient from '../api'

const router = useRouter()

const loading = ref(true)
const results = ref<any>(null)
const imageUrls = ref<Record<string, string>>({})

onMounted(async () => {
  await loadResults()
})

const loadResults = async () => {
  loading.value = true
  try {
    const data: any = await apiClient.getResults()
    results.value = data

    // 生成图片URL
    const imageKeys = Object.keys(data).filter(k =>
      k !== 'model_results' && k !== 'cleaned_csv'
    )
    imageUrls.value = Object.fromEntries(
      imageKeys.map(k => [k, apiClient.getResultImage(k)])
    )
  } catch (error: any) {
    console.error('加载结果失败:', error)
  } finally {
    loading.value = false
  }
}

const goBack = () => {
  router.push('/')
}

const goToTrain = () => {
  router.push('/model-train')
}

// 模型结果数据
const modelResults = computed(() => {
  if (!results.value?.model_results) return []
  return Object.entries(results.value.model_results).map(([name, data]: [string, any]) => ({
    name,
    rmse: Math.round(data.RMSE),
    mae: Math.round(data.MAE),
    r2: (data.R2 * 100).toFixed(1)
  }))
})

// 最佳模型
const bestModel = computed(() => {
  if (!modelResults.value.length) return null
  return modelResults.value.reduce((best, current) =>
    current.rmse < best.rmse ? current : best
  )
})

// 可用图片
const availableImages = computed(() => {
  return Object.entries(imageUrls.value).map(([name, url]) => ({
    name: getImageDisplayName(name),
    url
  }))
})

function getImageDisplayName(name: string): string {
  const names: Record<string, string> = {
    'data_exploration': '数据探索分析',
    'prediction_scatter': '预测散点图',
    'feature_importance': '特征重要性'
  }
  return names[name] || name
}
</script>

<template>
  <div class="results-container">
    <header class="page-header">
      <button class="back-btn" @click="goBack">← 返回</button>
      <h1 class="page-title">训练结果</h1>
      <div class="header-spacer"></div>
    </header>

    <div v-if="loading" class="loading">
      <div class="spinner"></div>
      <p>加载中...</p>
    </div>

    <div v-else-if="!results" class="empty-state">
      <div class="empty-icon">📊</div>
      <h2>暂无训练结果</h2>
      <p>请先进行模型训练</p>
      <button class="go-train-btn" @click="goToTrain">去训练模型</button>
    </div>

    <div v-else class="main-content">
      <!-- 模型评估结果 -->
      <div class="section-card model-results">
        <h2 class="section-title">📊 模型评估对比</h2>

        <table class="results-table">
          <thead>
            <tr>
              <th>模型</th>
              <th>RMSE ↓</th>
              <th>MAE ↓</th>
              <th>R² ↑</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="model in modelResults"
              :key="model.name"
              :class="{ best: model.name === bestModel?.name }"
            >
              <td>{{ model.name }}</td>
              <td>{{ model.rmse.toLocaleString() }} 元/㎡</td>
              <td>{{ model.mae.toLocaleString() }} 元/㎡</td>
              <td>{{ model.r2 }}%</td>
            </tr>
          </tbody>
        </table>

        <div v-if="bestModel" class="best-badge">
          🏆 最佳模型：{{ bestModel.name }}
        </div>

        <div class="metrics-info">
          <div class="metric-tip">
            <strong>RMSE</strong>: 均方根误差，越小越好
          </div>
          <div class="metric-tip">
            <strong>MAE</strong>: 平均绝对误差，越小越好
          </div>
          <div class="metric-tip">
            <strong>R²</strong>: 拟合度，越接近100%越好
          </div>
        </div>
      </div>

      <!-- 可视化图表 -->
      <div v-if="availableImages.length" class="section-card charts">
        <h2 class="section-title">📈 可视化图表</h2>

        <div class="charts-grid">
          <div
            v-for="image in availableImages"
            :key="image.name"
            class="chart-item"
          >
            <h3 class="chart-title">{{ image.name }}</h3>
            <img :src="image.url" :alt="image.name" class="chart-image">
            <a :href="image.url" target="_blank" class="chart-link">
              在新窗口打开 →
            </a>
          </div>
        </div>
      </div>

      <!-- 快速操作 -->
      <div class="section-card actions">
        <h2 class="section-title">⚡ 快速操作</h2>

        <div class="action-buttons">
          <button class="action-btn primary" @click="goToTrain">
            <span class="action-icon">🔄</span>
            <span>重新训练模型</span>
          </button>

          <button class="action-btn" @click="loadResults">
            <span class="action-icon">🔃</span>
            <span>刷新结果</span>
          </button>

          <a href="http://localhost:8000/docs" target="_blank" class="action-btn">
            <span class="action-icon">📖</span>
            <span>查看API文档</span>
          </a>
        </div>
      </div>
    </div>
  </div>
</template>

<style lang="scss" scoped>
.results-container {
  min-height: 100vh;
  padding: 20px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
}

.page-header {
  display: flex;
  align-items: center;
  gap: 20px;
  margin-bottom: 30px;

  .back-btn {
    padding: 10px 20px;
    background: rgba(255, 255, 255, 0.2);
    border: 1px solid rgba(255, 255, 255, 0.3);
    border-radius: 10px;
    color: #fff;
    cursor: pointer;
    transition: all 0.3s;

    &:hover {
      background: rgba(255, 255, 255, 0.3);
    }
  }

  .page-title {
    font-size: 32px;
    font-weight: bold;
    color: #fff;
    margin: 0;
  }

  .header-spacer {
    flex: 1;
  }
}

.loading {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 300px;
  color: #fff;

  .spinner {
    width: 40px;
    height: 40px;
    border: 3px solid rgba(255, 255, 255, 0.3);
    border-top-color: #fff;
    border-radius: 50%;
    animation: spin 0.8s linear infinite;
  }

  p {
    margin-top: 20px;
    font-size: 16px;
  }
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 400px;
  background: rgba(255, 255, 255, 0.95);
  border-radius: 16px;
  text-align: center;

  .empty-icon {
    font-size: 64px;
    margin-bottom: 16px;
  }

  h2 {
    font-size: 20px;
    color: #333;
    margin: 0 0 8px 0;
  }

  p {
    font-size: 14px;
    color: #666;
    margin: 0 0 20px 0;
  }

  .go-train-btn {
    padding: 12px 24px;
    font-size: 16px;
    color: #fff;
    background: linear-gradient(135deg, #67c23a 0%, #5a9e2a 100%);
    border: none;
    border-radius: 10px;
    cursor: pointer;
    transition: all 0.3s;

    &:hover {
      transform: translateY(-2px);
      box-shadow: 0 8px 20px rgba(103, 194, 58, 0.4);
    }
  }
}

.main-content {
  max-width: 1200px;
  width: 100%;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.section-card {
  background: rgba(255, 255, 255, 0.95);
  border-radius: 16px;
  padding: 24px;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.2);
}

.section-title {
  font-size: 18px;
  color: #333;
  margin: 0 0 20px 0;
}

.results-table {
  width: 100%;
  border-collapse: collapse;
  margin-bottom: 20px;

  th {
    padding: 14px;
    text-align: left;
    background: #f5f7fa;
    color: #666;
    font-size: 13px;
    font-weight: 600;
    border-bottom: 2px solid #ddd;
  }

  td {
    padding: 14px;
    border-bottom: 1px solid #eee;
    font-size: 14px;
    color: #333;
  }

  tr {
    &.best {
      background: #f0f9ff;
    }

    &:hover:not(.best) {
      background: #fafafa;
    }
  }
}

.best-badge {
  padding: 12px 20px;
  background: linear-gradient(135deg, #ffd700 0%, #ffed4e 100%);
  border-radius: 10px;
  text-align: center;
  font-size: 15px;
  font-weight: bold;
  color: #fff;
  margin-bottom: 20px;
}

.metrics-info {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 12px;

  .metric-tip {
    padding: 10px 14px;
    background: #f5f7fa;
    border-radius: 8px;
    font-size: 13px;
    color: #666;
    line-height: 1.5;

    strong {
      color: #409eff;
    }
  }
}

.charts-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 20px;
}

.chart-item {
  background: #fafafa;
  border-radius: 12px;
  padding: 16px;
}

.chart-title {
  font-size: 14px;
  color: #333;
  margin: 0 0 12px 0;
}

.chart-image {
  width: 100%;
  border-radius: 8px;
  border: 1px solid #eee;
}

.chart-link {
  display: inline-block;
  margin-top: 10px;
  font-size: 13px;
  color: #409eff;
  text-decoration: none;

  &:hover {
    text-decoration: underline;
  }
}

.action-buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.action-btn {
  flex: 1;
  min-width: 160px;
  padding: 14px 20px;
  font-size: 14px;
  border: none;
  border-radius: 10px;
  cursor: pointer;
  transition: all 0.3s;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  text-decoration: none;
  color: inherit;

  &.primary {
    background: linear-gradient(135deg, #409eff 0%, #36a2eb 100%);
    color: #fff;

    &:hover {
      transform: translateY(-2px);
      box-shadow: 0 8px 20px rgba(64, 158, 255, 0.4);
    }
  }

  &:not(.primary) {
    background: #f5f7fa;
    color: #333;

    &:hover {
      background: #eee;
    }
  }

  .action-icon {
    font-size: 18px;
  }
}
</style>
