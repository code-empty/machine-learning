<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import apiClient, { type ModelsResponse, type ModelInfo } from '../api'

const router = useRouter()

const models = ref<ModelInfo[]>([])
const modelsLoading = ref(false)
const modelVersion = ref<string | null>(null)

const formData = ref({
  area: '',
  direction: '南',
  rooms: '',
  build_year: '',
  model_id: undefined as string | undefined,
})

const loading = ref(false)
const prediction = ref<any>(null)

const directionOptions = [
  { label: '东', value: '东' },
  { label: '南', value: '南' },
  { label: '西', value: '西' },
  { label: '北', value: '北' },
  { label: '东南', value: '东南' },
  { label: '西南', value: '西南' },
  { label: '东北', value: '东北' },
  { label: '西北', value: '西北' },
]

const applyModelsResponse = (response: ModelsResponse) => {
  models.value = response.models || []
  modelVersion.value = response.model_version || null

  if (response.best_model) {
    formData.value.model_id = response.best_model
  } else if (models.value.length > 0) {
    const firstModel = models.value[0]
    formData.value.model_id = firstModel ? firstModel.model_id : undefined
  } else {
    formData.value.model_id = undefined
  }
}

const loadModels = async () => {
  modelsLoading.value = true
  try {
    const response = await apiClient.getModels()

    if (response.available && response.models?.length) {
      applyModelsResponse(response)
      return
    }

    await apiClient.reloadModels()
    const retry = await apiClient.getModels()

    if (retry.available && retry.models?.length) {
      applyModelsResponse(retry)
      ElMessage.success('已加载最新模型')
    } else {
      models.value = []
      formData.value.model_id = undefined
      modelVersion.value = retry.model_version || null
      ElMessage.warning('暂无可用模型，请先训练模型')
    }
  } catch (error: any) {
    models.value = []
    formData.value.model_id = undefined
    console.error('加载模型列表失败:', error)
    ElMessage.warning('加载模型列表失败，请检查后端服务')
  } finally {
    modelsLoading.value = false
  }
}

onMounted(() => {
  loadModels()
})

const isValid = computed(() => {
  const area = parseFloat(String(formData.value.area))
  const rooms = parseInt(String(formData.value.rooms), 10)
  const year = parseInt(String(formData.value.build_year), 10)

  return (
    formData.value.area !== '' &&
    formData.value.rooms !== '' &&
    formData.value.build_year !== '' &&
    !isNaN(area) &&
    area > 0 &&
    area <= 500 &&
    !isNaN(rooms) &&
    rooms >= 1 &&
    rooms <= 10 &&
    !isNaN(year) &&
    year >= 1990 &&
    year <= 2030
  )
})

const hasModelReady = computed(() => models.value.length > 0 && !!formData.value.model_id)
const canPredict = computed(() => isValid.value && hasModelReady.value)

const predictPrice = async () => {
  if (!hasModelReady.value) {
    ElMessage.warning('暂无可用模型，请先训练并加载最新模型')
    return
  }

  if (!isValid.value) {
    ElMessage.warning('请填写正确的房屋信息')
    return
  }

  loading.value = true
  prediction.value = null

  try {
    const response: any = await apiClient.predictPrice({
      area: parseFloat(String(formData.value.area)),
      direction: formData.value.direction,
      rooms: parseInt(String(formData.value.rooms), 10),
      build_year: parseInt(String(formData.value.build_year), 10),
      model_id: formData.value.model_id,
    })

    if (response.success) {
      prediction.value = {
        ...response.prediction,
        model_used: response.model_used,
        model_name: response.model_name,
      }
      ElMessage.success('预测完成')
    }
  } catch (error: any) {
    ElMessage.error(`预测失败: ${error?.detail || error?.message || '未知错误'}`)
  } finally {
    loading.value = false
  }
}

const resetForm = () => {
  formData.value = {
    area: '',
    direction: '南',
    rooms: '',
    build_year: '',
    model_id: formData.value.model_id,
  }
  prediction.value = null
}

const goBack = () => {
  router.push('/')
}

const priceColor = computed(() => {
  if (!prediction.value) return '#333'
  const price = prediction.value.unit_price
  if (price < 10000) return '#67c23a'
  if (price < 15000) return '#e6a23c'
  return '#f56c6c'
})

const modelLabel = computed(() => {
  const model = models.value.find((m) => m.model_id === formData.value.model_id)
  if (!model) return ''
  const timestamp = model.timestamp ? ` | ${model.timestamp}` : ''
  return `${model.name} (RMSE: ${Number(model.rmse || 0).toFixed(0)})${timestamp}`
})
</script>

