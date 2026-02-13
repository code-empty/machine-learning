<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import apiClient, { type TrainResponse, type ReloadModelsResponse } from '../api'

const router = useRouter()

const loading = ref(false)
const logs = ref<string[]>([])
const results = ref<any>(null)

const trainModel = async () => {
  loading.value = true
  logs.value = ['开始训练模型...']

  try {
    const response = (await apiClient.trainModel()) as TrainResponse

    if (!response.success) {
      logs.value.push('训练失败')
      ElMessage.error('模型训练失败')
      return
    }

    logs.value = ['模型训练完成', ...(response.output || [])]
    results.value = response.model_results

    if (response.reload_success) {
      logs.value.push(`模型重载成功: ${response.reloaded_models?.join(', ') || '无'}`)
      logs.value.push(`当前模型版本: ${response.model_version || '未知'}`)
      if (typeof response.total_versions === 'number') {
        logs.value.push(`历史模型版本总数: ${response.total_versions}`)
      }
      ElMessage.success({
        message: '训练完成并已加载最新模型',
        duration: 3000,
      })
    } else {
      logs.value.push(`模型重载失败: ${response.reload_message || '未知错误'}`)
      ElMessage.warning('训练完成，但模型重载失败，正在重试...')

      try {
        const retry = (await apiClient.reloadModels()) as ReloadModelsResponse
        if (retry.success) {
          logs.value.push(`重载重试成功: ${retry.models?.join(', ') || '无'}`)
          logs.value.push(`当前模型版本: ${retry.model_version || '未知'}`)
          if (typeof retry.total_versions === 'number') {
            logs.value.push(`历史模型版本总数: ${retry.total_versions}`)
          }
          ElMessage.success('模型重载重试成功')
        } else {
          logs.value.push(`重载重试失败: ${retry.message || '未知错误'}`)
        }
      } catch (retryError: any) {
        logs.value.push(`重载重试失败: ${retryError?.detail || retryError?.message || '未知错误'}`)
        ElMessage.warning('模型重载重试失败，请稍后在预测页自动重载')
      }
    }
  } catch (error: any) {
    logs.value.push(`错误: ${error?.detail || error?.message}`)
    ElMessage.error('请求失败，请检查后端服务')
  } finally {
    loading.value = false
  }
}

const goBack = () => {
  router.push('/')
}

const goToResults = () => {
  router.push('/results')
}

const comparisonData = computed(() => {
  if (!results.value) return []

  return Object.entries(results.value).map(([name, data]: [string, any]) => ({
    name,
    rmse: Math.round(data.RMSE),
    mae: Math.round(data.MAE),
    r2: (data.R2 * 100).toFixed(1),
  }))
})

const bestModel = computed(() => {
  if (!comparisonData.value.length) return null
  return comparisonData.value.reduce((best, current) => (current.rmse < best.rmse ? current : best))
})
</script>

<template>
  <div class="model-train-container">
    <header class="page-header">
      <button class="back-btn" @click="goBack">返回首页</button>
      <h1 class="page-title">模型训练</h1>
      <div class="header-spacer"></div>
    </header>

    <div class="main-content">
      <div class="action-card">
        <div class="card-header">
          <h2>模型训练任务</h2>
          <p class="card-desc">基于清洗后的房源数据训练并评估多个回归模型</p>
        </div>

        <div class="card-body">
          <div class="info-list">
            <div class="info-item">
              <span class="info-label">数据文件</span>
              <span class="info-value">anjuke_data_cleaned.csv</span>
            </div>
            <div class="info-item">
              <span class="info-label">训练算法</span>
              <span class="info-value">线性回归 + 随机森林 + XGBoost</span>
            </div>
            <div class="info-item">
              <span class="info-label">预计耗时</span>
              <span class="info-value">1-3 分钟</span>
            </div>
          </div>

          <button class="start-btn train-btn" :disabled="loading" @click="trainModel">
            <span v-if="!loading">开始训练</span>
            <span v-else class="loading-text">
              <span class="spinner"></span>
              训练中...
            </span>
          </button>

          <button v-if="results" class="view-results-btn" @click="goToResults">查看训练结果</button>
        </div>
      </div>

      <div class="right-panel">
        <div class="log-card">
          <h3 class="log-title">训练日志</h3>
          <div class="log-container">
            <div v-for="(log, index) in logs" :key="index" class="log-line">{{ log }}</div>
          </div>
        </div>

        <div v-if="results" class="results-card">
          <h3 class="results-title">模型评估结果</h3>
          <table class="comparison-table">
            <thead>
              <tr>
                <th>模型</th>
                <th>RMSE 值</th>
                <th>MAE 值</th>
                <th>R2 值</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="model in comparisonData"
                :key="model.name"
                :class="{ best: model.name === bestModel?.name }"
              >
                <td>{{ model.name }}</td>
                <td>{{ model.rmse.toLocaleString() }}</td>
                <td>{{ model.mae.toLocaleString() }}</td>
                <td>{{ model.r2 }}%</td>
              </tr>
            </tbody>
          </table>

          <div v-if="bestModel" class="best-model-badge">最佳模型 {{ bestModel.name }}</div>
        </div>
      </div>
    </div>
  </div>
