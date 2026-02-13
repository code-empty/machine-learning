<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import type { UploadFile } from 'element-plus'
import apiClient from '../api'

const router = useRouter()

const loading = ref(false)
const logs = ref<string[]>([])
const result = ref<any>(null)
const selectedFile = ref<File | null>(null)
const uploading = ref(false)
const uploadedFilePath = ref<string | null>(null)

const handleFileChange = (file: UploadFile) => {
  if (file.raw) {
    selectedFile.value = file.raw
  }
}

const uploadFile = async () => {
  if (!selectedFile.value) return

  uploading.value = true
  logs.value = ['开始上传文件...']
  try {
    const response = await apiClient.uploadJsonFile(selectedFile.value)
    uploadedFilePath.value = response.saved_path
    logs.value.push(`✓ 文件上传成功: ${response.filename}`)
    logs.value.push(`保存路径: ${response.saved_path}`)
    ElMessage.success('文件上传成功，可以开始清洗')
  } catch (error: any) {
    logs.value.push(`❌ 上传失败: ${error.detail || error.message || '未知错误'}`)
    ElMessage.error(`上传失败: ${error.detail || error.message || '未知错误'}`)
  } finally {
    uploading.value = false
  }
}

const startClean = async () => {
  loading.value = true
  logs.value = ['开始清洗数据...']

  try {
    // 使用上传的文件路径或默认路径
    const response: any = await apiClient.cleanData(uploadedFilePath.value || undefined)

    if (response.success) {
      logs.value = ['✓ 数据清洗完成！', ...response.output]
      result.value = response

      ElMessage.success({
        message: '数据清洗完成！可以去训练页面了',
        duration: 3000
      })
    } else {
      logs.value.push('❌ 清洗失败')
      ElMessage.error('数据清洗失败')
    }
  } catch (error: any) {
    logs.value.push(`❌ 错误: ${error.detail || error.message}`)
    ElMessage.error('请求失败，请检查后端服务')
  } finally {
    loading.value = false
  }
}

const goBack = () => {
  router.push('/')
}
</script>

<template>
  <div class="data-clean-container">
    <!-- 头部 -->
    <header class="page-header">
      <button class="back-btn" @click="goBack">← 返回</button>
      <h1 class="page-title">数据清洗</h1>
      <div class="header-spacer"></div>
    </header>

    <!-- 主内容 -->
    <div class="main-content">
      <!-- 操作卡片 -->
      <div class="action-card">
        <div class="card-header">
          <h2>清洗原始数据</h2>
          <p class="card-desc">上传 JSON 文件并清洗数据用于训练</p>
        </div>

        <div class="card-body">
          <!-- 文件上传区域 -->
          <div class="upload-section">
            <el-upload
              class="upload-demo"
              drag
              :auto-upload="false"
              :on-change="handleFileChange"
              :limit="1"
              accept=".json"
              :show-file-list="true"
            >
              <el-icon class="el-icon--upload"><upload-filled /></el-icon>
              <div class="el-upload__text">
                拖拽 JSON 文件到此处，或<em>点击上传</em>
              </div>
              <template #tip>
                <div class="el-upload__tip">
                  支持 .json 格式的房源数据文件
                </div>
              </template>
            </el-upload>

            <el-button
              v-if="selectedFile"
              type="primary"
              @click="uploadFile"
              :loading="uploading"
            >
              上传文件
            </el-button>
          </div>

          <button
            class="start-btn"
            :disabled="loading || !uploadedFilePath"
            @click="startClean"
          >
            <span v-if="!loading">{{ uploadedFilePath ? '开始清洗' : '请先上传文件' }}</span>
            <span v-else class="loading-text">
              <span class="spinner"></span>
              清洗中...
            </span>
          </button>
        </div>
      </div>

      <!-- 日志输出 -->
      <div class="log-card">
        <h3 class="log-title">执行日志</h3>
        <div class="log-container" ref="logContainer">
          <div
            v-for="(log, index) in logs"
            :key="index"
            class="log-line"
          >{{ log }}</div>
        </div>
      </div>

      <!-- 结果展示 -->
      <div v-if="result" class="result-card">
        <h3 class="result-title">清洗完成</h3>
        <div class="result-stats">
          <div class="stat-item success">
            <span class="stat-label">状态</span>
            <span class="stat-value">✓ 成功</span>
          </div>
          <div v-if="result.cleaned_file" class="stat-item">
            <span class="stat-label">输出文件</span>
            <span class="stat-value">{{ result.cleaned_file }}</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style lang="scss" scoped>
.data-clean-container {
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

.action-card,
.log-card,
.result-card {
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

.upload-section {
  margin-bottom: 20px;
  padding: 20px;
  background: #f8f9fa;
  border-radius: 10px;

  :deep(.el-upload-dragger) {
    border-radius: 10px;
  }

  .el-button {
    margin-top: 12px;
    width: 100%;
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
    color: #409eff;
    font-weight: 600;
  }
}

.start-btn {
  width: 100%;
  padding: 14px;
  font-size: 16px;
  font-weight: 600;
  color: #fff;
  background: linear-gradient(135deg, #409eff 0%, #36a2eb 100%);
  border: none;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.3s;

  &:hover:not(:disabled) {
    transform: translateY(-2px);
    box-shadow: 0 8px 20px rgba(64, 158, 255, 0.4);
  }

  &:active:not(:disabled) {
    transform: translateY(0);
  }

  &:disabled {
    opacity: 0.6;
    cursor: not-allowed;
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

.log-title {
  font-size: 16px;
  color: #333;
  margin: 0 0 16px 0;
}

.log-container {
  height: 300px;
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

.result-title {
  font-size: 18px;
  color: #333;
  margin: 0 0 16px 0;
}

.result-stats {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.stat-item {
  display: flex;
  justify-content: space-between;
  padding: 12px 16px;
  background: #f5f7fa;
  border-radius: 8px;

  &.success {
    background: #f0f9ff;
    border-left: 4px solid #67c23a;
  }

  .stat-label {
    font-size: 13px;
    color: #666;
  }

  .stat-value {
    font-size: 14px;
    font-weight: 600;
    color: #333;
  }
}
</style>
