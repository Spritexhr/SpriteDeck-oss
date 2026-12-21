<template>
  <!-- 第 1 栏：章节大纲树 (左侧，宽 280px / lg:w-72 xl:w-80) -->
  <aside
    class="w-full lg:w-72 xl:w-80 shrink-0 border-r border-black/[0.06] flex flex-col bg-[#F5F5F7] select-none"
    :class="visibleOnMobile ? 'flex' : 'hidden lg:flex'"
  >
    <!-- 栏头：考研学科抽屉选择器 + 重要度筛选 + 全局检索 -->
    <div class="p-2.5 border-b border-black/[0.06] bg-white/80 backdrop-blur-apple flex flex-col gap-2 shrink-0 relative z-30">
      <!-- 学科切换下拉卡片按钮 -->
      <div class="relative">
        <button
          @click="subjectDrawerOpen = !subjectDrawerOpen"
          type="button"
          class="w-full flex items-center justify-between px-3 py-2 rounded-xl bg-black/[0.03] hover:bg-black/[0.06] active:bg-black/[0.09] border border-black/[0.06] transition-all group select-none spring-press"
          :class="subjectDrawerOpen ? 'ring-2 ring-apple-blue/25 bg-white border-apple-blue/40 shadow-apple-sm' : ''"
          title="点击切换考研学科"
        >
          <div class="flex items-center gap-2 min-w-0">
            <span class="text-base shrink-0 leading-none">{{ currentSubjectIcon }}</span>
            <span class="text-xs sm:text-sm font-bold text-apple-gray-900 truncate">
              {{ currentSubjectDisplayName }}
            </span>
            <span class="text-[10px] font-mono px-1.5 py-0.2 rounded-md bg-black/[0.05] text-apple-gray-600 font-semibold shrink-0">
              {{ currentSubjectKpCount }}
            </span>
          </div>
          <div class="flex items-center gap-1 shrink-0 ml-1">
            <svg
              class="w-3.5 h-3.5 text-apple-gray-400 group-hover:text-apple-gray-700 transition-transform duration-200"
              :class="subjectDrawerOpen ? 'rotate-180 text-apple-blue' : ''"
              viewBox="0 0 20 20"
              fill="currentColor"
            >
              <path fill-rule="evenodd" d="M5.293 7.293a1 1 0 011.414 0L10 10.586l3.293-3.293a1 1 0 111.414 1.414l-4 4a1 1 0 01-1.414 0l-4-4a1 1 0 010-1.414z" clip-rule="evenodd" />
            </svg>
          </div>
        </button>

        <!-- 遮罩层 (点击外部任意区域关闭抽屉) -->
        <div
          v-if="subjectDrawerOpen"
          @click="subjectDrawerOpen = false"
          class="fixed inset-0 z-40"
        ></div>

        <!-- 下拉抽屉菜单 (Apple Floating Popover) -->
        <transition name="apple-dropdown">
          <div
            v-if="subjectDrawerOpen"
            class="absolute left-0 right-0 top-[calc(100%+6px)] z-50 bg-white/95 backdrop-blur-xl border border-black/[0.08] rounded-2xl shadow-apple-modal p-1.5 space-y-1"
          >
            <!-- 🌟 全部学科 -->
            <button
              type="button"
              @click="onSelectSubjectFromDrawer(null)"
              class="w-full flex items-center justify-between px-3 py-2 rounded-xl text-xs transition-all select-none spring-press"
              :class="selectedSubjectId === null
                ? 'bg-apple-blue text-white shadow-apple-sm font-bold'
                : 'text-apple-gray-800 hover:bg-black/[0.04] font-medium'"
            >
              <div class="flex items-center gap-2">
                <span class="text-sm">🌟</span>
                <span>全部学科体系</span>
              </div>
              <div class="flex items-center gap-1.5">
                <span
                  class="text-[10px] font-mono px-1.5 py-0.2 rounded-md"
                  :class="selectedSubjectId === null ? 'bg-white/20 text-white' : 'bg-black/[0.05] text-apple-gray-500'"
                >
                  {{ totalKpCount }}
                </span>
                <span v-if="selectedSubjectId === null" class="text-xs font-bold">✓</span>
              </div>
            </button>

            <div class="h-px bg-black/[0.06] my-1 mx-1"></div>

            <!-- 各学科条目 -->
            <button
              v-for="sub in tree"
              :key="sub.id"
              type="button"
              @click="onSelectSubjectFromDrawer(sub.id)"
              class="w-full flex items-center justify-between px-3 py-2 rounded-xl text-xs transition-all select-none spring-press"
              :class="selectedSubjectId === sub.id
                ? 'bg-apple-blue text-white shadow-apple-sm font-bold'
                : 'text-apple-gray-800 hover:bg-black/[0.04] font-medium'"
            >
              <div class="flex items-center gap-2 truncate">
                <span class="text-sm shrink-0">{{ getSubjectIcon(sub.name) }}</span>
                <span class="truncate">{{ sub.name }}</span>
              </div>
              <div class="flex items-center gap-1.5 shrink-0 ml-1">
                <span
                  class="text-[10px] font-mono px-1.5 py-0.2 rounded-md"
                  :class="selectedSubjectId === sub.id ? 'bg-white/20 text-white' : 'bg-black/[0.05] text-apple-gray-500'"
                >
                  {{ getSubjectKpCount(sub) }}
                </span>
                <span v-if="selectedSubjectId === sub.id" class="text-xs font-bold">✓</span>
              </div>
            </button>
          </div>
        </transition>
      </div>

      <!-- 第二行：重要度过滤 + 全局 Spotlight 检索按钮 -->
      <div class="flex items-center justify-between gap-1.5 pt-0.5">
        <div class="flex items-center gap-1 text-[11px] font-semibold text-apple-gray-500">
          <span class="shrink-0 text-apple-gray-400">重要度</span>
          <select
            :value="minImportance"
            @change="emit('update:minImportance', Number(($event.target as HTMLSelectElement).value))"
            class="apple-select h-6 text-[11px] font-semibold py-0 pl-1.5 pr-4 rounded-lg bg-black/[0.03] border-black/[0.06] text-apple-gray-700 cursor-pointer"
            title="筛选考点重要度"
          >
            <option :value="0">全部</option>
            <option :value="3">⭐ 3+ 常考</option>
            <option :value="4">⭐ 4+ 核心</option>
            <option :value="5">⭐ 5 必背</option>
          </select>
        </div>

        <!-- 全局检索入口 (触发 Spotlight ⌘K) -->
        <button
          @click="triggerGlobalSearch"
          type="button"
          class="h-6 px-2 rounded-lg bg-black/[0.03] hover:bg-black/[0.06] text-apple-gray-600 hover:text-apple-blue flex items-center gap-1 text-[11px] font-medium transition-colors spring-press shrink-0"
          title="打开全局 Spotlight 检索 (⌘K)"
        >
          <svg class="w-3 h-3 text-apple-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
          </svg>
          <span>全局检索</span>
          <kbd class="text-[9px] font-mono px-1 py-0.2 rounded bg-white border border-black/10 text-apple-gray-500 font-bold">⌘K</kbd>
        </button>
      </div>
    </div>

    <!-- 搜索匹配结果平铺清单 -->
    <div v-if="searchQuery.trim()" class="flex-1 min-h-0 overflow-y-auto p-2.5 space-y-1.5 pb-12">
      <div class="px-2.5 py-1.5 rounded-xl bg-apple-blue/10 border border-apple-blue/20 text-xs flex items-center justify-between text-apple-blue">
        <span class="font-semibold truncate">检索：“{{ searchQuery }}” ({{ searchFilteredKps.length }})</span>
        <button type="button" @click="emit('clear-search')" class="font-bold underline text-[11px] shrink-0 ml-1">
          返回目录
        </button>
      </div>
      <div v-if="searchFilteredKps.length === 0" class="p-8 text-center text-xs text-apple-gray-500 space-y-1">
        <p class="font-semibold text-apple-gray-700">未检索到相关考点</p>
        <p class="text-[11px] text-apple-gray-400">可尝试搜索定理、公式、命题关键字</p>
      </div>
      <div
        v-for="kp in searchFilteredKps"
        :key="kp.id"
        @click="emit('select-kp-direct', kp)"
        class="p-2.5 rounded-xl border transition-all cursor-pointer space-y-1 relative spring-press"
        :class="activeKpId === kp.id
          ? 'bg-blue-500/[0.08] text-apple-blue border-apple-blue/40 shadow-apple-sm font-semibold'
          : 'bg-white hover:bg-white/90 border-black/[0.06] text-apple-gray-800 shadow-xs'"
      >
        <div class="flex items-center justify-between gap-1">
          <span class="font-bold text-xs truncate leading-snug">{{ kp.name }}</span>
          <span class="text-[10px] font-mono shrink-0 px-1.5 py-0.2 rounded bg-amber-500/10 text-amber-700 font-bold">
            ⭐{{ kp.importance }}
          </span>
        </div>
        <div class="flex items-center justify-between text-[11px] text-apple-gray-500">
          <span class="truncate">{{ kp.subject_name }} · {{ kp.chapter_name }}</span>
          <span v-if="kp.frequency" class="shrink-0 font-mono text-apple-blue font-medium">{{ kp.frequency }}考</span>
        </div>
      </div>
    </div>

    <!-- 正常模式：大纲树结构 (底部留足 pb-12 防遮挡) -->
    <div v-else class="flex-1 min-h-0 overflow-y-auto p-2.5 space-y-3 pb-12">
      <div v-for="sub in filteredTree" :key="sub.id" class="space-y-1.5">
        <!-- 学科徽章 -->
        <div class="px-2.5 py-1.5 rounded-xl bg-black/[0.03] text-apple-gray-900 font-bold text-xs flex items-center justify-between">
          <span class="tracking-tight flex items-center gap-1">
            <span>{{ getSubjectIcon(sub.name) }}</span>
            <span>{{ sub.name }}</span>
          </span>
          <span class="text-[10px] px-1.5 py-0.2 rounded-md bg-white border border-black/[0.06] text-apple-gray-600 font-mono">
            {{ sub.question_count }} 题
          </span>
        </div>

        <!-- 大章与小节树 -->
        <div class="space-y-1 pl-1">
          <div v-for="ch in sub.chapters" :key="ch.id" class="space-y-0.5">
            <!-- 大章标题 -->
            <div
              @click="emit('click-top-chapter', ch, sub.name)"
              class="px-2.5 py-1.5 rounded-xl text-xs font-bold text-apple-gray-800 flex items-center justify-between tracking-tight cursor-pointer hover:bg-black/[0.04] transition-colors select-none spring-press"
              :class="selectedChapter?.id === ch.id && (!ch.sub_chapters || !ch.sub_chapters.length) ? 'bg-apple-blue/10 text-apple-blue' : ''"
              :title="ch.name"
            >
              <span class="truncate">{{ ch.name }}</span>
              <span class="text-[10px] px-1.5 py-0.2 rounded-md bg-black/[0.04] text-apple-gray-600 font-mono shrink-0 ml-1">
                {{ ch.question_count }} 题
              </span>
            </div>

            <!-- 小节分支 -->
            <div v-if="ch.sub_chapters && ch.sub_chapters.length" class="pl-2 ml-2 border-l border-black/[0.08] space-y-0.5">
              <div
                v-for="sch in ch.sub_chapters"
                :key="sch.id"
                @click="emit('select-chapter', sch, sub.name)"
                class="px-2.5 py-1.5 rounded-xl text-xs cursor-pointer transition-all flex items-center justify-between select-none spring-press group"
                :class="selectedChapter?.id === sch.id
                  ? 'bg-apple-blue text-white font-bold shadow-apple-sm'
                  : 'text-apple-gray-700 hover:bg-black/[0.04] hover:text-apple-gray-900'"
                :title="sch.name"
              >
                <div class="flex items-center min-w-0 mr-1.5">
                  <span
                    class="w-1.5 h-1.5 rounded-full shrink-0 mr-2 transition-colors"
                    :class="selectedChapter?.id === sch.id ? 'bg-white' : 'bg-apple-gray-400 group-hover:bg-apple-blue'"
                  ></span>
                  <span class="truncate">{{ sch.name }}</span>
                </div>
                <div class="flex items-center gap-1 shrink-0">
                  <span
                    class="text-[10px] px-1.5 py-0.2 rounded-md font-mono"
                    :class="selectedChapter?.id === sch.id ? 'bg-white/20 text-white' : 'bg-black/[0.04] text-apple-gray-600 group-hover:bg-black/[0.06]'"
                  >
                    {{ filterKpsByImportance(sch.knowledge_points).length }} 考点
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { getSubjectIcon, getSubjectKpCount } from '@/composables/useKnowledgeTreeState'

