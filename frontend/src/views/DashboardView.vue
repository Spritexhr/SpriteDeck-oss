<template>
  <div class="max-w-5xl mx-auto space-y-5 py-1">
    <!-- 考研冲刺倒计时主看板 -->
    <div v-if="loading" class="h-72 rounded-3xl glass-card animate-pulse"></div>
    <ExamCountdownCard v-else-if="countdown" :countdown="countdown" />

    <!-- 单行极简快捷跳转胶囊 -->
    <nav
      class="flex flex-wrap items-center justify-center gap-2.5 pt-1"
      aria-label="快捷入口"
    >
      <router-link
        v-for="item in quickLinks"
        :key="item.path"
        :to="item.path"
        class="inline-flex items-center gap-2 px-4 py-2 rounded-full glass-card border border-black/[0.06] text-xs sm:text-sm font-medium text-apple-gray-700 hover:text-apple-blue hover:border-apple-blue/30 spring-hover spring-press"
      >
        <component :is="item.icon" class="w-4 h-4 shrink-0 opacity-75" />
        <span>{{ item.label }}</span>
      </router-link>
    </nav>
  </div>
</template>

<script setup lang="ts">
import { h, ref, onMounted } from 'vue'
import { api } from '@/api/client'
import type { ExamCountdownData } from '@/types'
import ExamCountdownCard from '@/components/common/ExamCountdownCard.vue'

const loading = ref(true)
const countdown = ref<ExamCountdownData | null>(null)

const IconPaper = () => h('svg', { fill: 'none', viewBox: '0 0 24 24', stroke: 'currentColor', strokeWidth: 1.75 }, [
  h('path', { strokeLinecap: 'round', strokeLinejoin: 'round', d: 'M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253' }),
])
const IconMistake = () => h('svg', { fill: 'none', viewBox: '0 0 24 24', stroke: 'currentColor', strokeWidth: 1.75 }, [
  h('path', { strokeLinecap: 'round', strokeLinejoin: 'round', d: 'M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z' }),
])
const IconDaily = () => h('svg', { fill: 'none', viewBox: '0 0 24 24', stroke: 'currentColor', strokeWidth: 1.75 }, [
  h('path', { strokeLinecap: 'round', strokeLinejoin: 'round', d: 'M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z' }),
])
const IconMindmap = () => h('svg', { fill: 'none', viewBox: '0 0 24 24', stroke: 'currentColor', strokeWidth: 1.75 }, [
  h('path', { strokeLinecap: 'round', strokeLinejoin: 'round', d: 'M9 3v2m6-2v2M9 19v2m6-2v2M5 9H3m2 6H3m18-6h-2m2 6h-2M7 19h10a2 2 0 002-2V7a2 2 0 00-2-2H7a2 2 0 00-2 2v10a2 2 0 002 2zM9 9h6v6H9V9z' }),
])
const IconTree = () => h('svg', { fill: 'none', viewBox: '0 0 24 24', stroke: 'currentColor', strokeWidth: 1.75 }, [
  h('path', { strokeLinecap: 'round', strokeLinejoin: 'round', d: 'M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10' }),
])
const IconNotes = () => h('svg', { fill: 'none', viewBox: '0 0 24 24', stroke: 'currentColor', strokeWidth: 1.75 }, [
  h('path', { strokeLinecap: 'round', strokeLinejoin: 'round', d: 'M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z' }),
])

const quickLinks = [
  { label: '试卷库', path: '/questions', icon: IconPaper },
  { label: '错题周复盘', path: '/mistakes', icon: IconMistake },
  { label: '学习日常记', path: '/daily-log', icon: IconDaily },
  { label: '知识思维导图', path: '/mindmap', icon: IconMindmap },
  { label: '考点知识图谱', path: '/knowledge-tree', icon: IconTree },
  { label: '学科笔记库', path: '/sparks', icon: IconNotes },
]

async function fetchCountdown() {
  try {
    loading.value = true
    countdown.value = await api.getCountdown()
  } catch (e) {
    console.error('Failed to load countdown:', e)
  } finally {
    loading.value = false
  }
}

onMounted(fetchCountdown)
</script>
