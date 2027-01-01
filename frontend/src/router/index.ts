import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      name: 'dashboard',
      component: () => import('@/views/DashboardView.vue'),
    },
    {
      path: '/cartridges',
      name: 'cartridges',
      component: () => import('@/views/CartridgeDeckView.vue'),
    },
    {
      path: '/cartridges/share/:code',
      name: 'cartridge-share',
      component: () => import('@/views/CartridgeDeckView.vue'),
    },
    {
      path: '/questions',
      name: 'questions',
      component: () => import('@/views/QuestionListView.vue'),
    },
    {
      path: '/questions/:id',
      name: 'question-detail',
      component: () => import('@/views/QuestionDetailView.vue'),
    },
    {
      path: '/mistakes',
      name: 'mistakes',
      component: () => import('@/views/MistakeStudioView.vue'),
    },
    {
      path: '/mistakes/:id',
      name: 'mistake-detail',
      component: () => import('@/views/MistakeDetailView.vue'),
    },
    {
      path: '/knowledge-tree',
      name: 'knowledge-tree',
      component: () => import('@/views/KnowledgeTreeView.vue'),
    },
    {
      path: '/mindmap',
      name: 'mindmap',
      component: () => import('@/views/MindMapView.vue'),
    },
    {
      path: '/daily-log',
      name: 'daily-log',
      component: () => import('@/views/DailyLogView.vue'),
    },
    {
      path: '/sparks',
      name: 'sparks',
      component: () => import('@/views/SparkBoardView.vue'),
    },
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/LoginView.vue'),
      meta: { requiresAuth: false },
    },
    {
      path: '/:pathMatch(.*)*',
      redirect: '/',
    }
  ],
  scrollBehavior(to, from, savedPosition) {
    if (savedPosition) {
      return savedPosition
    }
    return { top: 0 }
  }
})

// 具备自定义视口位置恢复与状态持久化的路由白名单 (避免全局置顶覆盖组件自身的高级恢复策略)
const SCROLL_RESTORE_ROUTES = new Set<string>(['questions', 'mistakes', 'sparks', 'knowledge-tree'])

// 全局路由导航后置钩子：新页面切换置顶主滚动容器 (真题、错题、灵感与知识图谱由其自身组件按需恢复历史位置)
router.afterEach((to, from) => {
  // 同一页面内仅 query 参数发生变动时，不重置滚动位置，避免展开/收起详情时剧烈跳顶
  if (to.name === from.name) {
    return
  }

  const routeName = typeof to.name === 'string' ? to.name : ''
  if (!SCROLL_RESTORE_ROUTES.has(routeName)) {
    setTimeout(() => {
      const mainEl = document.getElementById('main-scroll-container') || document.querySelector('main')
      if (mainEl) {
        mainEl.scrollTop = 0
      }
    }, 0)
  }
})

// 全局路由导航守卫：密码认证拦截
router.beforeEach(async (to, from, next) => {
  const token = localStorage.getItem('knowledge_auth_token')
  const isLoginPage = to.name === 'login'

  // 如果访问登录页
  if (isLoginPage) {
    if (token) {
      // 已有凭证尝试直接去首页
      return next('/')
    }
    return next()
  }

  // 访问受保护页面，若无 Token，先探测是否允许公共只读预览
  if (!token) {
    const authStore = useAuthStore()
    await authStore.ensureAuthStatus()
    if (authStore.guestPreviewEnabled) {
      return next()
    }
    return next({
      name: 'login',
      query: { redirect: to.fullPath },
    })
  }

  next()
})

export default router