defineProps<{
  tree: any[]
  filteredTree: any[]
  selectedSubjectId: number | null
  currentSubjectDisplayName: string
  currentSubjectIcon: string
  currentSubjectKpCount: number
  totalKpCount: number
  minImportance: number
  searchQuery: string
  searchFilteredKps: any[]
  selectedChapter: any | null
  activeKpId: number | null
  visibleOnMobile: boolean
  filterKpsByImportance: (kps: any[]) => any[]
}>()

const emit = defineEmits<{
  'select-subject': [subId: number | null]
  'update:minImportance': [value: number]
  'clear-search': []
  'select-kp-direct': [kp: any]
  'click-top-chapter': [chapter: any, subjectName: string]
  'select-chapter': [chapter: any, subjectName: string]
}>()

const subjectDrawerOpen = ref(false)

function onSelectSubjectFromDrawer(subId: number | null) {
  emit('select-subject', subId)
  subjectDrawerOpen.value = false
}

function triggerGlobalSearch() {
  window.dispatchEvent(new KeyboardEvent('keydown', { key: 'k', metaKey: true, bubbles: true }))
}
</script>

<style scoped>
/* 下拉抽屉动画 (Apple Floating Dropdown) */
.apple-dropdown-enter-active,
.apple-dropdown-leave-active {
  transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
}
.apple-dropdown-enter-from,
.apple-dropdown-leave-to {
  opacity: 0;
  transform: translateY(-8px) scale(0.97);
}
</style>
