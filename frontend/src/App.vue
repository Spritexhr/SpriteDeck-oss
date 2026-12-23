<template>
  <!-- 独立认证全屏布局 (登录页) -->
  <div v-if="isAuthPage" class="h-screen w-screen overflow-hidden">
    <router-view />
  </div>

  <!-- 主系统工作台布局 (含侧边栏、顶部导航与主视图) -->
  <div v-else class="h-screen flex bg-[#F5F5F7] font-sans text-apple-gray-800 overflow-hidden relative selection:bg-apple-blue/15 selection:text-apple-blue">
    <!-- 环境微光弥散底图 (Apple Ambient Radiance) -->
    <div class="absolute -top-32 -left-32 w-96 h-96 bg-blue-400/8 rounded-full blur-3xl pointer-events-none"></div>
    <div class="absolute top-1/3 -right-32 w-96 h-96 bg-purple-400/8 rounded-full blur-3xl pointer-events-none"></div>

    <!-- 侧边栏 (通顶布局，支持阻尼折叠/展开与移动端抽屉) -->
    <AppSidebar 
      :is-open="sidebarOpen" 
      :is-collapsed="sidebarCollapsed"
      @close="sidebarOpen = false" 
    />

    <!-- 移动端侧边栏遮罩 (柔和高斯模糊半透明) -->
    <transition name="scrim">
      <div 
        v-if="sidebarOpen" 
        @click="sidebarOpen = false" 
        class="fixed inset-0 bg-black/25 backdrop-blur-sm z-40 sm:hidden"
      ></div>
    </transition>

    <!-- 右侧工作区主体 (含半透明毛玻璃 Header 与主视图路由) -->
    <div class="flex-1 flex flex-col min-w-0 h-full overflow-hidden relative z-10">
      <!-- 统一精致工作台顶部栏 (Apple Translucent Floating Chrome) -->
      <AppNavbar 
        :is-sidebar-collapsed="sidebarCollapsed"
        @toggle-sidebar="sidebarOpen = !sidebarOpen" 
        @toggle-collapse="toggleSidebarCollapse"
        @open-search="openSearchModal"
      />

      <!-- 主视图路由区域 (带 Apple 弹簧视图过渡与自适应阻尼滚动) -->
      <main id="main-scroll-container" class="flex-1 overflow-y-auto px-4 py-5 sm:px-6 sm:py-6 lg:px-8 space-y-6">
        <router-view v-slot="{ Component }">
          <transition name="apple-view" mode="out-in">
            <component :is="Component" :key="$route.path" />
          </transition>
        </router-view>
      </main>
    </div>

    <!-- 全局跨模块 Spotlight 风格检索模态窗 (⌘K / Ctrl+K) -->
    <transition name="spotlight">
      <div 
        v-if="searchOpen" 
        class="fixed inset-0 z-50 flex items-start justify-center pt-16 sm:pt-24 px-4 bg-black/30 backdrop-blur-md"
        @click.self="searchOpen = false"
      >
        <div class="w-full max-w-2xl glass-modal rounded-2xl shadow-apple-modal border border-white/80 overflow-hidden flex flex-col max-h-[80vh] transition-all">
          <!-- 搜索输入头 -->
          <div class="p-4 border-b border-black/[0.06] flex items-center gap-3 bg-white/70">
            <svg class="w-5 h-5 text-apple-blue shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
            </svg>
            <input
              ref="searchInputRef"
              v-model="searchQuery"
              @input="handleGlobalSearch"
              @keydown.down.prevent="selectNext"
              @keydown.up.prevent="selectPrev"
              @keydown.enter.prevent="selectCurrent"
              type="text"
              placeholder="Spotlight 全库快速检索：题号、题干、考点公式、错因反思、灵感..."
              class="flex-1 bg-transparent text-sm sm:text-base font-semibold text-apple-gray-900 placeholder:text-apple-gray-400 focus:outline-none"
            />
            <button 
              @click="searchOpen = false" 
              class="px-2.5 py-1 text-apple-gray-600 hover:text-apple-gray-900 rounded-md hover:bg-black/[0.05] text-xs font-mono border border-black/[0.08] spring-press"
              title="关闭 (ESC)"
            >
              ESC
            </button>
          </div>

          <!-- 结果展示列表 -->
          <div class="flex-1 overflow-y-auto p-3 space-y-4">
            <div v-if="searchLoading" class="p-8 text-center text-xs sm:text-sm text-apple-gray-500 animate-pulse font-medium">
              正在跨模块全库检索...
            </div>

            <div v-else-if="!searchQuery.trim()" class="p-8 text-center text-xs sm:text-sm text-apple-gray-500">
              输入关键字，即时查找试卷题目、错题、考点笔记与学科笔记
            </div>

            <div v-else-if="isEmptyResults" class="p-8 text-center space-y-3">
              <div class="text-xs sm:text-sm text-apple-gray-500">
                快捷索引未直接命中 “{{ searchQuery }}”，可点击下方通道前往题库进行全库深度检索：
              </div>
              <div class="flex flex-wrap items-center justify-center gap-2 pt-1">
                <button
                  type="button"
                  @click="goToQuestionsSearch(searchQuery)"
                  class="px-3.5 py-1.5 rounded-full bg-apple-blue/10 hover:bg-apple-blue/20 text-apple-blue text-xs font-semibold border border-apple-blue/25 spring-press transition-all cursor-pointer"
                >
                  在试卷库全库搜索 “{{ searchQuery }}” →
                </button>
                <button
                  type="button"
                  @click="goToKnowledgeTreeSearch(searchQuery)"
                  class="px-3.5 py-1.5 rounded-full bg-indigo-500/10 hover:bg-indigo-500/20 text-indigo-700 text-xs font-semibold border border-indigo-500/25 spring-press transition-all cursor-pointer"
                >
                  🗺️ 在考点图谱搜索 “{{ searchQuery }}” →
                </button>
                <button
                  type="button"
                  @click="goToMistakesSearch(searchQuery)"
                  class="px-3.5 py-1.5 rounded-full bg-red-500/10 hover:bg-red-500/20 text-apple-red text-xs font-semibold border border-red-500/25 spring-press transition-all cursor-pointer"
                >
                  📝 在错题工坊搜索 “{{ searchQuery }}” →
                </button>
                <button
                  type="button"
                  @click="goToSparksSearch(searchQuery)"
                  class="px-3.5 py-1.5 rounded-full bg-amber-500/10 hover:bg-amber-500/20 text-apple-orange text-xs font-semibold border border-amber-500/25 spring-press transition-all cursor-pointer"
                >
                  ⚡ 在灵感库搜索 “{{ searchQuery }}” →
                </button>
              </div>
            </div>

            <div v-else class="space-y-4 text-xs sm:text-sm">
              <!-- 1. 真题结果 -->
              <div v-if="searchResults.questions.length" class="space-y-1">
                <div class="flex items-center justify-between text-xs font-semibold text-apple-gray-500 uppercase tracking-wider px-2">
                  <span>试卷题目 ({{ searchResults.questions.length }})</span>
                  <button
                    type="button"
                    @click.stop="goToQuestionsSearch(searchQuery)"
                    class="text-[11px] text-apple-blue hover:text-apple-blue-hover capitalize font-medium flex items-center gap-0.5 spring-press transition-colors cursor-pointer"
                  >
                    <span>在题库中查看全部匹配</span>
                    <span>→</span>
                  </button>
                </div>
                <div 
                  v-for="item in searchResults.questions" 
                  :key="'q-' + item.id"
                  :id="'spotlight-item-' + getFlatIndex('question', item.id)"
                  @click="navigateResult(item.url)"
                  @mouseenter="activeIndex = getFlatIndex('question', item.id)"
                  :class="[
                    activeIndex === getFlatIndex('question', item.id)
                      ? 'bg-black/[0.06] border-black/[0.08]' 
                      : 'hover:bg-black/[0.03] border-transparent',
                    'p-3 rounded-xl border cursor-pointer transition-colors flex items-start justify-between group select-none active:bg-black/[0.08]'
                  ]"
                >
                  <div class="space-y-1 truncate mr-2">
                    <div 
                      class="font-semibold text-sm transition-colors"
                      :class="activeIndex === getFlatIndex('question', item.id) ? 'text-apple-blue' : 'text-apple-gray-900 group-hover:text-apple-blue'"
                    >
                      {{ item.title }}
                    </div>
                    <div class="text-apple-gray-600 truncate text-xs">{{ item.snippet }}</div>
                  </div>
                  <button 
                    type="button"
                    @click.stop="navigateResult(item.url)"
                    class="text-xs text-apple-gray-500 group-hover:text-apple-blue shrink-0 pt-0.5 font-semibold hover:underline"
                  >
                    查看 →
                  </button>
                </div>
              </div>

              <!-- 2. 核心考点结果 -->
              <div v-if="searchResults.knowledge_points.length" class="space-y-1">
                <div class="flex items-center justify-between text-xs font-semibold text-apple-gray-500 uppercase tracking-wider px-2">
                  <span>考点图谱 ({{ searchResults.knowledge_points.length }})</span>
                  <button
                    type="button"
                    @click.stop="goToKnowledgeTreeSearch(searchQuery)"
                    class="text-[11px] text-apple-indigo hover:text-indigo-700 capitalize font-medium flex items-center gap-0.5 spring-press transition-colors cursor-pointer"
                  >
                    <span>在考点图谱中查看全部匹配</span>
                    <span>→</span>
                  </button>
                </div>
                <div 
                  v-for="item in searchResults.knowledge_points" 
                  :key="'kp-' + item.id"
                  :id="'spotlight-item-' + getFlatIndex('knowledge_point', item.id)"
                  @click="navigateResult(item.url)"
                  @mouseenter="activeIndex = getFlatIndex('knowledge_point', item.id)"
                  :class="[
                    activeIndex === getFlatIndex('knowledge_point', item.id)
                      ? 'bg-black/[0.06] border-black/[0.08]' 
                      : 'hover:bg-black/[0.03] border-transparent',
                    'p-3 rounded-xl border cursor-pointer transition-colors flex items-start justify-between group select-none active:bg-black/[0.08]'
                  ]"
                >
                  <div class="space-y-1 truncate mr-2">
                    <div 
                      class="font-semibold text-sm transition-colors"
                      :class="activeIndex === getFlatIndex('knowledge_point', item.id) ? 'text-apple-indigo' : 'text-apple-gray-900 group-hover:text-apple-indigo'"
                    >
                      {{ item.title }}
                    </div>
                    <div class="text-apple-gray-600 truncate text-xs font-mono">{{ item.snippet }}</div>
                  </div>
                  <button 
                    type="button"
                    @click.stop="navigateResult(item.url)"
                    class="text-xs text-apple-gray-500 group-hover:text-apple-indigo shrink-0 pt-0.5 font-semibold hover:underline"
                  >
                    查看 →
                  </button>
                </div>
              </div>

              <!-- 3. 错题反思结果 -->
              <div v-if="searchResults.mistakes.length" class="space-y-1">
                <div class="flex items-center justify-between text-xs font-semibold text-apple-gray-500 uppercase tracking-wider px-2">
                  <span>错题反思 ({{ searchResults.mistakes.length }})</span>
                  <button
                    type="button"
                    @click.stop="goToMistakesSearch(searchQuery)"
                    class="text-[11px] text-apple-red hover:text-red-700 capitalize font-medium flex items-center gap-0.5 spring-press transition-colors cursor-pointer"
                  >
                    <span>在错题本中查看全部匹配</span>
                    <span>→</span>
                  </button>
                </div>
                <div 
                  v-for="item in searchResults.mistakes" 
                  :key="'m-' + item.id"
                  :id="'spotlight-item-' + getFlatIndex('mistake', item.id)"
                  @click="navigateResult(item.url)"
                  @mouseenter="activeIndex = getFlatIndex('mistake', item.id)"
                  :class="[
                    activeIndex === getFlatIndex('mistake', item.id)
                      ? 'bg-black/[0.06] border-black/[0.08]' 
                      : 'hover:bg-black/[0.03] border-transparent',
                    'p-3 rounded-xl border cursor-pointer transition-colors flex items-start justify-between group select-none active:bg-black/[0.08]'
                  ]"
                >
                  <div class="space-y-1 truncate mr-2">
                    <div 
                      class="font-semibold text-sm transition-colors"
                      :class="activeIndex === getFlatIndex('mistake', item.id) ? 'text-apple-red' : 'text-apple-gray-900 group-hover:text-apple-red'"
                    >
                      {{ item.title }}
                    </div>
                    <div class="text-apple-gray-600 truncate text-xs">{{ item.snippet }}</div>
                  </div>
                  <button 
                    type="button"
                    @click.stop="navigateResult(item.url)"
                    class="text-xs text-apple-gray-500 group-hover:text-apple-red shrink-0 pt-0.5 font-semibold hover:underline"
                  >
                    复盘 →
                  </button>
                </div>
              </div>

              <!-- 4. Spark 灵感结果 -->
              <div v-if="searchResults.sparks.length" class="space-y-1">
                <div class="flex items-center justify-between text-xs font-semibold text-apple-gray-500 uppercase tracking-wider px-2">
                  <span>学科灵感 ({{ searchResults.sparks.length }})</span>
                  <button
                    type="button"
                    @click.stop="goToSparksSearch(searchQuery)"
                    class="text-[11px] text-apple-orange hover:text-amber-700 capitalize font-medium flex items-center gap-0.5 spring-press transition-colors cursor-pointer"
                  >
                    <span>在灵感库中查看全部匹配</span>
                    <span>→</span>
                  </button>
                </div>
                <div 
                  v-for="item in searchResults.sparks" 
                  :key="'s-' + item.id"
                  :id="'spotlight-item-' + getFlatIndex('spark', item.id)"
                  @click="navigateResult(item.url)"
                  @mouseenter="activeIndex = getFlatIndex('spark', item.id)"
                  :class="[
                    activeIndex === getFlatIndex('spark', item.id)
                      ? 'bg-black/[0.06] border-black/[0.08]' 
                      : 'hover:bg-black/[0.03] border-transparent',
                    'p-3 rounded-xl border cursor-pointer transition-colors flex items-start justify-between group select-none active:bg-black/[0.08]'
                  ]"
                >
                  <div class="space-y-1 truncate mr-2">
                    <div 
                      class="font-semibold text-sm transition-colors"
                      :class="activeIndex === getFlatIndex('spark', item.id) ? 'text-apple-orange' : 'text-apple-gray-900 group-hover:text-apple-orange'"
                    >
                      {{ item.title }}
                    </div>
                    <div class="text-apple-gray-600 truncate text-xs">{{ item.snippet }}</div>
                  </div>
                  <button 
                    type="button"
                    @click.stop="navigateResult(item.url)"
                    class="text-xs text-apple-gray-500 group-hover:text-apple-orange shrink-0 pt-0.5 font-semibold hover:underline"
                  >
                    查看 →
                  </button>
                </div>
              </div>
            </div>
          </div>

          <!-- 底部快捷提示栏 -->
          <div class="px-4 py-2.5 bg-black/[0.02] border-t border-black/[0.06] flex items-center justify-between text-xs text-apple-gray-500 font-medium">
            <span class="flex items-center gap-1.5">
              <span class="w-1.5 h-1.5 rounded-full bg-apple-green"></span>
              全库秒级索引
            </span>
            <div class="flex items-center gap-4">
              <span>按 <kbd class="font-mono bg-white px-1.5 py-0.5 rounded border border-black/10 text-apple-gray-700">ESC</kbd> 退出</span>
              <span>按 <kbd class="font-mono bg-white px-1.5 py-0.5 rounded border border-black/10 text-apple-gray-700">↵</kbd> 直达</span>
            </div>
          </div>
        </div>
      </div>
    </transition>
  </div>

  <!-- 全局轻反馈 Toast 与 Apple 毛玻璃确认弹窗 -->
  <AppFeedbackHost />