<template>
  <div class="predict-container">
    <header class="page-header">
      <button class="back-btn" @click="goBack">返回首页</button>
      <h1 class="page-title">房价预测</h1>
      <div class="header-spacer"></div>
    </header>

    <div class="main-content">
      <div class="form-card">
        <h2 class="form-title">输入房屋信息</h2>

        <div class="form-group">
          <label class="form-label">预测模型</label>
          <div v-if="modelsLoading" class="model-loading">模型加载中...</div>
          <div v-else-if="models.length > 0" class="model-select-wrapper">
            <el-select v-model="formData.model_id" class="model-select" placeholder="请选择模型">
              <el-option
                v-for="model in models"
                :key="model.model_id"
                :label="`${model.name} (${model.version_tag || 'latest'}, RMSE: ${model.rmse?.toFixed(0)}, R2: ${model.r2?.toFixed(3)})`"
                :value="model.model_id"
              />
            </el-select>
            <span v-if="formData.model_id" class="model-badge"> 当前模型: {{ modelLabel }} </span>
          </div>
          <div v-else class="model-loading">暂无可用模型，请先训练</div>
        </div>

        <div class="form-group">
          <label class="form-label">房屋面积 (㎡)</label>
          <el-input
            v-model.number="formData.area"
            type="number"
            class="form-input"
            placeholder="例如 89"
            :min="20"
            :max="500"
            :step="0.1"
          />
        </div>

        <div class="form-group">
          <label class="form-label">朝向</label>
          <div class="direction-options">
            <button
              v-for="dir in directionOptions"
              :key="dir.value"
              class="direction-btn"
              :class="{ active: formData.direction === dir.value }"
              @click="formData.direction = dir.value"
            >
              {{ dir.label }}
            </button>
          </div>
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">居室</label>
            <el-input
              v-model.number="formData.rooms"
              type="number"
              class="form-input"
              placeholder="例如 3"
              :min="1"
              :max="10"
            />
          </div>

          <div class="form-group">
            <label class="form-label">建成年份</label>
            <el-input
              v-model.number="formData.build_year"
              type="number"
              class="form-input"
              placeholder="例如 2020"
              :min="1990"
              :max="2030"
            />
          </div>
        </div>

        <div class="form-actions">
          <button class="predict-btn" :disabled="!canPredict || loading" @click="predictPrice">
            <span v-if="!loading">开始预测</span>
            <span v-else>预测中...</span>
          </button>

          <button class="reset-btn" :disabled="loading" @click="resetForm">重置</button>
        </div>
      </div>

      <div v-if="prediction" class="result-card">
        <h2 class="result-title">预测结果</h2>

        <div class="result-main" :style="{ '--price-color': priceColor }">
          <div class="price-large">
            <span class="price-value">{{ prediction.unit_price.toLocaleString() }}</span>
            <span class="price-unit">元/㎡</span>
          </div>

          <div class="price-divider">×</div>

          <div class="price-total">
            <span class="price-label">预估总价</span>
            <span class="price-value">{{ prediction.total_price }}</span>
            <span class="price-unit">万</span>
          </div>
        </div>

        <div class="result-details">
          <div class="detail-item">
            <span class="detail-label">面积</span>
            <span class="detail-value">{{ formData.area }} ㎡</span>
          </div>
          <div class="detail-item">
            <span class="detail-label">朝向</span>
            <span class="detail-value">{{ formData.direction }}</span>
          </div>
          <div class="detail-item">
            <span class="detail-label">居室</span>
            <span class="detail-value">{{ formData.rooms }} 室</span>
          </div>
          <div class="detail-item">
            <span class="detail-label">建成年份</span>
            <span class="detail-value">{{ formData.build_year }} 年</span>
          </div>
          <div class="detail-item" v-if="models.length > 0">
            <span class="detail-label">使用模型</span>
            <span class="detail-value model-name">{{
              prediction.model_name || prediction.model_used || formData.model_id
            }}</span>
          </div>
        </div>

        <div class="result-note">
          结果仅供参考，实际成交价格会受楼层、装修、地段与市场波动等因素影响。
        </div>
      </div>
    </div>
  </div>
</template>

<style lang="scss" scoped>
.predict-container {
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
  max-width: 1000px;
  width: 100%;
  margin: 0 auto;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;

  @media (max-width: 768px) {
    grid-template-columns: 1fr;
  }
}

.form-card,
.result-card {
  background: rgba(255, 255, 255, 0.95);
  border-radius: 16px;
  padding: 24px;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.2);
}

.form-title {
  font-size: 20px;
  color: #333;
  margin: 0 0 24px 0;
}

