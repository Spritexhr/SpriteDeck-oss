<template>
  <!-- 第 1 栏：学科与章节大纲树 -->
  <aside
    class="w-full lg:w-[244px] xl:w-[268px] shrink-0 border-r border-border-subtle dark:border-dark-border-subtle flex flex-col bg-surface-canvas dark:bg-dark-surface-canvas min-h-0"
    :class="visibleOnMobile ? 'flex' : 'hidden lg:flex'"
  >
    <!-- 顶部筛选头：学科下拉 + 检索框 + 重要度分段 -->
    <div class="p-3 border-b border-border-subtle dark:border-dark-border-subtle space-y-2.5 shrink-0 relative z-20">
      <!-- 自定义学科选择器（无原生 Emoji 下拉畸变） -->
      <div class="relative">
        <button
          type="button"
          aria-label="选择学科或卡带"
          :aria-expanded="subjectDrawerOpen"
          class="relative z-40 w-full h-9 px-3 rounded-lg bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong hover:border-ink-muted dark:hover:border-dark-ink-muted flex items-center justify-between gap-2 text-left transition-colors"
          :class="subjectDrawerOpen ? 'border-accent dark:border-accent-dark ring-1 ring-accent/20 dark:ring-accent-dark/25' : ''"
          @click="subjectDrawerOpen = !subjectDrawerOpen"
        >
          <span class="flex items-center gap-2 min-w-0">
            <component
              :is="currentSubjectLucide"
              class="w-4 h-4 text-ink-secondary dark:text-dark-ink-secondary shrink-0"
              :stroke-width="1.5"
              aria-hidden="true"
            />
            <span class="text-xs font-medium text-ink-primary dark:text-dark-ink-primary truncate">
              {{ currentSubjectLabel }}
            </span>
          </span>
          <span class="flex items-center gap-1.5 shrink-0">
            <span class="text-xs font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted">
              {{ currentSubjectKpCount }}
            </span>
            <ChevronDown
              class="w-3.5 h-3.5 text-ink-muted dark:text-dark-ink-muted transition-transform duration-150"
              :class="subjectDrawerOpen ? 'rotate-180 text-accent dark:text-accent-dark' : ''"
              :stroke-width="1.5"
              aria-hidden="true"
            />
          </span>
        </button>

        <!-- 点击外部关闭遮罩 -->
        <div
          v-if="subjectDrawerOpen"
          class="fixed inset-0 z-30"
          @click="subjectDrawerOpen = false"
        ></div>

        <!-- 学科选择浮层 -->
        <transition name="kt-dropdown">
          <div
            v-if="subjectDrawerOpen"
            class="absolute left-0 right-0 top-[calc(100%+6px)] z-40 bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong rounded-xl shadow-overlay-light dark:shadow-overlay-dark p-1.5 space-y-0.5 max-h-80 overflow-y-auto"
          >
            <button
              type="button"
              class="w-full flex items-center justify-between gap-2 px-2.5 py-2 rounded-lg text-xs transition-colors"
              :class="!selectedSubjectKey
                ? 'bg-surface-inset dark:bg-dark-surface-inset text-ink-primary dark:text-dark-ink-primary font-medium'
                : 'text-ink-secondary dark:text-dark-ink-secondary hover:bg-surface-inset/60 dark:hover:bg-dark-surface-inset/60 hover:text-ink-primary dark:hover:text-dark-ink-primary'"
              @click="pickSubject('')"
            >
              <span class="flex items-center gap-2 min-w-0">
                <Layers class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
                <span class="truncate">全部学科 / 卡带</span>
              </span>
              <span class="flex items-center gap-1.5 shrink-0">
                <span class="font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted">{{ totalKpCount }}</span>
                <Check v-if="!selectedSubjectKey" class="w-3.5 h-3.5 text-accent dark:text-accent-dark" :stroke-width="2" />
              </span>
            </button>

            <div class="h-px bg-border-subtle dark:bg-dark-border-subtle my-1 mx-1.5"></div>

            <button
              v-for="sub in tree"
              :key="String(sub.id)"
              type="button"
              class="w-full flex items-center justify-between gap-2 px-2.5 py-2 rounded-lg text-xs transition-colors"
              :class="selectedSubjectKey === String(sub.id)
                ? 'bg-surface-inset dark:bg-dark-surface-inset text-ink-primary dark:text-dark-ink-primary font-medium'
                : 'text-ink-secondary dark:text-dark-ink-secondary hover:bg-surface-inset/60 dark:hover:bg-dark-surface-inset/60 hover:text-ink-primary dark:hover:text-dark-ink-primary'"
              @click="pickSubject(String(sub.id))"
            >
              <span class="flex items-center gap-2 min-w-0">
                <component
                  :is="resolveSubjectIcon(sub)"
                  class="w-3.5 h-3.5 shrink-0"
                  :stroke-width="1.5"
                  aria-hidden="true"
                />
                <span class="truncate">{{ stripLeadingEmoji(sub.name) }}</span>
                <span
                  v-if="sub.is_readonly"
                  class="text-[11px] px-1.5 py-0.5 rounded bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-ink-muted dark:text-dark-ink-muted leading-none shrink-0"
                >
                  卡带
                </span>
              </span>
              <span class="flex items-center gap-1.5 shrink-0">
                <span class="font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted">{{ countSubjectKps(sub) }}</span>
                <Check
                  v-if="selectedSubjectKey === String(sub.id)"
                  class="w-3.5 h-3.5 text-accent dark:text-accent-dark"
                  :stroke-width="2"
                />
              </span>
            </button>
          </div>
        </transition>
      </div>

      <!-- 检索输入框（独占整行，避免挤压截断） -->
      <div class="relative">
        <Search
          class="w-3.5 h-3.5 text-ink-muted dark:text-dark-ink-muted absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none"
          :stroke-width="1.5"
          aria-hidden="true"
        />
        <input
          :value="searchQuery"
          type="text"
          placeholder="检索考点名称或章节..."
          class="w-full h-8 pl-8 pr-7 rounded-lg bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong text-xs text-ink-primary dark:text-dark-ink-primary placeholder:text-ink-muted dark:placeholder:text-dark-ink-muted focus:outline-none focus:border-accent dark:focus:border-accent-dark focus:ring-1 focus:ring-accent/20 dark:focus:ring-accent-dark/25 transition-colors"
          @input="emit('update:searchQuery', ($event.target as HTMLInputElement).value)"
        />
        <button
          v-if="searchQuery"
          type="button"
          class="absolute right-1.5 top-1/2 -translate-y-1/2 p-1 rounded text-ink-muted hover:text-ink-primary dark:text-dark-ink-muted dark:hover:text-dark-ink-primary transition-colors"
          title="清除检索"
          @click="emit('update:searchQuery', '')"
        >
          <X class="w-3.5 h-3.5" :stroke-width="1.5" />
        </button>
      </div>

      <!-- 星级筛选分段条（彻底杜绝 select 文字截断） -->
      <div class="flex items-center justify-between gap-2">
        <span class="flex items-center gap-1 text-xs text-ink-muted dark:text-dark-ink-muted shrink-0">
          <Star class="w-3 h-3 text-status-draft-text dark:text-dark-status-draft-text" :stroke-width="1.5" aria-hidden="true" />
          <span>星级</span>
        </span>
        <div class="inline-flex items-center flex-1 p-0.5 rounded-lg bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle">
          <button
            v-for="opt in importanceOptions"
            :key="opt.value"
            type="button"
            class="flex-1 py-1 rounded-md text-xs leading-none transition-colors tabular-nums"
            :class="minImportance === opt.value
              ? 'bg-surface-card dark:bg-dark-surface-card text-ink-primary dark:text-dark-ink-primary font-medium border border-border-subtle dark:border-dark-border-subtle'
              : 'text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary border border-transparent'"
            @click="emit('update:minImportance', opt.value)"
          >
            {{ opt.label }}
          </button>
        </div>
      </div>
    </div>

    <!-- 搜索平铺结果 -->
    <div v-if="searchQuery.trim()" class="flex-1 min-h-0 overflow-y-auto p-3 space-y-2 pb-12">
      <div class="flex items-center justify-between px-1 pb-1 text-xs">
        <span class="text-ink-secondary dark:text-dark-ink-secondary truncate">
          匹配 <span class="font-mono tabular-nums font-medium text-ink-primary dark:text-dark-ink-primary">{{ searchFilteredKps.length }}</span> 个考点
        </span>
        <button
          type="button"
          class="text-accent dark:text-accent-dark hover:underline font-medium shrink-0"
          @click="emit('update:searchQuery', '')"
        >
          返回目录
        </button>
      </div>

      <div
        v-if="searchFilteredKps.length === 0"
        class="py-10 px-4 text-center text-xs text-ink-muted dark:text-dark-ink-muted"
      >
        未找到匹配考点，请尝试其他关键词
      </div>

      <button
        v-for="kp in searchFilteredKps"
        :key="String(kp.id)"
        type="button"
        class="w-full text-left p-2.5 rounded-lg border transition-colors space-y-1 relative"
        :class="String(activeKpId) === String(kp.id)
          ? 'bg-surface-card dark:bg-dark-surface-card border-accent/60 dark:border-accent-dark/60 ring-1 ring-accent/15 dark:ring-accent-dark/20'
          : 'bg-surface-card dark:bg-dark-surface-card border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong'"
        @click="emit('select-kp-direct', kp)"
      >
        <div class="flex items-center justify-between gap-2">
          <span class="text-xs font-medium text-ink-primary dark:text-dark-ink-primary truncate">
            {{ stripLeadingEmoji(kp.name) }}
          </span>
          <span class="flex items-center gap-0.5 text-xs font-mono tabular-nums text-status-draft-text dark:text-dark-status-draft-text shrink-0">
            <Star class="w-3 h-3" :stroke-width="1.5" aria-hidden="true" />
            <span>{{ kp.importance }}</span>
          </span>
        </div>
        <div class="flex items-center gap-1.5 text-xs text-ink-muted dark:text-dark-ink-muted truncate">
          <span v-if="kp.is_readonly" class="shrink-0">卡带 ·</span>
          <span class="truncate">{{ stripLeadingEmoji(kp.subject_name) }} · {{ stripLeadingEmoji(kp.chapter_name) }}</span>
        </div>
      </button>
    </div>

    <!-- 正常模式：学科 / 章 / 小节大纲树 -->
    <div v-else class="flex-1 min-h-0 overflow-y-auto p-3 space-y-5 pb-12">
      <div v-for="sub in filteredTree" :key="String(sub.id)" class="space-y-1.5">
        <!-- 学科分组头（克制暖纸排版，去除艳绿/亮蓝胶囊） -->
        <div class="px-2 pb-1 space-y-0.5">
          <div class="flex items-center justify-between gap-2">
            <span class="flex items-center gap-1.5 min-w-0 text-xs font-semibold text-ink-primary dark:text-dark-ink-primary">
              <component
                :is="resolveSubjectIcon(sub)"
                class="w-3.5 h-3.5 text-ink-secondary dark:text-dark-ink-secondary shrink-0"
                :stroke-width="1.5"
                aria-hidden="true"
              />
              <span class="truncate">{{ stripLeadingEmoji(sub.name) }}</span>
            </span>
            <span class="text-xs font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted shrink-0">
              {{ sub.question_count }} 题
            </span>
          </div>
          <div class="flex items-center gap-1.5 flex-wrap pl-5 text-xs text-ink-muted dark:text-dark-ink-muted">
            <span v-if="sub.is_readonly" class="inline-flex items-center gap-1 truncate max-w-full">
              <Disc3 class="w-3 h-3 shrink-0" :stroke-width="1.5" aria-hidden="true" />
              <span class="truncate">
                {{ sub.source_meta?.cartridge_title || '卡带只读' }}
                <template v-if="sub.source_meta?.version"> v{{ sub.source_meta.version }}</template>
              </span>
            </span>
            <span v-else>个人</span>
            <span v-if="sub.subject_tag" class="opacity-60" aria-hidden="true">·</span>
            <span v-if="sub.subject_tag" class="font-mono text-ink-muted dark:text-dark-ink-muted">
              #{{ sub.subject_tag }}
            </span>
          </div>
        </div>

        <!-- 章节树 -->
        <div class="space-y-0.5">
          <div v-for="ch in sub.chapters" :key="String(ch.id)" class="space-y-0.5">
            <!-- 大章 -->
            <button
              type="button"
              class="w-full relative px-2.5 py-1.5 rounded-lg text-xs flex items-center justify-between gap-2 text-left transition-colors"
              :class="isChapterActive(ch, true)
                ? 'bg-surface-inset dark:bg-dark-surface-inset text-ink-primary dark:text-dark-ink-primary font-medium'
                : 'text-ink-primary dark:text-dark-ink-primary font-medium hover:bg-surface-inset/60 dark:hover:bg-dark-surface-inset/60'"
              :title="stripLeadingEmoji(ch.name)"
              @click="emit('click-top-chapter', ch, sub)"
            >
              <span
                v-if="isChapterActive(ch, true)"
                class="absolute left-0 top-1.5 bottom-1.5 w-[2px] rounded-full bg-accent dark:bg-accent-dark"
                aria-hidden="true"
              ></span>
              <span class="truncate">{{ stripLeadingEmoji(ch.name) }}</span>
              <span class="text-xs font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted shrink-0">
                {{ ch.question_count }}
              </span>
            </button>

            <!-- 小节 -->
            <div
              v-if="ch.sub_chapters && ch.sub_chapters.length"
              class="ml-3 pl-2.5 border-l border-border-subtle dark:border-dark-border-subtle space-y-0.5"
            >
              <button
                v-for="sch in ch.sub_chapters"
                :key="String(sch.id)"
                type="button"
                class="w-full relative px-2.5 py-1.5 rounded-lg text-xs flex items-center justify-between gap-2 text-left transition-colors"
                :class="String(selectedChapter?.id) === String(sch.id)
                  ? 'bg-surface-inset dark:bg-dark-surface-inset text-ink-primary dark:text-dark-ink-primary font-medium'
                  : 'text-ink-secondary dark:text-dark-ink-secondary hover:bg-surface-inset/60 dark:hover:bg-dark-surface-inset/60 hover:text-ink-primary dark:hover:text-dark-ink-primary'"
                :title="stripLeadingEmoji(sch.name)"
                @click="emit('select-chapter', sch, sub)"
              >
                <span
                  v-if="String(selectedChapter?.id) === String(sch.id)"
                  class="absolute left-0 top-1.5 bottom-1.5 w-[2px] rounded-full bg-accent dark:bg-accent-dark"
                  aria-hidden="true"
                ></span>
                <span class="truncate">{{ stripLeadingEmoji(sch.name) }}</span>
                <span
                  class="text-xs font-mono tabular-nums shrink-0"
                  :class="String(selectedChapter?.id) === String(sch.id)
                    ? 'text-ink-primary dark:text-dark-ink-primary'
                    : 'text-ink-muted dark:text-dark-ink-muted'"
                >
                  {{ filterKpsByImportance(sch.knowledge_points).length }}
                </span>
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { ref, computed, watch, onUnmounted } from 'vue'
import {
  BookMarked,
  Calculator,
  Check,
  ChevronDown,
  Cpu,
  Disc3,
  FlaskConical,
  Landmark,
  Languages,
  Layers,
  Search,
  Star,
  X,
} from 'lucide-vue-next'
import { stripLeadingEmoji } from '@/utils/choiceCheck'