</template>

<script setup lang="ts">
import { ref, reactive, computed, nextTick, watch, onMounted, onUnmounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { api } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { usePomodoroStore } from '@/stores/pomodoro'
import type { GlobalSearchResults } from '@/types'
import AppNavbar from '@/components/layout/AppNavbar.vue'
import AppSidebar from '@/components/layout/AppSidebar.vue'
import AppFeedbackHost from '@/components/common/AppFeedbackHost.vue'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const pomodoroStore = usePomodoroStore()
const isAuthPage = computed(() => route.name === 'login')
const sidebarOpen = ref(false)
const sidebarCollapsed = ref(localStorage.getItem('sidebar_collapsed') === 'true')
const searchOpen = ref(false)
const searchQuery = ref('')
const searchLoading = ref(false)
const searchInputRef = ref<HTMLInputElement | null>(null)

function toggleSidebarCollapse() {
  sidebarCollapsed.value = !sidebarCollapsed.value
  localStorage.setItem('sidebar_collapsed', String(sidebarCollapsed.value))
}

function openSearchModal() {
  searchOpen.value = true
  activeIndex.value = 0
  nextTick(() => {
    searchInputRef.value?.focus()
  })
}

let searchTimer: any = null

const searchResults = reactive<GlobalSearchResults>({
  questions: [],
  mistakes: [],
  knowledge_points: [],
  sparks: [],
})

interface FlatSearchResult {
  key: string
  type: 'question' | 'knowledge_point' | 'mistake' | 'spark'
  id: number
  title: string
  snippet: string
  url: string
}

const flatResults = computed<FlatSearchResult[]>(() => {
  const list: FlatSearchResult[] = []
  for (const q of searchResults.questions) {
    list.push({ key: 'q-' + q.id, type: 'question', id: q.id, title: q.title, snippet: q.snippet, url: q.url })
  }
  for (const kp of searchResults.knowledge_points) {
    list.push({ key: 'kp-' + kp.id, type: 'knowledge_point', id: kp.id, title: kp.title, snippet: kp.snippet, url: kp.url })
  }
  for (const m of searchResults.mistakes) {
    list.push({ key: 'm-' + m.id, type: 'mistake', id: m.id, title: m.title, snippet: m.snippet, url: m.url })
  }
  for (const s of searchResults.sparks) {
    list.push({ key: 's-' + s.id, type: 'spark', id: s.id, title: s.title, snippet: s.snippet, url: s.url })
  }
  return list
})

const activeIndex = ref(0)

function getFlatIndex(type: string, id: number): number {
  return flatResults.value.findIndex(item => item.type === type && item.id === id)
}

function selectNext() {
  if (flatResults.value.length === 0) return
  activeIndex.value = (activeIndex.value + 1) % flatResults.value.length
  scrollToActive()
}

function selectPrev() {
  if (flatResults.value.length === 0) return
  activeIndex.value = (activeIndex.value - 1 + flatResults.value.length) % flatResults.value.length
  scrollToActive()
}

function scrollToActive() {
  nextTick(() => {
    const el = document.getElementById(`spotlight-item-${activeIndex.value}`)
    if (el) {
      el.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
    }
  })
}

const isEmptyResults = computed(() => {
  return (
    !searchResults.questions.length &&
    !searchResults.mistakes.length &&
    !searchResults.knowledge_points.length &&
    !searchResults.sparks.length
  )
})

async function executeSearch(queryText: string) {
  const q = queryText.trim()
  if (!q) {
    searchResults.questions = []
    searchResults.mistakes = []
    searchResults.knowledge_points = []
    searchResults.sparks = []
    activeIndex.value = 0
    return
  }

  try {
    searchLoading.value = true
    const res = await api.globalSearch(q)
    searchResults.questions = res.questions || []
    searchResults.mistakes = res.mistakes || []
    searchResults.knowledge_points = res.knowledge_points || []
    searchResults.sparks = res.sparks || []
    activeIndex.value = 0
  } catch (e) {
    console.error('Global search error:', e)
  } finally {
    searchLoading.value = false
  }
}

function handleGlobalSearch() {
  clearTimeout(searchTimer)
  const q = searchQuery.value.trim()
  if (!q) {
    searchResults.questions = []
    searchResults.mistakes = []
    searchResults.knowledge_points = []
    searchResults.sparks = []
    activeIndex.value = 0
    return
  }

  searchLoading.value = true
  searchTimer = setTimeout(() => {
    executeSearch(q)
  }, 220)
}

async function selectCurrent() {
  const q = searchQuery.value.trim()
  if (!q) return

  // 若仍有防抖计时器未触发，立即取消并立刻执行一次搜索
  if (searchTimer) {
    clearTimeout(searchTimer)
    searchTimer = null
    await executeSearch(q)
  }

  if (flatResults.value.length > 0) {
    const idx = Math.min(Math.max(0, activeIndex.value), flatResults.value.length - 1)
    const item = flatResults.value[idx]
    if (item) {
      navigateResult(item.url)
      return
    }
  }

  // 兜底直接带搜索词跳转到真题库进行全库深度检索
  goToQuestionsSearch(q)
}

function goToQuestionsSearch(queryStr?: string) {
  const q = (queryStr || searchQuery.value).trim()
  searchOpen.value = false
  if (q) {
    router.push({ path: '/questions', query: { search: q } }).catch(() => {})
  } else {
    router.push('/questions').catch(() => {})
  }
}

function goToMistakesSearch(queryStr?: string) {
  const q = (queryStr || searchQuery.value).trim()
  searchOpen.value = false
  if (q) {
    router.push({ path: '/mistakes', query: { search: q, tab: 'all' } }).catch(() => {})
  } else {
    router.push('/mistakes').catch(() => {})
  }
}

function goToSparksSearch(queryStr?: string) {
  const q = (queryStr || searchQuery.value).trim()
  searchOpen.value = false
  if (q) {
    router.push({ path: '/sparks', query: { search: q } }).catch(() => {})
  } else {
    router.push('/sparks').catch(() => {})
  }
}

function goToKnowledgeTreeSearch(queryStr?: string) {
  const q = (queryStr || searchQuery.value).trim()
  searchOpen.value = false
  if (q) {
    router.push({ path: '/knowledge-tree', query: { q } }).catch(() => {})
  } else {
    router.push('/knowledge-tree').catch(() => {})
  }
}

function navigateResult(url: string) {
  if (!url) return
  searchOpen.value = false

  // 规整错题链接：旧版为 /mistakes?mistake_id=x，直接转为标准 /mistakes/x 详情页
  let targetUrl = url
  if (targetUrl.startsWith('/mistakes?mistake_id=')) {
    const id = targetUrl.split('mistake_id=')[1]
    if (id) targetUrl = `/mistakes/${id}`
  }

  if (router.currentRoute.value.fullPath === targetUrl) {
    return
  }
  router.push(targetUrl).catch(err => {
    console.warn('Navigation error:', err)
  })
}

function handleKeydown(e: KeyboardEvent) {
  // ⌘K 或 Ctrl+K 快捷唤醒 Spotlight
  if ((e.metaKey || e.ctrlKey) && (e.key === 'k' || e.key === 'K')) {
    e.preventDefault()
    if (searchOpen.value) {
      searchOpen.value = false
    } else {
      openSearchModal()
    }
  } else if ((e.metaKey || e.ctrlKey) && (e.key === 'b' || e.key === 'B')) {
    e.preventDefault()
    toggleSidebarCollapse()
  } else if (e.key === 'Escape' && searchOpen.value) {
    searchOpen.value = false
  }
}

watch(
  () => authStore.isAuthenticated,
  (authed) => {
    if (authed) {
      void pomodoroStore.syncAndRefresh()
    }
  },
  { immediate: true }
)

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
  authStore.ensureAuthStatus()
  pomodoroStore.init()
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeydown)
  pomodoroStore.dispose()
})
</script>

