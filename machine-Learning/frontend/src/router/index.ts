import { createRouter, createWebHistory } from 'vue-router'
import Home from '../views/Home.vue'
import DataClean from '../views/DataClean.vue'
import ModelTrain from '../views/ModelTrain.vue'
import Predict from '../views/Predict.vue'
import Results from '../views/Results.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      name: 'home',
      component: Home
    },
    {
      path: '/data-clean',
      name: 'data-clean',
      component: DataClean
    },
    {
      path: '/model-train',
      name: 'model-train',
      component: ModelTrain
    },
    {
      path: '/predict',
      name: 'predict',
      component: Predict
    },
    {
      path: '/results',
      name: 'results',
      component: Results
    }
  ]
})

export default router