const props = defineProps<{
  tree: any[]
  filteredTree: any[]
  selectedSubjectKey: string
  minImportance: number
  searchQuery: string
  searchFilteredKps: any[]
  selectedChapter: any | null
  activeKpId: string | number | null
  totalKpCount: number
  visibleOnMobile: boolean
  filterKpsByImportance: (kps: any[]) => any[]
}>()

const emit = defineEmits<{
  'select-subject': [key: string]
  'update:minImportance': [value: number]
  'update:searchQuery': [value: string]
  'select-kp-direct': [kp: any]
  'click-top-chapter': [chapter: any, subject: any]
  'select-chapter': [chapter: any, subject: any]
}>()

const subjectDrawerOpen = ref(false)

const importanceOptions = [
  { value: 0, label: '全部' },
  { value: 3, label: '3+' },
  { value: 4, label: '4+' },
  { value: 5, label: '5' },
]

function countSubjectKps(sub: any): number {
  let count = 0
  for (const ch of sub?.chapters || []) {
    for (const sch of ch.sub_chapters || []) {
      count += (sch.knowledge_points || []).length
    }
    count += (ch.direct_kps || []).length
  }
  return count
}

function resolveSubjectIcon(sub: any) {
  if (sub?.is_readonly) return Disc3
  const name = String(sub?.name || '')
  if (name.includes('数学')) return Calculator
  if (name.includes('化工')) return FlaskConical
  if (name.includes('英语')) return Languages
  if (name.includes('政治')) return Landmark
  if (name.includes('408') || name.includes('计算机')) return Cpu
  return BookMarked
}

