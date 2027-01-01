<template>
  <!-- 独立认证全屏布局 (登录页) -->
  <div v-if="isAuthPage" class="min-h-screen w-full overflow-y-auto">
    <router-view />
  </div>

  <!-- 主系统工作台布局 (Claude 暖纸无顶栏壳层) -->
  <div v-else class="h-screen flex bg-surface-canvas dark:bg-dark-surface-canvas font-sans text-ink-primary dark:text-dark-ink-primary overflow-hidden relative selection:bg-accent/20 selection:text-ink-primary dark:selection:bg-accent-dark/30 dark:selection:text-dark-ink-primary">
    <!-- 侧边栏 (通顶布局，支持折叠与移动端抽屉) -->
    <AppSidebar
      :is-open="sidebarOpen"
      :is-collapsed="sidebarCollapsed"
      @close="sidebarOpen = false"
      @toggle-collapse="toggleSidebarCollapse"
      @open-search="openSearchModal"
      @open-mcp="openMcpModal"
    />

    <!-- 移动端侧边栏遮罩 -->
    <transition name="scrim">
      <div
        v-if="sidebarOpen"
        @click="sidebarOpen = false"
        class="fixed inset-0 bg-ink-primary/25 dark:bg-black/45 z-40 sm:hidden"
      ></div>
    </transition>

    <!-- 右侧工作区主体 -->
    <div class="flex-1 flex flex-col min-w-0 h-full overflow-hidden">
      <!-- 轻量化无底边框上下文条 -->
      <AppNavbar
        :is-sidebar-collapsed="sidebarCollapsed"
        @toggle-sidebar="sidebarOpen = !sidebarOpen"
        @toggle-collapse="toggleSidebarCollapse"
        @open-search="openSearchModal"
      />

      <!-- 公共只读预览模式顶部提示条 -->
      <div
        v-if="authStore.isGuestPreview"
        role="status"
        class="shrink-0 mx-4 sm:mx-6 lg:mx-10 mt-3 px-3.5 py-2 rounded-lg bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle border-l-2 border-l-accent dark:border-l-accent-dark flex flex-wrap items-center justify-between gap-2 text-xs"
      >
        <span class="text-ink-secondary dark:text-dark-ink-secondary">
          当前为公共只读预览模式 · 可自由体验题库、导图与示范卡带，登录后保存个人进度
        </span>
        <div class="flex items-center gap-2 shrink-0">
          <router-link
            v-if="authStore.registrationEnabled"
            :to="buildAuthLocation('register', route.fullPath)"
            class="h-7 px-2.5 rounded-md bg-ink-primary hover:bg-btn-primary-hover dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover text-surface-canvas dark:text-dark-surface-sidebar font-medium inline-flex items-center transition-colors whitespace-nowrap"
          >
            {{ authStore.registrationRequiresInvite ? '邀请码注册' : '立即注册' }}
          </router-link>
          <router-link
            :to="buildAuthLocation('login', route.fullPath)"
            class="h-7 px-2.5 rounded-md border border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-ink-primary dark:text-dark-ink-primary font-medium inline-flex items-center transition-colors whitespace-nowrap"
          >
            登录
          </router-link>
        </div>
      </div>

      <!-- 主视图路由区域（全高工作台路由采用无外边距停靠布局） -->
      <main
        id="main-scroll-container"
        :class="
          isFullBleedRoute
            ? 'flex-1 min-h-0 overflow-hidden'
            : 'flex-1 overflow-y-auto px-4 pt-3 sm:pt-7 pb-8 sm:px-6 lg:px-10 space-y-6'
        "
      >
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
        class="fixed inset-0 z-50 flex items-start justify-center pt-16 sm:pt-24 px-4 bg-ink-primary/25 dark:bg-black/50 backdrop-blur-[2px]"
        @click.self="searchOpen = false"
      >
        <div class="w-full max-w-2xl bg-surface-card dark:bg-dark-surface-card rounded-xl shadow-overlay-light dark:shadow-overlay-dark border border-border-strong dark:border-dark-border-strong overflow-hidden flex flex-col max-h-[80vh] transition-all">
          <!-- 搜索输入头 -->
          <div class="p-4 border-b border-border-subtle dark:border-dark-border-subtle flex items-center gap-3 bg-surface-card dark:bg-dark-surface-card">
            <svg class="w-5 h-5 text-accent dark:text-accent-dark shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.5" aria-hidden="true">
              <path stroke-linecap="round" stroke-linejoin="round" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
            </svg>
            <input
              ref="searchInputRef"
              v-model="searchQuery"
              @input="handleGlobalSearch"
              @keydown.down.prevent="selectNext"
              @keydown.up.prevent="selectPrev"
              @keydown.enter.prevent="selectCurrent"
              type="text"
              placeholder="全库快速检索：题号、题干、考点公式、错因反思、笔记..."
              class="flex-1 bg-transparent text-sm sm:text-base font-normal text-ink-primary dark:text-dark-ink-primary placeholder:text-ink-muted dark:placeholder:text-dark-ink-muted focus:outline-none"
            />
            <button
              type="button"
              @click="searchOpen = false"
              class="px-2 py-1 text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary rounded-md hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-mono border border-border-subtle dark:border-dark-border-subtle"
              title="关闭 (ESC)"
            >
              ESC
            </button>
          </div>

          <!-- 结果展示列表 -->
          <div class="flex-1 overflow-y-auto p-3 space-y-4">
            <div v-if="searchLoading" class="p-8 text-center text-xs sm:text-sm text-ink-secondary dark:text-dark-ink-secondary animate-pulse">
              正在跨模块全库检索...
            </div>

            <div v-else-if="!searchQuery.trim()" class="p-8 text-center text-xs sm:text-sm text-ink-secondary dark:text-dark-ink-secondary">
              输入关键字，即时查找试卷题目、错题、考点笔记与学科笔记
            </div>

            <div v-else-if="isEmptyResults" class="p-8 text-center space-y-3">
              <div class="text-xs sm:text-sm text-ink-secondary dark:text-dark-ink-secondary">
                快捷索引未直接命中 “{{ searchQuery }}”，可前往对应模块深度检索：
              </div>
              <div class="flex flex-wrap items-center justify-center gap-2 pt-1">
                <button
                  type="button"
                  @click="goToQuestionsSearch(searchQuery)"
                  class="px-3.5 py-1.5 rounded-lg bg-surface-inset dark:bg-dark-surface-inset hover:border-border-strong dark:hover:border-dark-border-strong text-ink-primary dark:text-dark-ink-primary text-xs font-medium border border-border-subtle dark:border-dark-border-subtle transition-colors cursor-pointer"
                >
                  在题库试卷搜索 “{{ searchQuery }}” →
                </button>
                <button
                  type="button"
                  @click="goToKnowledgeTreeSearch(searchQuery)"
                  class="px-3.5 py-1.5 rounded-lg bg-surface-inset dark:bg-dark-surface-inset hover:border-border-strong dark:hover:border-dark-border-strong text-ink-primary dark:text-dark-ink-primary text-xs font-medium border border-border-subtle dark:border-dark-border-subtle transition-colors cursor-pointer"
                >
                  在考点目录搜索 “{{ searchQuery }}” →
                </button>
                <button
                  type="button"
                  @click="goToMistakesSearch(searchQuery)"
                  class="px-3.5 py-1.5 rounded-lg bg-surface-inset dark:bg-dark-surface-inset hover:border-border-strong dark:hover:border-dark-border-strong text-ink-primary dark:text-dark-ink-primary text-xs font-medium border border-border-subtle dark:border-dark-border-subtle transition-colors cursor-pointer"
                >
                  在错题本搜索 “{{ searchQuery }}” →
                </button>
                <button
                  type="button"
                  @click="goToSparksSearch(searchQuery)"
                  class="px-3.5 py-1.5 rounded-lg bg-surface-inset dark:bg-dark-surface-inset hover:border-border-strong dark:hover:border-dark-border-strong text-ink-primary dark:text-dark-ink-primary text-xs font-medium border border-border-subtle dark:border-dark-border-subtle transition-colors cursor-pointer"
                >
                  在学科笔记搜索 “{{ searchQuery }}” →
                </button>
              </div>
            </div>

            <div v-else class="space-y-4 text-xs sm:text-sm">
              <!-- 1. 真题结果 -->
              <div v-if="searchResults.questions.length" class="space-y-1">
                <div class="flex items-center justify-between text-xs font-medium text-ink-muted dark:text-dark-ink-muted px-2">
                  <span>试卷题目 ({{ searchResults.questions.length }})</span>
                  <button
                    type="button"
                    @click.stop="goToQuestionsSearch(searchQuery)"
                    class="text-xs text-accent dark:text-accent-dark hover:underline font-medium flex items-center gap-0.5 cursor-pointer"
                  >
                    <span>查看全部匹配</span>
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
                      ? 'bg-surface-inset dark:bg-dark-surface-inset'
                      : 'hover:bg-surface-inset/70 dark:hover:bg-dark-surface-inset/70',
                    'p-3 rounded-lg cursor-pointer transition-colors flex items-start justify-between group select-none'
                  ]"
                >
                  <div class="space-y-0.5 truncate mr-2">
                    <div class="font-medium text-sm text-ink-primary dark:text-dark-ink-primary flex items-center gap-1.5">
                      <span class="truncate">{{ item.title }}</span>
                      <span v-if="(item as any).is_readonly" class="px-1.5 py-0.5 rounded bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary text-xs shrink-0 leading-none">只读</span>
                    </div>
                    <div class="text-ink-secondary dark:text-dark-ink-secondary truncate text-xs">{{ item.snippet }}</div>
                  </div>
                  <button
                    type="button"
                    @click.stop="navigateResult(item.url)"
                    class="text-xs text-ink-muted dark:text-dark-ink-muted group-hover:text-ink-primary dark:group-hover:text-dark-ink-primary shrink-0 pt-0.5 font-medium"
                  >
                    查看 →
                  </button>
                </div>
              </div>

              <!-- 2. 核心考点结果 -->
              <div v-if="searchResults.knowledge_points.length" class="space-y-1">
                <div class="flex items-center justify-between text-xs font-medium text-ink-muted dark:text-dark-ink-muted px-2">
                  <span>考点目录 ({{ searchResults.knowledge_points.length }})</span>
                  <button
                    type="button"
                    @click.stop="goToKnowledgeTreeSearch(searchQuery)"
                    class="text-xs text-accent dark:text-accent-dark hover:underline font-medium flex items-center gap-0.5 cursor-pointer"
                  >
                    <span>查看全部匹配</span>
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
                      ? 'bg-surface-inset dark:bg-dark-surface-inset'
                      : 'hover:bg-surface-inset/70 dark:hover:bg-dark-surface-inset/70',
                    'p-3 rounded-lg cursor-pointer transition-colors flex items-start justify-between group select-none'
                  ]"
                >
                  <div class="space-y-0.5 truncate mr-2">
                    <div class="font-medium text-sm text-ink-primary dark:text-dark-ink-primary flex items-center gap-1.5">
                      <span class="truncate">{{ item.title }}</span>
                      <span v-if="(item as any).is_readonly" class="px-1.5 py-0.5 rounded bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary text-xs shrink-0 leading-none">只读</span>
                    </div>
                    <div class="text-ink-secondary dark:text-dark-ink-secondary truncate text-xs font-mono">{{ item.snippet }}</div>
                  </div>
                  <button
                    type="button"
                    @click.stop="navigateResult(item.url)"
                    class="text-xs text-ink-muted dark:text-dark-ink-muted group-hover:text-ink-primary dark:group-hover:text-dark-ink-primary shrink-0 pt-0.5 font-medium"
                  >
                    查看 →
                  </button>
                </div>
              </div>

              <!-- 3. 错题反思结果 -->
              <div v-if="searchResults.mistakes.length" class="space-y-1">
                <div class="flex items-center justify-between text-xs font-medium text-ink-muted dark:text-dark-ink-muted px-2">
                  <span>错题反思 ({{ searchResults.mistakes.length }})</span>
                  <button
                    type="button"
                    @click.stop="goToMistakesSearch(searchQuery)"
                    class="text-xs text-accent dark:text-accent-dark hover:underline font-medium flex items-center gap-0.5 cursor-pointer"
                  >
                    <span>查看全部匹配</span>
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
                      ? 'bg-surface-inset dark:bg-dark-surface-inset'
                      : 'hover:bg-surface-inset/70 dark:hover:bg-dark-surface-inset/70',
                    'p-3 rounded-lg cursor-pointer transition-colors flex items-start justify-between group select-none'
                  ]"
                >
                  <div class="space-y-0.5 truncate mr-2">
                    <div class="font-medium text-sm text-ink-primary dark:text-dark-ink-primary">
                      {{ item.title }}
                    </div>
                    <div class="text-ink-secondary dark:text-dark-ink-secondary truncate text-xs">{{ item.snippet }}</div>
                  </div>
                  <button
                    type="button"
                    @click.stop="navigateResult(item.url)"
                    class="text-xs text-ink-muted dark:text-dark-ink-muted group-hover:text-ink-primary dark:group-hover:text-dark-ink-primary shrink-0 pt-0.5 font-medium"
                  >
                    复盘 →
                  </button>
                </div>
              </div>

              <!-- 4. 学科笔记结果 -->
              <div v-if="searchResults.sparks.length" class="space-y-1">
                <div class="flex items-center justify-between text-xs font-medium text-ink-muted dark:text-dark-ink-muted px-2">
                  <span>学科笔记 ({{ searchResults.sparks.length }})</span>
                  <button
                    type="button"
                    @click.stop="goToSparksSearch(searchQuery)"
                    class="text-xs text-accent dark:text-accent-dark hover:underline font-medium flex items-center gap-0.5 cursor-pointer"
                  >
                    <span>查看全部匹配</span>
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
                      ? 'bg-surface-inset dark:bg-dark-surface-inset'
                      : 'hover:bg-surface-inset/70 dark:hover:bg-dark-surface-inset/70',
                    'p-3 rounded-lg cursor-pointer transition-colors flex items-start justify-between group select-none'
                  ]"
                >
                  <div class="space-y-0.5 truncate mr-2">
                    <div class="font-medium text-sm text-ink-primary dark:text-dark-ink-primary flex items-center gap-1.5">
                      <span class="truncate">{{ item.title }}</span>
                      <span v-if="(item as any).is_readonly" class="px-1.5 py-0.5 rounded bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary text-xs shrink-0 leading-none">只读</span>
                    </div>
                    <div class="text-ink-secondary dark:text-dark-ink-secondary truncate text-xs">{{ item.snippet }}</div>
                  </div>
                  <button
                    type="button"
                    @click.stop="navigateResult(item.url)"
                    class="text-xs text-ink-muted dark:text-dark-ink-muted group-hover:text-ink-primary dark:group-hover:text-dark-ink-primary shrink-0 pt-0.5 font-medium"
                  >
                    查看 →
                  </button>
                </div>
              </div>
            </div>
          </div>

          <!-- 底部快捷提示栏 -->
          <div class="px-4 py-2.5 bg-surface-canvas dark:bg-dark-surface-sidebar border-t border-border-subtle dark:border-dark-border-subtle flex items-center justify-between text-xs text-ink-muted dark:text-dark-ink-muted">
            <span class="flex items-center gap-1.5">
              <span class="w-1.5 h-1.5 rounded-full bg-status-mounted-text dark:bg-dark-status-mounted-text"></span>
              全库秒级索引
            </span>
            <div class="flex items-center gap-4">
              <span>按 <kbd class="font-mono bg-surface-card dark:bg-dark-surface-card px-1.5 py-0.5 rounded border border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary">ESC</kbd> 退出</span>
              <span>按 <kbd class="font-mono bg-surface-card dark:bg-dark-surface-card px-1.5 py-0.5 rounded border border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary">↵</kbd> 直达</span>
            </div>
          </div>
        </div>
      </div>
    </transition>
  </div>

  <!-- 全局轻反馈 Toast 与 Apple 毛玻璃确认弹窗 -->
  <AppFeedbackHost />
  <GuestAuthPromptModal />
  <McpConnectModal :open="mcpModalOpen" @close="mcpModalOpen = false" />
