<template>
  <aside 
    class="fixed inset-y-0 left-0 z-50 glass-sidebar flex flex-col min-h-0 transition-all duration-300 ease-apple-spring sm:static sm:translate-x-0 select-none shadow-apple-card sm:shadow-none"
    :class="[
      isOpen ? 'translate-x-0 shadow-2xl w-64 max-w-[85vw]' : '-translate-x-full',
      isCollapsed ? 'sm:w-16' : 'sm:w-60'
    ]"
  >
    <!-- 顶部项目标识 -->
    <div class="h-14 px-4 flex items-center border-b border-black/[0.05] shrink-0" :class="isCollapsed ? 'justify-center' : 'justify-between'">
      <router-link to="/" class="flex items-center gap-3 overflow-hidden group">
        <div class="w-8 h-8 rounded-xl bg-gradient-to-b from-apple-blue to-blue-600 flex items-center justify-center text-white text-xs font-mono font-bold shrink-0 shadow-apple-sm group-hover:scale-105 spring-press transition-transform">
          K
        </div>
        <div v-if="!isCollapsed" class="flex flex-col truncate">
          <span class="font-bold text-sm text-apple-gray-900 tracking-tight truncate">
            Knowledge DB
          </span>
          <span class="text-xs text-apple-gray-500 font-medium tracking-wide">
            智能真题与复盘
          </span>
        </div>
      </router-link>

      <!-- 移动端关闭抽屉按钮 -->
      <button 
        @click="$emit('close')"
        class="sm:hidden text-apple-gray-500 hover:text-apple-gray-800 p-1.5 rounded-lg hover:bg-black/[0.04] spring-press"
        title="关闭菜单"
      >
        <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
        </svg>
      </button>
    </div>

    <!-- 导航菜单清单 -->
    <nav class="flex-1 min-h-0 px-2.5 py-4 space-y-1.5 overflow-y-auto overflow-x-hidden">
      <router-link
        v-for="item in navItems"
        :key="item.path"
        :to="item.path"
        @click="$emit('close')"
        class="flex items-center rounded-xl text-sm font-medium transition-all spring-press"
        :class="[
          isCollapsed ? 'justify-center p-2.5' : 'gap-3 px-3 py-2.5',
          isActive(item.path)
            ? 'bg-apple-blue text-white shadow-apple-sm font-semibold'
            : 'text-apple-gray-700 hover:bg-black/[0.05] hover:text-apple-gray-900'
        ]"
        :title="isCollapsed ? item.title : undefined"
      >
        <component 
          :is="item.icon" 
          class="w-5 h-5 shrink-0 transition-transform"
          :class="isActive(item.path) ? 'text-white' : 'text-apple-gray-500'" 
        />
        <span v-if="!isCollapsed" class="truncate tracking-tight font-medium">{{ item.title }}</span>
        <span 
          v-if="!isCollapsed && item.badge" 
          class="ml-auto text-xs px-2 py-0.5 rounded-full font-mono font-semibold"
          :class="[
            isActive(item.path)
              ? 'bg-white/20 text-white'
              : 'bg-black/[0.05] text-apple-gray-600'
          ]"
        >
          {{ item.badge }}
        </span>
      </router-link>
    </nav>

    <!-- 中部：考研番茄钟，固定在导航和折叠按钮之间 -->
    <div class="shrink-0 border-t border-black/[0.05] pt-2.5 pb-2" :class="isCollapsed ? 'px-1.5' : 'px-2.5'">
      <PomodoroTimer :collapsed="!!isCollapsed" />
    </div>

    <!-- 底部：折叠/展开切换按钮 (桌面端) -->
    <div class="p-3 border-t border-black/[0.05] hidden sm:block shrink-0">
      <button
        @click="$emit('toggle-collapse')"
        class="w-full flex items-center rounded-xl text-sm font-medium text-apple-gray-600 hover:text-apple-gray-900 hover:bg-black/[0.04] spring-press transition-all"
        :class="isCollapsed ? 'justify-center p-2' : 'gap-2.5 px-3 py-2'"
        :title="isCollapsed ? '展开侧边栏' : '折叠侧边栏'"
      >
        <svg 
          class="w-4 h-4 shrink-0 transition-transform duration-300 ease-apple-spring" 
          :class="isCollapsed ? 'rotate-180' : ''"
          fill="none" 
          viewBox="0 0 24 24" 
          stroke="currentColor" 
          stroke-width="1.75"
        >
          <path stroke-linecap="round" stroke-linejoin="round" d="M11 19l-7-7 7-7m8 14l-7-7 7-7" />
        </svg>
        <span v-if="!isCollapsed" class="tracking-tight">收起导航栏</span>
      </button>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { h } from 'vue'