</template>

<style lang="scss" scoped>
.model-train-container {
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

.main-content {
  max-width: 1200px;
  width: 100%;
  margin: 0 auto;
  display: grid;
  grid-template-columns: 350px 1fr;
  gap: 20px;

  @media (max-width: 968px) {
    grid-template-columns: 1fr;
  }
}

.action-card,
.log-card,
.results-card {
  background: rgba(255, 255, 255, 0.95);
  border-radius: 16px;
  padding: 24px;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.2);
}

.card-header {
  margin-bottom: 20px;

  h2 {
    font-size: 20px;
    color: #333;
    margin: 0 0 8px 0;
  }

  .card-desc {
    font-size: 14px;
    color: #666;
    margin: 0;
  }
}

.info-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-bottom: 20px;
}

.info-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 16px;
  background: #f5f7fa;
  border-radius: 8px;

  .info-label {
    font-size: 13px;
    color: #666;
    font-weight: 500;
  }

  .info-value {
    font-size: 13px;
    color: #67c23a;
    font-weight: 600;
  }
}

.start-btn {
  width: 100%;
  padding: 14px;
  font-size: 16px;
  font-weight: 600;
  color: #fff;
  background: linear-gradient(135deg, #67c23a 0%, #5a9e2a 100%);
  border: none;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.3s;
  margin-bottom: 12px;

  &:hover:not(:disabled) {
    transform: translateY(-2px);
    box-shadow: 0 8px 20px rgba(103, 194, 58, 0.4);
  }

  &:disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }
}

.view-results-btn {
  width: 100%;
  padding: 12px;
  font-size: 14px;
  color: #67c23a;
  background: #f0f9ff;
  border: 2px solid #67c23a;
  border-radius: 10px;
  cursor: pointer;
  transition: all 0.3s;

  &:hover {
    background: #e8f5fe;
  }
}

.loading-text {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
}

.spinner {
  width: 16px;
  height: 16px;
  border: 2px solid rgba(255, 255, 255, 0.3);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.right-panel {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.log-title,
.results-title {
  font-size: 16px;
  color: #333;
  margin: 0 0 16px 0;
}

.log-container {
  height: 250px;
  overflow-y: auto;
  padding: 16px;
  background: #1e1e1e;
  border-radius: 10px;
  font-family: 'Courier New', monospace;
  font-size: 13px;
  line-height: 1.6;
}

.log-line {
  color: #a0a0a0;
  margin-bottom: 4px;

  &:nth-child(1) {
    color: #67c23a;
  }
}

.comparison-table {
  width: 100%;
  border-collapse: collapse;

  th {
    padding: 12px;
    text-align: left;
    background: #f5f7fa;
    color: #666;
    font-size: 13px;
    font-weight: 600;
    border-bottom: 2px solid #ddd;
  }

  td {
    padding: 12px;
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

.best-model-badge {
  margin-top: 16px;
  padding: 12px;
  background: linear-gradient(135deg, #ffd700 0%, #ffed4e 100%);
  border-radius: 10px;
  text-align: center;
  font-size: 14px;
  font-weight: bold;
  color: #fff;
}
</style>