</template>

<script setup lang="ts">
import { ref, reactive, computed, nextTick, watch, onMounted, onUnmounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { api } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { usePomodoroStore } from '@/stores/pomodoro'
import { GUEST_AUTH_EVENT, buildAuthLocation } from '@/utils/guestAccess'
import type { GlobalSearchResults } from '@/types'
import AppNavbar from '@/components/layout/AppNavbar.vue'
import AppSidebar from '@/components/layout/AppSidebar.vue'
import AppFeedbackHost from '@/components/common/AppFeedbackHost.vue'
import GuestAuthPromptModal from '@/components/common/GuestAuthPromptModal.vue'
import McpConnectModal from '@/components/common/McpConnectModal.vue'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const pomodoroStore = usePomodoroStore()
const isAuthPage = computed(() => route.name === 'login')
const FULL_BLEED_ROUTE_NAMES = new Set(['cartridges', 'cartridge-share', 'knowledge-tree', 'mindmap'])
const isFullBleedRoute = computed(() => FULL_BLEED_ROUTE_NAMES.has(String(route.name || '')))
const sidebarOpen = ref(false)
const sidebarCollapsed = ref(localStorage.getItem('sidebar_collapsed') === 'true')
const searchOpen = ref(false)
const mcpModalOpen = ref(false)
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

function openMcpModal() {
  if (!authStore.isAuthenticated) {
    authStore.openGuestAuthPrompt('注册并登录后即可获取专属 MCP 接入地址与个人令牌', route.fullPath)
    return
  }
  mcpModalOpen.value = true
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
  id: string | number
  title: string
  snippet: string
  url: string
}

const flatResults = computed<FlatSearchResult[]>(() => {
  const list: FlatSearchResult[] = []
  for (const q of searchResults.questions) {
    list.push({ key: 'q-' + String(q.id), type: 'question', id: q.id, title: q.title, snippet: q.snippet, url: q.url })
  }
  for (const kp of searchResults.knowledge_points) {
    list.push({ key: 'kp-' + String(kp.id), type: 'knowledge_point', id: kp.id, title: kp.title, snippet: kp.snippet, url: kp.url })
  }
  for (const m of searchResults.mistakes) {
    list.push({ key: 'm-' + String(m.id), type: 'mistake', id: m.id, title: m.title, snippet: m.snippet, url: m.url })
  }
  for (const s of searchResults.sparks) {
    list.push({ key: 's-' + String(s.id), type: 'spark', id: s.id, title: s.title, snippet: s.snippet, url: s.url })
  }
  return list
})

const activeIndex = ref(0)

function getFlatIndex(type: string, id: string | number): number {
  return flatResults.value.findIndex(item => item.type === type && String(item.id) === String(id))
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
  } else if (e.key === 'Escape' && mcpModalOpen.value) {
    mcpModalOpen.value = false
  } else if (e.key === 'Escape' && searchOpen.value) {
    searchOpen.value = false
  }
}

function handleGuestAuthEvent(e: Event) {
  const detail = (e as CustomEvent<{ message?: string; redirect?: string }>).detail
  authStore.openGuestAuthPrompt(detail?.message, detail?.redirect || route.fullPath)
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
  window.addEventListener(GUEST_AUTH_EVENT, handleGuestAuthEvent)
  authStore.ensureAuthStatus()
  pomodoroStore.init()
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeydown)
  window.removeEventListener(GUEST_AUTH_EVENT, handleGuestAuthEvent)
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
