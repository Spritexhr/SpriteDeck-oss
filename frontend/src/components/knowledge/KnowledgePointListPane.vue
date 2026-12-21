<template>
  <!-- 第 2 栏：章节考点清单流 (中间，宽 320px / lg:w-80 xl:w-96) -->
  <section
    class="w-full lg:w-80 xl:w-96 shrink-0 border-r border-black/[0.06] flex flex-col bg-white"
    :class="visibleOnMobile ? 'flex' : 'hidden lg:flex'"
  >
    <!-- 栏头：小节信息与考点统计 -->
    <div class="px-3.5 py-2.5 border-b border-black/[0.05] bg-apple-gray-50 flex items-center justify-between gap-2 shrink-0">
      <div class="min-w-0">
        <span class="text-[10px] text-apple-gray-400 font-medium block truncate">{{ currentSubjectName }}</span>
        <h2 class="text-xs sm:text-sm font-bold text-apple-gray-900 tracking-tight truncate">
          {{ selectedChapter?.name || '请选择章节' }}
        </h2>
      </div>
      <div class="flex items-center gap-1.5 shrink-0">
        <span class="text-[10px] px-2 py-0.5 rounded-full bg-apple-blue/10 text-apple-blue font-mono font-bold">
          {{ currentChapterKps.length }} 考点
        </span>
        <span v-if="chapterQuestionsCount" class="text-[10px] px-2 py-0.5 rounded-full bg-black/[0.04] text-apple-gray-600 font-mono">
          {{ chapterQuestionsCount }} 题
        </span>
      </div>
    </div>

    <!-- 空章节状态 -->
    <div v-if="!selectedChapter" class="flex-1 flex flex-col items-center justify-center p-6 text-center space-y-2 text-xs text-apple-gray-500">
      <div class="w-10 h-10 rounded-full bg-black/[0.03] flex items-center justify-center text-apple-gray-400">
        <svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" d="M15 19l-7-7 7-7" />
        </svg>
      </div>
      <p class="font-semibold text-apple-gray-700">请在左侧选择章节</p>
      <p class="text-[11px] text-apple-gray-400">即时调阅考点清单与公式笔记</p>
    </div>

    <div v-else-if="currentChapterKps.length === 0" class="flex-1 flex flex-col items-center justify-center p-6 text-center space-y-2 text-xs text-apple-gray-500">
      <p class="font-semibold text-apple-gray-800">当前筛选条件下暂无考点</p>
      <p class="text-[11px] text-apple-gray-400">可将重要度过滤切换至“全部”</p>
      <button
        v-if="chapterQuestionsCount > 0"
        type="button"
        @click="emit('open-questions')"
        class="mt-2 apple-btn-secondary text-xs px-3 py-1.5"
      >
        直接研读本节真题 ({{ chapterQuestionsCount }} 题) →
      </button>
    </div>

    <!-- 考点卡片清单 (左侧指示条高亮，温润质感) -->
    <div v-else class="flex-1 min-h-0 overflow-y-auto p-2.5 space-y-2 pb-12">
      <div
        v-for="(kp, idx) in currentChapterKps"
        :key="kp.id"
        @click="emit('select-kp', kp)"
        class="p-3 rounded-2xl border transition-all cursor-pointer space-y-2 relative group spring-press"
        :class="activeKpDetail?.id === kp.id && activeMode === 'kp'
          ? 'bg-blue-500/[0.06] border-apple-blue/50 shadow-apple-sm ring-1 ring-apple-blue/20'
          : 'bg-white hover:bg-apple-gray-50 border-black/[0.06] text-apple-gray-900 shadow-xs'"
      >
        <!-- 激活态左侧高光胶囊指示条 -->
        <div
          v-if="activeKpDetail?.id === kp.id && activeMode === 'kp'"
          class="absolute left-0 top-3 bottom-3 w-1 bg-apple-blue rounded-r-full"
        ></div>

        <!-- 考点标头与星级 -->
        <div class="flex items-start justify-between gap-1.5 pl-0.5">
          <div class="flex items-center gap-1.5 min-w-0">
            <span
              class="w-4 h-4 rounded-md text-[10px] font-mono font-bold flex items-center justify-center shrink-0"
              :class="activeKpDetail?.id === kp.id && activeMode === 'kp' ? 'bg-apple-blue text-white shadow-xs' : 'bg-black/[0.05] text-apple-gray-600'"
            >
              {{ idx + 1 }}
            </span>
            <h3
              class="text-xs sm:text-sm tracking-tight truncate leading-snug font-bold"
              :class="activeKpDetail?.id === kp.id && activeMode === 'kp' ? 'text-apple-blue' : 'text-apple-gray-900'"
            >
              {{ kp.name }}
            </h3>
          </div>
          <div class="flex items-center gap-1 shrink-0">
            <span class="text-[10px] font-mono font-bold px-1.5 py-0.2 rounded bg-amber-500/10 text-amber-700 border border-amber-500/15">
              ⭐{{ kp.importance }}
            </span>
          </div>
        </div>

        <!-- 考点特征微缩胶囊 (Formula Capsule) -->
        <div class="flex items-center gap-1.5 flex-wrap text-[10px] pl-0.5">
          <span
            v-if="kp.frequency"
            class="px-1.5 py-0.2 rounded font-mono font-medium bg-blue-500/10 text-apple-blue"
          >
            {{ kp.frequency }} 次考查
          </span>
          <span
            v-if="kp.core_formulas || (activeKpDetail?.id === kp.id && activeKpDetail?.core_formulas)"
            class="px-1.5 py-0.2 rounded font-medium flex items-center gap-0.5 bg-emerald-500/10 text-emerald-700 border border-emerald-500/15"
          >
            <span>∑</span>
            <span>核心公式</span>
          </span>
          <span
            v-if="kp.examiner_style || (activeKpDetail?.id === kp.id && activeKpDetail?.examiner_style)"
            class="px-1.5 py-0.2 rounded font-medium flex items-center gap-0.5 bg-amber-500/15 text-amber-800 border border-amber-500/20"
          >
            <span>⚠️</span>
            <span>避坑</span>
          </span>
        </div>
      </div>

      <!-- 底部：本章节历年真题快捷专区卡片 -->
      <div
        v-if="chapterQuestionsCount > 0"
        @click="emit('open-questions')"
        class="p-3 rounded-2xl border transition-all cursor-pointer space-y-1.5 spring-press mt-3"
        :class="activeMode === 'questions'
          ? 'bg-gradient-to-tr from-indigo-600 to-apple-blue text-white border-transparent shadow-apple-sm'
          : 'bg-black/[0.02] hover:bg-black/[0.04] border-dashed border-black/[0.12] text-apple-gray-800'"
      >
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-1.5 font-bold text-xs">
            <span>📚</span>
            <span>本章节历年真题专区</span>
          </div>
          <span
            class="text-[10px] font-mono px-1.5 py-0.2 rounded-md font-bold"
            :class="activeMode === 'questions' ? 'bg-white/20 text-white' : 'bg-blue-500/10 text-apple-blue'"
          >
            {{ chapterQuestionsCount }} 题
          </span>
        </div>
        <p
          class="text-[11px] leading-relaxed line-clamp-1"
          :class="activeMode === 'questions' ? 'text-white/80' : 'text-apple-gray-500'"
        >
          集中查看本小节所有真题原卷、标准答案与突破解析
        </p>
      </div>
    </div>

    <!-- 中栏底部：快捷键提示条 (桌面端) -->
    <div class="hidden xl:flex items-center justify-between px-3 py-2 border-t border-black/[0.05] bg-apple-gray-50 text-[10px] text-apple-gray-400 font-medium shrink-0">
      <span>键盘上下键快速切题</span>
      <div class="flex items-center gap-1 font-mono">
        <kbd class="px-1 py-0.2 rounded bg-white border border-black/10 text-apple-gray-600">↑</kbd>
        <kbd class="px-1 py-0.2 rounded bg-white border border-black/10 text-apple-gray-600">↓</kbd>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import type { KnowledgePoint } from '@/types'

defineProps<{
  currentSubjectName: string
  selectedChapter: any | null
  currentChapterKps: any[]
  chapterQuestionsCount: number
  activeKpDetail: KnowledgePoint | null
  activeMode: 'kp' | 'questions'
  visibleOnMobile: boolean
}>()

const emit = defineEmits<{
  'select-kp': [kp: any]
  'open-questions': []
}>()
</script>