<style>
/* Apple 视图切换阻尼动画 (Damping 1.0, Response 0.35s) */
.apple-view-enter-active,
.apple-view-leave-active {
  transition: opacity 0.24s cubic-bezier(0.16, 1, 0.3, 1), transform 0.24s cubic-bezier(0.16, 1, 0.3, 1);
  will-change: opacity, transform;
}
.apple-view-enter-from {
  opacity: 0;
  transform: translateY(6px) scale(0.995);
}
.apple-view-leave-to {
  opacity: 0;
  transform: translateY(-4px) scale(0.995);
}

/* Spotlight 模态框弹簧动画 */
.spotlight-enter-active {
  transition: opacity 0.2s cubic-bezier(0.16, 1, 0.3, 1);
}
.spotlight-enter-active > div {
  transition: transform 0.28s cubic-bezier(0.34, 1.35, 0.64, 1), opacity 0.2s ease;
}
.spotlight-leave-active {
  transition: opacity 0.16s ease;
}
.spotlight-leave-active > div {
  transition: transform 0.16s cubic-bezier(0.25, 1, 0.5, 1), opacity 0.16s ease;
}
.spotlight-enter-from {
  opacity: 0;
}
.spotlight-enter-from > div {
  opacity: 0;
  transform: scale(0.96) translateY(-16px);
}
.spotlight-leave-to {
  opacity: 0;
}
.spotlight-leave-to > div {
  opacity: 0;
  transform: scale(0.97) translateY(-8px);
}

/* 遮罩渐变 */
.scrim-enter-active,
.scrim-leave-active {
  transition: opacity 0.2s ease;
}
.scrim-enter-from,
.scrim-leave-to {
  opacity: 0;
}
</style>
