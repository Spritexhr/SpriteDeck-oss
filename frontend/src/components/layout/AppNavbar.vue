<template>
  <header class="h-14 glass-nav px-4 sm:px-6 flex items-center justify-between shrink-0 select-none z-30 sticky top-0 transition-all">
    <!-- 左侧：折叠按钮与当前页面动态标题 -->
    <div class="flex items-center gap-3 min-w-0">
      <!-- 移动端抽屉开关 -->
      <button 
        @click="$emit('toggle-sidebar')"
        class="sm:hidden p-2 rounded-xl text-apple-gray-600 hover:text-apple-gray-900 hover:bg-black/[0.05] active:scale-95 spring-press transition-all"
        title="展开导航抽屉"
      >
        <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
          <path stroke-linecap="round" stroke-linejoin="round" d="M4 6h16M4 12h16M4 18h16" />
        </svg>
      </button>

      <!-- 桌面端侧栏折叠切换按钮 -->
      <button 
        @click="$emit('toggle-collapse')"
        class="hidden sm:inline-flex p-2 rounded-xl text-apple-gray-500 hover:text-apple-gray-900 hover:bg-black/[0.04] active:scale-95 spring-press transition-all"
        :title="isSidebarCollapsed ? '展开侧边栏 (⌘B)' : '折叠侧边栏 (⌘B)'"
      >
        <svg class="w-4 h-4 transition-transform" :class="isSidebarCollapsed ? 'rotate-180' : ''" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.75">
          <path stroke-linecap="round" stroke-linejoin="round" d="M4 6h16M4 12h16M4 18h7" />
        </svg>
      </button>

      <!-- 当前页面动态标题与面包屑 -->
      <div class="flex items-center gap-2.5 truncate">
        <span class="w-2 h-2 rounded-full bg-apple-blue shrink-0"></span>
        <h1 class="text-sm sm:text-base font-bold text-apple-gray-900 tracking-tight truncate">
          {{ currentRouteTitle }}
        </h1>
      </div>
    </div>

    <!-- 中间：居中极简搜索胶囊 (点击或 ⌘K / Ctrl+K 呼出 Spotlight) -->
    <div class="hidden md:flex flex-1 justify-center px-4 min-w-0">
      <button
        @click="$emit('open-search')"
        class="w-full max-w-[220px] lg:max-w-[260px] h-9 px-4 rounded-full bg-black/[0.04] hover:bg-black/[0.07] border border-black/[0.06] text-xs sm:text-sm text-apple-gray-500 hover:text-apple-gray-800 inline-flex items-center justify-center gap-2 transition-all group spring-press select-none"
        title="全站快速检索 (⌘K)"
        aria-label="全站快速检索"
      >
        <svg class="w-4 h-4 text-apple-gray-400 group-hover:text-apple-blue transition-colors shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
        </svg>
        <span class="truncate">搜索</span>
      </button>
    </div>

    <!-- 右侧操作区 -->
    <div class="flex items-center gap-2 shrink-0">
      <!-- 考研倒计时常驻胶囊徽章 -->
      <router-link
        to="/"
        class="hidden sm:inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-semibold bg-gradient-to-r from-amber-500/10 via-blue-500/10 to-indigo-500/10 hover:from-amber-500/20 hover:to-indigo-500/20 text-apple-gray-800 border border-black/[0.08] shadow-xs active:scale-95 spring-press transition-all group whitespace-nowrap shrink-0"
        title="点击前往总览仪表盘查看考研冲刺看板"
      >
        <span class="flex items-center gap-1 text-amber-600 font-bold">
          <span>🔥</span>
          <span class="font-mono">距考研 {{ countdown?.days_remaining ?? 98 }}天</span>
        </span>
        <span class="text-black/15">•</span>
        <span class="text-apple-blue font-bold">
          <template v-if="countdown?.status === 'upcoming'">
            蓄力期 (9.14 第1周)
          </template>
          <template v-else-if="countdown?.status === 'in_progress'">
            第 {{ countdown.current_week }}/{{ countdown.total_weeks }} 周
          </template>
          <template v-else-if="countdown?.status === 'exam_day'">
            考研决胜日！
          </template>
          <template v-else>
            已完成初试
          </template>
        </span>
      </router-link>

      <!-- 移动端全站检索图标按钮 (桌面端使用中间居中胶囊) -->
      <button
        @click="$emit('open-search')"
        class="md:hidden w-8 h-8 inline-flex items-center justify-center rounded-full text-apple-gray-600 hover:text-apple-gray-900 hover:bg-black/[0.06] active:scale-95 spring-press transition-all shrink-0"
        title="全站快速检索 (⌘K)"
        aria-label="全站快速检索"
      >
        <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
        </svg>
      </button>

      <!-- Django Admin 后台入口 -->
      <a 
        :href="getAdminUrl('/admin/')" 
        target="_blank"
        class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs sm:text-sm font-semibold text-apple-gray-700 hover:text-apple-gray-900 bg-white/70 hover:bg-white border border-black/[0.08] shadow-xs active:scale-95 spring-press transition-all whitespace-nowrap shrink-0"
        title="打开 Django Admin 管理后台"
      >
        <svg class="w-3.5 h-3.5 text-apple-gray-500 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.75" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.75" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
        </svg>
        <span class="whitespace-nowrap">Admin ↗</span>
      </a>

      <!-- 用户信息与退出登录 -->
      <div v-if="authStore.user" class="inline-flex items-center gap-1.5 pl-2 border-l border-black/[0.08] shrink-0">
        <div 
          class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold text-apple-gray-800 bg-black/[0.04] border border-black/[0.05]"
          :title="authStore.user.is_superuser ? edition.superuserTooltip : edition.normalUserTooltip"
        >
          <span class="w-1.5 h-1.5 rounded-full" :class="authStore.user.is_superuser ? 'bg-apple-purple' : 'bg-apple-blue'"></span>
          <span class="max-w-[80px] truncate">{{ authStore.user.username }}</span>
        </div>
        <button
          @click="handleLogout"
          class="p-1.5 rounded-full text-apple-gray-500 hover:text-apple-red hover:bg-red-500/10 active:scale-95 spring-press transition-colors"
          title="退出登录"
        >
          <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1" />
          </svg>
        </button>
      </div>
    </div>
  </header>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, getAdminUrl } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { useFeedback } from '@/composables/useFeedback'
