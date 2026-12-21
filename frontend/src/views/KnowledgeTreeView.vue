<template>
  <div class="h-[calc(100vh-3.5rem)] flex flex-col overflow-hidden -my-5 sm:-my-6 -mx-4 sm:-mx-6 lg:-mx-8 bg-[#F5F5F7] select-none text-apple-gray-800 font-sans">
    <!-- 移动端专属三栏切换分段控制器 (目录 / 考点 / 研读) -->
    <div class="flex lg:hidden px-3 py-1.5 bg-white/95 backdrop-blur-apple border-b border-black/[0.06] items-center justify-between gap-2 shrink-0 z-10 shadow-[0_1px_2px_rgba(0,0,0,0.01)]">
      <div class="grid grid-cols-3 w-full p-0.5 rounded-xl bg-black/[0.05] text-xs font-semibold">
        <button
          type="button"
          @click="mobileTab = 'outline'"
          class="py-1 rounded-lg text-center transition-all flex items-center justify-center gap-1.5"
          :class="mobileTab === 'outline' ? 'bg-white text-apple-blue shadow-apple-sm font-bold' : 'text-apple-gray-600'"
        >
          <span>📑</span>
          <span>目录</span>
        </button>
        <button
          type="button"
          @click="mobileTab = 'kps'"
          class="py-1 rounded-lg text-center transition-all flex items-center justify-center gap-1.5"
          :class="mobileTab === 'kps' ? 'bg-white text-apple-blue shadow-apple-sm font-bold' : 'text-apple-gray-600'"
        >
          <span>🎯</span>
          <span>考点 ({{ currentChapterKps.length }})</span>
        </button>
        <button
          type="button"
          @click="mobileTab = 'detail'"
          class="py-1 rounded-lg text-center transition-all flex items-center justify-center gap-1.5"
          :class="mobileTab === 'detail' ? 'bg-white text-apple-blue shadow-apple-sm font-bold' : 'text-apple-gray-600'"
        >
          <span>📖</span>
          <span>研读</span>
        </button>
      </div>
    </div>

    <!-- 加载骨架屏 -->
    <div v-if="loading" class="flex-1 flex flex-col items-center justify-center gap-3">
      <div class="w-8 h-8 rounded-full border-2 border-apple-blue border-t-transparent animate-spin"></div>
      <span class="text-xs font-semibold text-apple-gray-500">正在构建考点知识图谱工作台...</span>
    </div>

    <!-- 三栏工作台主体 (高度锁定，各栏独立平滑滚动) -->
    <div v-else class="flex-1 min-h-0 flex overflow-hidden">
      <KnowledgeOutlineSidebar
        :tree="tree"
        :filtered-tree="filteredTree"
        :selected-subject-id="selectedSubjectId"
        :current-subject-display-name="currentSubjectDisplayName"
        :current-subject-icon="currentSubjectIcon"
        :current-subject-kp-count="currentSubjectKpCount"
        :total-kp-count="totalKpCount"
        :min-importance="minImportance"
        :search-query="searchQuery"
        :search-filtered-kps="searchFilteredKps"
        :selected-chapter="selectedChapter"
        :active-kp-id="activeKpDetail?.id ?? null"
        :visible-on-mobile="mobileTab === 'outline'"
        :filter-kps-by-importance="filterKpsByImportance"
        @select-subject="selectSubject"
        @update:min-importance="minImportance = $event"
        @clear-search="clearSearch"
        @select-kp-direct="selectKpDirect"
        @click-top-chapter="handleTopChapterClick"
        @select-chapter="selectChapter"
      />

      <KnowledgePointListPane
        :current-subject-name="currentSubjectName"
        :selected-chapter="selectedChapter"
        :current-chapter-kps="currentChapterKps"
        :chapter-questions-count="chapterQuestions.length"
        :active-kp-detail="activeKpDetail"
        :active-mode="activeMode"
        :visible-on-mobile="mobileTab === 'kps'"
        @select-kp="selectKp"
        @open-questions="openChapterQuestions"
      />

      <KnowledgeDetailWorkbench
        ref="detailWorkbenchRef"
        :active-mode="activeMode"
        :active-kp-detail="activeKpDetail"
        :selected-chapter="selectedChapter"
        :selected-subject-id="selectedSubjectId"
        :current-chapter-kps-count="currentChapterKps.length"
        :current-kp-index="currentKpIndex"
        :chapter-questions="chapterQuestions"
        :expanded-question-ids="expandedQuestionIds"
        :loading-question-detail="loadingQuestionDetail"
        :visible-on-mobile="mobileTab === 'detail'"
        :get-question-link="getQuestionLink"
        :get-question-answer="getQuestionAnswer"
        :get-question-analysis="getQuestionAnalysis"
        :get-question-trap="getQuestionTrap"
        :get-question-diagram="getQuestionDiagram"
        :get-question-answer-image="getQuestionAnswerImage"
        @navigate-kp="navigateKp"
        @toggle-question-expand="toggleQuestionExpand"
        @back-to-kp="activeMode = 'kp'"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useKnowledgeTreeState } from '@/composables/useKnowledgeTreeState'
import KnowledgeOutlineSidebar from '@/components/knowledge/KnowledgeOutlineSidebar.vue'
import KnowledgePointListPane from '@/components/knowledge/KnowledgePointListPane.vue'
import KnowledgeDetailWorkbench from '@/components/knowledge/KnowledgeDetailWorkbench.vue'

const detailWorkbenchRef = ref<InstanceType<typeof KnowledgeDetailWorkbench> | null>(null)

const {
  loading,
  tree,
  selectedSubjectId,
  minImportance,
  searchQuery,
  selectedChapter,
  activeKpDetail,
  currentSubjectName,
  chapterQuestions,
  activeMode,
  mobileTab,
  expandedQuestionIds,
  loadingQuestionDetail,
  currentSubjectDisplayName,
  currentSubjectIcon,
  totalKpCount,
  currentSubjectKpCount,
  searchFilteredKps,
  filteredTree,
  currentChapterKps,
  currentKpIndex,
  filterKpsByImportance,
  getQuestionLink,
  getQuestionAnswer,
  getQuestionAnalysis,
  getQuestionTrap,
  getQuestionDiagram,
  getQuestionAnswerImage,
  selectSubject,
  handleTopChapterClick,
  selectChapter,
  selectKp,
  selectKpDirect,
  navigateKp,
  openChapterQuestions,
  toggleQuestionExpand,
  clearSearch,
} = useKnowledgeTreeState({
  onScrollDetailToTop: () => detailWorkbenchRef.value?.scrollToTop(),
})
</script>

<style scoped>
/* 三栏工作台专属滚动条美化 */
:deep(::-webkit-scrollbar) {
  width: 5px;
  height: 5px;
}
:deep(::-webkit-scrollbar-track) {
  background: transparent;
}
:deep(::-webkit-scrollbar-thumb) {
  background: rgba(0, 0, 0, 0.08);
  border-radius: 9999px;
}
:deep(::-webkit-scrollbar-thumb:hover) {
  background: rgba(0, 0, 0, 0.18);
}
</style>
