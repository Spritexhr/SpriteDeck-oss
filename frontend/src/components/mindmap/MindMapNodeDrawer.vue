<template>
  <!-- 移动端背景 Scrim -->
  <transition name="scrim">
    <div
      v-if="open"
      @click="emit('close')"
      class="fixed inset-0 bg-ink-primary/25 dark:bg-black/45 z-25 sm:hidden"
    ></div>
  </transition>

  <!-- 右侧板块错题复盘与动态挂接抽屉（Claude Warm Paper 亮暗双模） -->
  <transition name="apple-drawer">
    <div
      v-if="open"
      class="absolute inset-y-0 right-0 w-full sm:w-[480px] md:w-[540px] lg:w-[600px] bg-surface-card dark:bg-dark-surface-card border-l border-border-subtle dark:border-dark-border-subtle shadow-overlay-light dark:shadow-overlay-dark z-30 flex flex-col overflow-hidden"
    >
      <!-- 抽屉头部 -->
      <div class="p-4 sm:p-5 border-b border-border-subtle dark:border-dark-border-subtle bg-surface-canvas dark:bg-dark-surface-sidebar shrink-0">
        <div class="flex items-start justify-between gap-3">
          <div class="space-y-1.5 min-w-0">
            <div class="flex items-center gap-1.5 text-xs text-ink-muted dark:text-dark-ink-muted truncate">
              <span class="truncate">{{ currentMapTitle }}</span>
              <span>/</span>
              <span class="px-2 py-0.5 rounded-md bg-surface-inset dark:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary border border-border-subtle dark:border-dark-border-subtle font-medium shrink-0">
                {{ selectedNodeData?.node_type === 'knowledge_point' ? '考点板块' : '自定义板块' }}
              </span>
            </div>
            <h2 class="font-serif text-lg sm:text-xl font-medium text-ink-primary dark:text-dark-ink-primary tracking-tight leading-snug break-words">
              <FormulaRenderer
                :content="selectedNodeData?.raw_text || selectedNodeData?.text || '板块详情'"
                :auto-normalize-bare-math="true"
              />
            </h2>
          </div>

          <button
            type="button"
            @click="emit('close')"
            class="w-7 h-7 rounded-lg hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary flex items-center justify-center transition-colors spring-press shrink-0"
            title="关闭抽屉"
            aria-label="关闭抽屉"
          >
            <X class="w-4 h-4" :stroke-width="1.75" aria-hidden="true" />
          </button>
        </div>

        <!-- 考点星级与考频 (若绑定了考点) -->
        <div
          v-if="drawerNodeDetail?.node_info.importance"
          class="flex items-center gap-2 mt-3 pt-3 border-t border-border-subtle dark:border-dark-border-subtle text-xs"
        >
          <span class="inline-flex items-center gap-1 text-status-draft-text dark:text-dark-status-draft-text font-medium font-mono bg-status-draft-bg dark:bg-dark-status-draft-bg border border-status-draft-border dark:border-dark-status-draft-border px-2 py-0.5 rounded-md tabular-nums">
            <Star class="w-3 h-3 fill-current" :stroke-width="1.5" aria-hidden="true" />
            重要度 {{ drawerNodeDetail.node_info.importance }}
          </span>
          <span
            v-if="drawerNodeDetail.node_info.frequency"
            class="px-2 py-0.5 rounded-md bg-surface-inset dark:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary border border-border-subtle dark:border-dark-border-subtle font-mono font-medium tabular-nums"
          >
            {{ drawerNodeDetail.node_info.frequency }} 次真题
          </span>
        </div>
      </div>

      <!-- 抽屉主体 -->
      <div class="flex-1 overflow-y-auto p-4 sm:p-5 space-y-4">
        <div v-if="loading" class="py-16 flex flex-col items-center justify-center gap-3">
          <div class="w-6 h-6 rounded-full border-2 border-accent dark:border-accent-dark border-t-transparent animate-spin"></div>
          <span class="text-xs text-ink-secondary dark:text-dark-ink-secondary">正在调阅板块错题与核心公式推导...</span>
        </div>

        <template v-else-if="drawerNodeDetail">
          <!-- 考点公式推导 -->
          <div
            v-if="drawerNodeDetail.node_info.core_formulas"
            class="p-4 rounded-xl bg-surface-canvas dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle space-y-2"
          >
            <div class="text-xs font-semibold text-ink-primary dark:text-dark-ink-primary flex items-center gap-1.5">
              <Sigma class="w-4 h-4 text-ink-secondary dark:text-dark-ink-secondary" :stroke-width="1.5" aria-hidden="true" />
              <span>核心公式与必背结论</span>
            </div>
            <div class="text-sm text-ink-primary dark:text-dark-ink-primary">
              <FormulaRenderer :content="drawerNodeDetail.node_info.core_formulas" />
            </div>
          </div>

          <!-- 出题人风格避坑（Claude 陶土左竖线引文风格） -->
          <div
            v-if="drawerNodeDetail.node_info.examiner_style"
            class="p-4 rounded-xl bg-accent-subtle/60 dark:bg-accent-dark-subtle/50 border border-border-subtle dark:border-dark-border-subtle border-l-2 border-l-accent dark:border-l-accent-dark space-y-1.5"
          >
            <div class="text-xs font-semibold text-accent dark:text-accent-dark flex items-center gap-1.5">
              <AlertTriangle class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
              <span>出题人风格与避坑要诀</span>
            </div>
            <div class="text-xs sm:text-sm text-ink-primary dark:text-dark-ink-primary leading-relaxed">
              <FormulaRenderer :content="drawerNodeDetail.node_info.examiner_style" />
            </div>
          </div>

          <!-- 错题关联概况与「+ 连接错题」 -->
          <div class="flex items-center justify-between pt-2 gap-2">
            <div class="flex items-center gap-2 min-w-0">
              <span class="font-semibold text-sm text-ink-primary dark:text-dark-ink-primary tracking-tight">本板块挂接错题</span>
              <span
                class="px-2 py-0.5 rounded-md text-xs font-mono font-medium tabular-nums shrink-0"
                :class="drawerNodeDetail.unresolved_count > 0
                  ? 'bg-accent-subtle dark:bg-accent-dark-subtle text-accent dark:text-accent-dark'
                  : 'bg-status-mounted-bg dark:bg-dark-status-mounted-bg text-status-mounted-text dark:text-dark-status-mounted-text'"
              >
                {{ drawerNodeDetail.total }} 道 · {{ drawerNodeDetail.unresolved_count }} 待攻克
              </span>
            </div>

            <button
              type="button"
              @click="emit('open-link-modal')"
              class="px-3 py-1.5 rounded-lg bg-ink-primary hover:bg-btn-primary-hover text-surface-canvas dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover dark:text-dark-surface-sidebar text-xs font-medium transition-colors spring-press flex items-center gap-1 shrink-0"
            >
              <Plus class="w-3.5 h-3.5" :stroke-width="1.75" aria-hidden="true" />
              <span>连接错题</span>
            </button>
          </div>

          <!-- 暂无错题状态 -->
          <div
            v-if="drawerNodeDetail.mistakes.length === 0"
            class="p-8 text-center rounded-xl bg-surface-canvas/60 dark:bg-dark-surface-canvas/40 border border-dashed border-border-strong dark:border-dark-border-strong space-y-2"
          >
            <div class="w-9 h-9 mx-auto rounded-lg bg-surface-inset dark:bg-dark-surface-inset flex items-center justify-center text-ink-secondary dark:text-dark-ink-secondary">
              <BookOpen class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
            </div>
            <p class="text-sm font-medium text-ink-primary dark:text-dark-ink-primary">当前板块暂无挂接错题</p>
            <p class="text-xs text-ink-muted dark:text-dark-ink-muted">点击右上角“连接错题”，把相关错题归纳至本板块</p>
          </div>

          <!-- 错题卡片列表 -->
          <div v-else class="space-y-3">
            <div
              v-for="m in drawerNodeDetail.mistakes"
              :key="m.id"
              class="p-4 rounded-xl border transition-colors space-y-3"
              :class="m.is_resolved
                ? 'border-status-mounted-border dark:border-dark-status-mounted-border bg-status-mounted-bg/50 dark:bg-dark-status-mounted-bg'
                : 'bg-surface-card dark:bg-dark-surface-card border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong'"
            >
              <div class="flex items-center justify-between gap-2 border-b border-border-subtle dark:border-dark-border-subtle pb-2.5 text-xs">
                <div class="flex items-center gap-1.5 flex-wrap">
                  <span
                    class="px-2 py-0.5 rounded-md font-medium font-mono text-xs"
                    :class="getMasteryBadgeClass(m.mastery_level)"
                  >
                    {{ stripLeadingEmoji(m.mastery_level_display) }}
                  </span>
                  <span class="px-2 py-0.5 rounded-md bg-surface-inset dark:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary font-medium text-xs">
                    {{ stripLeadingEmoji(m.error_reason_type_display) }}
                  </span>
                  <span
                    v-if="paperLabel(m.question)"
                    class="px-2 py-0.5 rounded-md bg-surface-inset dark:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary border border-border-subtle dark:border-dark-border-subtle font-medium text-xs"
                  >
                    {{ paperLabel(m.question) }}
                  </span>
                  <span v-if="m.is_starred" class="inline-flex items-center gap-0.5 text-status-draft-text dark:text-dark-status-draft-text font-medium text-xs">
                    <Star class="w-3 h-3 fill-current" :stroke-width="1.5" aria-hidden="true" />
                    重点
                  </span>
                  <span v-if="m.is_resolved" class="inline-flex items-center gap-0.5 text-status-mounted-text dark:text-dark-status-mounted-text font-medium text-xs">
                    <Check class="w-3 h-3" :stroke-width="2" aria-hidden="true" />
                    已攻克
                  </span>
                </div>

                <span class="text-xs text-ink-muted dark:text-dark-ink-muted font-mono tabular-nums shrink-0">
                  错 {{ m.error_count }} · 复 {{ m.review_count }}
                </span>
              </div>

              <!-- 题干 -->
              <div class="text-xs sm:text-sm text-ink-primary dark:text-dark-ink-primary leading-relaxed max-h-48 overflow-y-auto pr-1">
                <FormulaRenderer :content="getMistakeContent(m)" />
              </div>

              <!-- 错误复盘与避坑心得 -->
              <div
                v-if="m.my_mistake_detail || m.takeaway_notes"
                class="p-3 rounded-lg bg-surface-canvas dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle border-l-2 border-l-accent dark:border-l-accent-dark space-y-2 text-xs text-ink-primary dark:text-dark-ink-primary"
              >
                <div v-if="m.my_mistake_detail">
                  <span class="font-semibold text-status-draft-text dark:text-dark-status-draft-text">思路复盘：</span>
                  <FormulaRenderer :content="m.my_mistake_detail" />
                </div>
                <div v-if="m.takeaway_notes" class="pt-1.5 border-t border-border-subtle dark:border-dark-border-subtle">
                  <span class="font-semibold text-status-mounted-text dark:text-dark-status-mounted-text">避坑要诀：</span>
                  <FormulaRenderer :content="m.takeaway_notes" />
                </div>
              </div>

              <!-- 操作栏 -->
              <div class="flex items-center justify-between pt-2 border-t border-border-subtle dark:border-dark-border-subtle text-xs gap-2">
                <div class="flex items-center gap-1 flex-wrap">
                  <router-link
                    :to="m.question?.id ? `/questions/${m.question.id}` : `/mistakes/${m.id}`"
                    target="_blank"
                    class="px-2.5 py-1 rounded-md bg-surface-inset dark:bg-dark-surface-inset hover:bg-border-subtle dark:hover:bg-dark-border-strong/50 text-ink-primary dark:text-dark-ink-primary font-medium spring-press inline-flex items-center gap-1 transition-colors"
                    title="在新标签页中打开题目进行做题练习"
                  >
                    <span>{{ m.question?.id ? '做真题' : '看错题' }}</span>
                    <ArrowUpRight class="w-3 h-3 text-ink-muted dark:text-dark-ink-muted" :stroke-width="1.5" aria-hidden="true" />
                  </router-link>
                  <button
                    type="button"
                    @click="emit('review-mistake', m)"
                    class="px-2.5 py-1 rounded-md bg-status-mounted-bg dark:bg-dark-status-mounted-bg hover:opacity-85 text-status-mounted-text dark:text-dark-status-mounted-text border border-status-mounted-border dark:border-dark-status-mounted-border font-medium spring-press flex items-center gap-1 transition-opacity"
                    title="复习打卡"
                  >
                    <Check class="w-3 h-3" :stroke-width="2" aria-hidden="true" />
                    <span>打卡</span>
                  </button>
                  <button
                    type="button"
                    @click="emit('toggle-star', m)"
                    class="px-2 py-1 rounded-md hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary spring-press flex items-center gap-1 transition-colors"
                  >
                    <Star
                      class="w-3.5 h-3.5"
                      :class="m.is_starred ? 'text-status-draft-text dark:text-dark-status-draft-text fill-current' : 'text-ink-muted dark:text-dark-ink-muted'"
                      :stroke-width="1.5"
                      aria-hidden="true"
                    />
                    <span>{{ m.is_starred ? '已标星' : '标星' }}</span>
                  </button>
                  <button
                    type="button"
                    @click="emit('toggle-resolve', m)"
                    class="px-2 py-1 rounded-md hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary spring-press flex items-center gap-1 transition-colors"
                  >
                    <Flag class="w-3.5 h-3.5 text-ink-muted dark:text-dark-ink-muted" :stroke-width="1.5" aria-hidden="true" />
                    <span>{{ m.is_resolved ? '待复习' : '攻克' }}</span>
                  </button>
                </div>

                <button
                  type="button"
                  @click="emit('unlink-mistake', m.id)"
                  class="text-xs text-danger-text dark:text-dark-danger-text hover:underline font-medium spring-press shrink-0"
                  title="从当前板块中解除关联"
                >
                  解除连接
                </button>
              </div>
            </div>
          </div>
        </template>
      </div>
    </div>
  </transition>