import { getEditionCopy } from '@/config/edition'
import type { ExamCountdownData } from '@/types'

const router = useRouter()
const authStore = useAuthStore()
const edition = computed(() => getEditionCopy(authStore.isSingleUserMode))
const { confirmDialog } = useFeedback()

async function handleLogout() {
  const confirmed = await confirmDialog({
    title: '退出当前账号？',
    message: '退出后将返回登录页面。',
    confirmText: '退出登录',
    cancelText: '取消',
    danger: true,
  })
  if (confirmed) {
    await authStore.logout()
    router.replace('/login')
  }
}

defineProps<{
  isSidebarCollapsed?: boolean
}>()

defineEmits<{
  (e: 'toggle-sidebar'): void
  (e: 'toggle-collapse'): void
  (e: 'open-search'): void
}>()

const route = useRoute()
const countdown = ref<ExamCountdownData | null>(null)

async function loadCountdown() {
  try {
    const res = await api.getCountdown()
    countdown.value = res
  } catch (e) {
    // 忽略加载失败降级
  }
}

onMounted(loadCountdown)


const currentRouteTitle = computed(() => {
  const path = route.path
  if (path === '/') return '总览仪表盘'
  if (path === '/questions') return '试卷库'
  if (path.startsWith('/questions/')) return '题目推导详情'
  if (path.startsWith('/mistakes')) return '错题周复盘'
  if (path.startsWith('/mindmap')) return '知识思维导图'
  if (path.startsWith('/knowledge-tree')) return '考点知识图谱'
  if (path.startsWith('/daily-log')) return '学习日常记'
  if (path.startsWith('/sparks')) return '学科笔记库'
  return '轻灵题库 SpriteDeck'
})
</script>