import { useRoute } from 'vue-router'
import PomodoroTimer from '@/components/layout/PomodoroTimer.vue'

defineProps<{
  isOpen: boolean
  isCollapsed?: boolean
}>()

defineEmits<{
  (e: 'close'): void
  (e: 'toggle-collapse'): void
}>()

const route = useRoute()

function isActive(path: string): boolean {
  if (path === '/') return route.path === '/'
  return route.path === path || route.path.startsWith(path + '/')
}

// 苹果系统质感微线框矢量图标
const IconDashboard = () => h('svg', { fill: 'none', viewBox: '0 0 24 24', stroke: 'currentColor', strokeWidth: 1.75, width: 20, height: 20, class: 'w-5 h-5 shrink-0' }, [
  h('path', { strokeLinecap: 'round', strokeLinejoin: 'round', d: 'M4 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2V6zM14 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V6zM4 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2v-2zM14 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2v-2z' })
])

const IconQuestions = () => h('svg', { fill: 'none', viewBox: '0 0 24 24', stroke: 'currentColor', strokeWidth: 1.75, width: 20, height: 20, class: 'w-5 h-5 shrink-0' }, [
  h('path', { strokeLinecap: 'round', strokeLinejoin: 'round', d: 'M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253' })
])

const IconMistakes = () => h('svg', { fill: 'none', viewBox: '0 0 24 24', stroke: 'currentColor', strokeWidth: 1.75, width: 20, height: 20, class: 'w-5 h-5 shrink-0' }, [
  h('path', { strokeLinecap: 'round', strokeLinejoin: 'round', d: 'M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z' })
])

const IconKnowledge = () => h('svg', { fill: 'none', viewBox: '0 0 24 24', stroke: 'currentColor', strokeWidth: 1.75, width: 20, height: 20, class: 'w-5 h-5 shrink-0' }, [
  h('path', { strokeLinecap: 'round', strokeLinejoin: 'round', d: 'M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10' })
])

const IconMindmap = () => h('svg', { fill: 'none', viewBox: '0 0 24 24', stroke: 'currentColor', strokeWidth: 1.75, width: 20, height: 20, class: 'w-5 h-5 shrink-0' }, [
  h('path', { strokeLinecap: 'round', strokeLinejoin: 'round', d: 'M9 3v2m6-2v2M9 19v2m6-2v2M5 9H3m2 6H3m18-6h-2m2 6h-2M7 19h10a2 2 0 002-2V7a2 2 0 00-2-2H7a2 2 0 00-2 2v10a2 2 0 002 2zM9 9h6v6H9V9z' })
])

const IconDailyLog = () => h('svg', { fill: 'none', viewBox: '0 0 24 24', stroke: 'currentColor', strokeWidth: 1.75, width: 20, height: 20, class: 'w-5 h-5 shrink-0' }, [
  h('path', { strokeLinecap: 'round', strokeLinejoin: 'round', d: 'M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z' })
])

const IconNotes = () => h('svg', { fill: 'none', viewBox: '0 0 24 24', stroke: 'currentColor', strokeWidth: 1.75, width: 20, height: 20, class: 'w-5 h-5 shrink-0' }, [
  h('path', { strokeLinecap: 'round', strokeLinejoin: 'round', d: 'M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z' })
])

interface NavItem {
  title: string
  path: string
  icon: () => any
  badge?: string
}

const navItems: NavItem[] = [
  { title: '总览仪表盘', path: '/', icon: IconDashboard },
  { title: '历年真题库', path: '/questions', icon: IconQuestions },
  { title: '错题周复盘', path: '/mistakes', icon: IconMistakes },
  { title: '知识思维导图', path: '/mindmap', icon: IconMindmap, badge: 'New' },
  { title: '考点知识图谱', path: '/knowledge-tree', icon: IconKnowledge },
  { title: '学习日常记', path: '/daily-log', icon: IconDailyLog },
  { title: '学科笔记库', path: '/sparks', icon: IconNotes },
]
</script>
