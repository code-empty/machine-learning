import axios from 'axios'

const API_BASE_URL = 'http://localhost:8000'

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
  headers: {
    'Content-Type': 'application/json',
  },
})

api.interceptors.response.use(
  (response) => response.data,
  (error) => {
    console.error('API Error:', error)
    return Promise.reject(error.response?.data || error.message)
  },
)

export interface TrainResponse {
  success: boolean
  message: string
  output: string[]
  model_results: Record<string, any>
  reload_success: boolean
  reload_message: string
  reloaded_models: string[]
  reloaded_model_versions?: ModelInfo[]
  model_version: string | null
  loaded_count: number
  total_versions?: number
}

export interface ModelInfo {
  model_id: string
  name: string
  timestamp?: string | null
  version_tag?: string | null
  is_latest?: boolean
  loaded?: boolean
  rmse: number | null
  mae: number | null
  r2: number | null
}

export interface ModelsResponse {
  available: boolean
  message?: string
  models: ModelInfo[]
  best_model: string | null
  best_model_name?: string | null
  latest_model_ids?: Record<string, string>
  model_version: string | null
  loaded_count: number
  total_versions?: number
}

export interface ReloadModelsResponse {
  success: boolean
  message: string
  models: string[]
  model_versions?: ModelInfo[]
  latest_model_ids?: Record<string, string>
  model_version: string | null
  loaded_count: number
  total_versions?: number
}

export interface PredictParams {
  area: number
  direction: string
  rooms: number
  build_year: number
  model_id?: string
  model_name?: string
}

export interface UploadResponse {
  success: boolean
  filename: string
  saved_path: string
}

export interface CleanResponse {
  success: boolean
  message: string
  output: string[]
  cleaned_file: string | null
}

export const apiClient = {
  async health() {
    return api.get('/api/health')
  },

  async uploadJsonFile(file: File): Promise<UploadResponse> {
    const formData = new FormData()
    formData.append('file', file)

    return api.post('/api/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },

  async cleanData(filepath?: string): Promise<CleanResponse> {
    if (filepath) {
      return api.post('/api/clean', null, { params: { filepath } })
    }
    return api.post('/api/clean')
  },

  async trainModel(): Promise<TrainResponse> {
    return api.post('/api/train')
  },

  async getModels(): Promise<ModelsResponse> {
    return api.get('/api/models')
  },

  async reloadModels(): Promise<ReloadModelsResponse> {
    return api.post('/api/reload-models')
  },

  async predictPrice(params: PredictParams) {
    return api.post('/api/predict', params)
  },

  async getResults() {
    return api.get('/api/results')
  },

  getResultImage(filename: string) {
    return `${API_BASE_URL}/api/results/image/${filename}`
  },
}

export default apiClient