</template>

<script setup lang="ts">
import {
  AlertTriangle,
  ArrowUpRight,
  BookOpen,
  Check,
  Flag,
  Plus,
  Sigma,
  Star,
  X,
} from 'lucide-vue-next'
import type { MindMapNodeDetailResponse, MistakeRecord } from '@/types'
import { paperLabel } from '@/utils/paper'
import { stripLeadingEmoji } from '@/utils/choiceCheck'
import { getMasteryBadgeClass, getMistakeContent } from '@/utils/mindmapFormat'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'

defineProps<{
  open: boolean
  loading: boolean
  currentMapTitle: string
  selectedNodeData: any
  drawerNodeDetail: MindMapNodeDetailResponse | null
}>()

const emit = defineEmits<{
  close: []
  'open-link-modal': []
  'review-mistake': [mistake: MistakeRecord]
  'toggle-star': [mistake: MistakeRecord]
  'toggle-resolve': [mistake: MistakeRecord]
  'unlink-mistake': [mistakeId: number]
}>()
</script>

<style scoped>
/* 抽屉平滑滑入过渡 */
.apple-drawer-enter-active,
.apple-drawer-leave-active {
  transition: transform 0.28s cubic-bezier(0.16, 1, 0.3, 1), opacity 0.22s ease;
  will-change: transform, opacity;
}
.apple-drawer-enter-from,
.apple-drawer-leave-to {
  transform: translateX(100%);
  opacity: 0.6;
}
.apple-drawer-enter-to,
.apple-drawer-leave-from {
  transform: translateX(0);
  opacity: 1;
}
</style>