.form-group {
  margin-bottom: 20px;

  .form-label {
    display: block;
    font-size: 14px;
    color: #333;
    font-weight: 600;
    margin-bottom: 8px;
  }

  .form-input {
    width: 100%;

    // Element Plus 样式覆盖
    :deep(.el-input__wrapper) {
      border-radius: 10px;
      box-shadow: 0 0 0 2px #e0e0e0 inset;
      transition: all 0.3s;
      padding: 8px 16px;

      &:hover {
        box-shadow: 0 0 0 2px #c0c4cc inset;
      }
    }

    :deep(.el-input__wrapper.is-focus) {
      box-shadow: 0 0 0 2px #409eff inset;
    }

    :deep(.el-input__inner) {
      font-size: 15px;
    }

    :deep(.el-input__inner::placeholder) {
      color: #aaa;
    }
  }
}
.model-select-wrapper {
  display: flex;
  align-items: center;
  gap: 12px;

  .model-select {
    flex: 1;

    // Element Plus 样式覆盖
    :deep(.el-input__wrapper) {
      border-radius: 10px;
      box-shadow: 0 0 0 2px #e0e0e0 inset;
      transition: all 0.3s;

      &:hover {
        box-shadow: 0 0 0 2px #c0c4cc inset;
      }
    }

    :deep(.el-input__wrapper.is-focus) {
      box-shadow: 0 0 0 2px #409eff inset;
    }
  }

  .model-badge {
    padding: 6px 12px;
    background: #409eff;
    color: #fff;
    border-radius: 6px;
    font-size: 13px;
    white-space: nowrap;
  }
}

.model-loading {
  color: #666;
  font-size: 14px;
}

.direction-options {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.direction-btn {
  padding: 8px 16px;
  font-size: 14px;
  background: #f5f7fa;
  border: 2px solid #e0e0e0;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.3s;
  color: #666;

  &:hover {
    background: #eee;
  }

  &.active {
    background: #409eff;
    border-color: #409eff;
    color: #fff;
  }
}

.form-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;

  @media (max-width: 500px) {
    grid-template-columns: 1fr;
  }
}

.form-actions {
  display: flex;
  gap: 12px;
  margin-top: 24px;
}

.predict-btn,
.reset-btn {
  flex: 1;
  padding: 14px;
  font-size: 16px;
  font-weight: 600;
  border: none;
  border-radius: 10px;
  cursor: pointer;
  transition: all 0.3s;
}

.predict-btn {
  background: linear-gradient(135deg, #e6a23c 0%, #d4338a 100%);
  color: #fff;

  &:hover:not(:disabled) {
    transform: translateY(-2px);
    box-shadow: 0 8px 20px rgba(230, 162, 60, 0.4);
  }

  &:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
}

.reset-btn {
  background: #f5f7fa;
  color: #666;

  &:hover:not(:disabled) {
    background: #eee;
  }
}

.result-title {
  font-size: 20px;
  color: #333;
  margin: 0 0 24px 0;
}

.result-main {
  padding: 24px;
  background: linear-gradient(135deg, #f8f9fa 0%, #f0f9ff 100%);
  border-radius: 12px;
  margin-bottom: 20px;
}

.price-large {
  text-align: center;
  margin-bottom: 16px;

  .price-value {
    font-size: 42px;
    font-weight: bold;
    color: var(--price-color);
  }

  .price-unit {
    font-size: 18px;
    color: #666;
    margin-left: 8px;
  }
}

.price-divider {
  text-align: center;
  font-size: 24px;
  color: #ccc;
  margin-bottom: 16px;
}

.price-total {
  text-align: center;

  .price-label {
    font-size: 14px;
    color: #666;
    display: block;
    margin-bottom: 8px;
  }

  .price-value {
    font-size: 36px;
    font-weight: bold;
    color: var(--price-color);
  }

  .price-unit {
    font-size: 16px;
    color: #666;
    margin-left: 4px;
  }
}

.result-details {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;
  margin-bottom: 16px;

  .detail-item {
    display: flex;
    justify-content: space-between;
    padding: 10px 14px;
    background: #f5f7fa;
    border-radius: 8px;

    .detail-label {
      font-size: 13px;
      color: #666;
    }

    .detail-value {
      font-size: 14px;
      font-weight: 600;
      color: #333;

      &.model-name {
        color: #e6a23c;
      }
    }
  }
}

.result-note {
  padding: 12px;
  background: #fff9e6;
  border-radius: 8px;
  font-size: 13px;
  color: #e6a23c;
  line-height: 1.5;
}
</style>