const currentSubjectObj = computed(() => {
  if (!props.selectedSubjectKey) return null
  return props.tree.find(s => String(s.id) === props.selectedSubjectKey) || null
})

const currentSubjectLabel = computed(() => {
  if (!currentSubjectObj.value) return '全部学科 / 卡带'
  return stripLeadingEmoji(currentSubjectObj.value.name)
})

const currentSubjectLucide = computed(() => {
  if (!currentSubjectObj.value) return Layers
  return resolveSubjectIcon(currentSubjectObj.value)
})

const currentSubjectKpCount = computed(() => {
  if (!currentSubjectObj.value) return props.totalKpCount
  return countSubjectKps(currentSubjectObj.value)
})

function isChapterActive(ch: any, requireLeaf: boolean): boolean {
  if (String(props.selectedChapter?.id) !== String(ch.id)) return false
  if (requireLeaf && ch.sub_chapters?.length) return false
  return true
}

function pickSubject(key: string) {
  emit('select-subject', key)
  subjectDrawerOpen.value = false
}

function onWindowKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && subjectDrawerOpen.value) {
    subjectDrawerOpen.value = false
  }
}

watch(subjectDrawerOpen, (open) => {
  if (open) {
    window.addEventListener('keydown', onWindowKeydown)
  } else {
    window.removeEventListener('keydown', onWindowKeydown)
  }
})

onUnmounted(() => {
  window.removeEventListener('keydown', onWindowKeydown)
})
</script>

<style scoped>
.kt-dropdown-enter-active,
.kt-dropdown-leave-active {
  transition: opacity 0.14s ease, transform 0.14s cubic-bezier(0.16, 1, 0.3, 1);
}
.kt-dropdown-enter-from,
.kt-dropdown-leave-to {
  opacity: 0;
  transform: translateY(-4px) scale(0.985);
}
</style>
