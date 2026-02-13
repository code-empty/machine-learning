<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import apiClient from '../api'
import { House, DataAnalysis } from '@element-plus/icons-vue'

const router = useRouter()

// 功能卡片数据
const featureCards = ref([
  {
    title: '数据清洗',
    description: '清洗原始JSON数据，提取特征，输出可用CSV',
    icon: House,
    route: '/data-clean',
    color: '#409EFF'
  },
  {
    title: '模型训练',
    description: '训练机器学习模型，生成评估报告和图表',
    icon: DataAnalysis,
    route: '/model-train',
    color: '#67C23A'
  },
  {
    title: '房价预测',
    description: '输入房屋信息，AI预测价格',
    icon: '🏠',
    route: '/predict',
    color: '#E6A23C'
  },
  {
    title: '结果展示',
    description: '查看训练结果、图表和模型评估',
    icon: '📊',
    route: '/results',
    color: '#F56C6C'
  }
])

// 系统状态
const systemStatus = ref({
  api: 'checking',
  backend: 'unknown'
})

// 检查后端状态
onMounted(async () => {
  try {
    const result = await apiClient.health()
    systemStatus.value = {
      api: 'online',
      backend: result.backend || 'python'
    }
  } catch {
    systemStatus.value = {
      api: 'offline',
      backend: 'unknown'
    }
  }
})

const navigateTo = (route: string) => {
  router.push(route)
}
</script>

<template>
  <div class="home-container">
    <!-- 头部 -->
    <header class="header">
      <h1 class="title">安居客房价预测系统</h1>
      <p class="subtitle">Machine Learning House Price Prediction</p>
    </header>

    <!-- 状态栏 -->
    <div class="status-bar" :class="{ offline: systemStatus.api === 'offline' }">
      <div class="status-indicator" :class="systemStatus.api"></div>
      <span class="status-text">
        {{ systemStatus.api === 'online' ? '后端服务正常' : '后端服务离线' }}
        ({{ systemStatus.backend }})
      </span>
    </div>

    <!-- 功能卡片网格 -->
    <div class="cards-grid">
      <div
        v-for="card in featureCards"
        :key="card.route"
        class="feature-card"
        :style="{ '--card-color': card.color }"
        @click="navigateTo(card.route)"
      >
        <div class="card-icon">
          <component v-if="typeof card.icon === 'object'" :is="card.icon" :size="48" />
          <span v-else class="emoji-icon">{{ card.icon }}</span>
        </div>
        <h2 class="card-title">{{ card.title }}</h2>
        <p class="card-description">{{ card.description }}</p>
        <div class="card-arrow">→</div>
      </div>
    </div>

    <!-- 底部信息 -->
    <footer class="footer">
      <p>基于 Vue3 + FastAPI + Python机器学习</p>
      <p>数据来源：安居客重庆南岸区二手房</p>
    </footer>
  </div>
</template>

<style lang="scss" scoped>
.home-container {
  min-height: 100vh;
  padding: 40px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  display: flex;
  flex-direction: column;
  align-items: center;
}

.header {
  text-align: center;
  margin-bottom: 40px;

  .title {
    font-size: 48px;
    font-weight: bold;
    color: #ffffff;
    margin: 0 0 10px 0;
    text-shadow: 0 4px 20px rgba(0, 0, 0, 0.3);
  }

  .subtitle {
    font-size: 18px;
    color: rgba(255, 255, 255, 0.8);
    margin: 0;
  }
}

.status-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 24px;
  background: rgba(255, 255, 255, 0.15);
  border-radius: 30px;
  margin-bottom: 40px;
  backdrop-filter: blur(10px);
  border: 2px solid rgba(255, 255, 255, 0.2);

  &.offline {
    background: rgba(255, 100, 100, 0.2);
    border-color: rgba(255, 100, 100, 0.3);
  }

  .status-indicator {
    width: 12px;
    height: 12px;
    border-radius: 50%;

    &.online {
      background: #67c23a;
      box-shadow: 0 0 10px #67c23a;
    }

    &.offline {
      background: #f56c6c;
      box-shadow: 0 0 10px #f56c6c;
    }

    &.checking {
      background: #e6a23c;
      animation: pulse 1s infinite;
    }
  }

  .status-text {
    color: #ffffff;
    font-size: 14px;
    font-weight: 500;
  }
}

@keyframes pulse {
  0%, 100% {
    opacity: 1;
  }
  50% {
    opacity: 0.5;
  }
}

.cards-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 24px;
  width: 100%;
  max-width: 1200px;
  margin-bottom: 60px;
}

.feature-card {
  position: relative;
  padding: 32px;
  background: rgba(255, 255, 255, 0.95);
  border-radius: 20px;
  cursor: pointer;
  transition: all 0.3s ease;
  overflow: hidden;

  &:hover {
    transform: translateY(-8px);
    box-shadow: 0 20px 40px var(--card-color);

    .card-arrow {
      opacity: 1;
      transform: translateX(8px);
    }
  }

  &:active {
    transform: translateY(-4px) scale(0.98);
  }
}

.card-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 80px;
  height: 80px;
  margin: 0 auto 20px;
  background: var(--card-color);
  border-radius: 20px;
  color: #ffffff;

  .emoji-icon {
    font-size: 40px;
  }
}

.card-title {
  font-size: 22px;
  font-weight: bold;
  color: #333;
  margin: 0 0 12px 0;
  text-align: center;
}

.card-description {
  font-size: 14px;
  color: #666;
  line-height: 1.6;
  text-align: center;
  margin: 0;
  min-height: 48px;
}

.card-arrow {
  position: absolute;
  bottom: 20px;
  right: 20px;
  font-size: 24px;
  color: var(--card-color);
  opacity: 0;
  transition: all 0.3s ease;
}

.footer {
  text-align: center;
  color: rgba(255, 255, 255, 0.7);

  p {
    margin: 4px 0;
    font-size: 14px;
  }
}
</style>
