<template>
  <!-- 移动端背景 Scrim -->
  <transition name="scrim">
    <div
      v-if="open"
      @click="emit('close')"
      class="fixed inset-0 bg-black/20 backdrop-blur-xs z-25 sm:hidden"
    ></div>
  </transition>

  <!-- 右侧板块错题复盘与动态挂接抽屉，盖在画布上，不压住顶栏 -->
  <transition name="apple-drawer">
    <div
      v-if="open"
      class="absolute inset-y-0 right-0 w-full sm:w-[480px] md:w-[540px] lg:w-[600px] bg-white/95 backdrop-blur-apple-deep border-l border-black/[0.08] shadow-apple-modal z-30 flex flex-col overflow-hidden"
    >
      <!-- 抽屉头部 (Apple Blur Header) -->
      <div class="p-4 sm:p-5 border-b border-black/[0.06] bg-apple-gray-50 shrink-0">
        <div class="flex items-start justify-between gap-3">
          <div class="space-y-1 min-w-0">
            <div class="flex items-center gap-1.5 text-xs text-apple-gray-500 font-medium truncate">
              <span class="truncate">{{ currentMapTitle }}</span>
              <span class="text-apple-gray-300">/</span>
              <span class="px-2 py-0.5 rounded-md bg-apple-blue/10 text-apple-blue font-bold text-[10px] shrink-0">
                {{ selectedNodeData?.node_type === 'knowledge_point' ? '考点板块' : '自定义板块' }}
              </span>
            </div>
            <h2 class="text-base sm:text-lg font-bold text-apple-gray-900 tracking-tight leading-snug break-words">
              <FormulaRenderer
                :content="selectedNodeData?.raw_text || selectedNodeData?.text || '板块详情'"
                :auto-normalize-bare-math="true"
              />
            </h2>
          </div>

          <button
            type="button"
            @click="emit('close')"
            class="w-7 h-7 rounded-full bg-black/[0.04] hover:bg-black/[0.08] text-apple-gray-500 hover:text-apple-gray-900 flex items-center justify-center transition-colors spring-press shrink-0"
            title="关闭抽屉"
          >
            <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.5">
              <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        <!-- 考点星级与考频 (若绑定了考点) -->
        <div
          v-if="drawerNodeDetail?.node_info.importance"
          class="flex items-center gap-2.5 mt-3 pt-2 border-t border-black/[0.04] text-xs"
        >
          <span class="inline-flex items-center gap-1 text-amber-600 font-semibold font-mono bg-amber-500/10 px-2 py-0.5 rounded-md">
            <svg class="w-3 h-3 text-amber-500 fill-amber-500" viewBox="0 0 20 20">
              <path d="M9.049 2.927c.3-.921 1.603-.921 1.902 0l1.07 3.292a1 1 0 00.95.69h3.462c.969 0 1.371 1.24.588 1.81l-2.8 2.034a1 1 0 00-.364 1.118l1.07 3.292c.3.921-.755 1.688-1.54 1.118l-2.8-2.034a1 1 0 00-1.175 0l-2.8 2.034c-.784.57-1.838-.197-1.539-1.118l1.07-3.292a1 1 0 00-.364-1.118L2.98 8.72c-.783-.57-.38-1.81.588-1.81h3.461a1 1 0 00.951-.69l1.07-3.292z" />
            </svg>
            重要度 {{ drawerNodeDetail.node_info.importance }}
          </span>
          <span v-if="drawerNodeDetail.node_info.frequency" class="px-2 py-0.5 rounded-md bg-apple-blue/10 text-apple-blue font-mono font-semibold">
            {{ drawerNodeDetail.node_info.frequency }} 次真题
          </span>
        </div>
      </div>

      <!-- 抽屉主体 -->
      <div class="flex-1 overflow-y-auto p-4 sm:p-5 space-y-4">
        <div v-if="loading" class="py-16 flex flex-col items-center justify-center gap-3">
          <div class="w-7 h-7 rounded-full border-2 border-apple-blue border-t-transparent animate-spin"></div>
          <span class="text-xs text-apple-gray-500">正在调阅板块错题与核心公式推导...</span>
        </div>

        <template v-else-if="drawerNodeDetail">
          <!-- 考点公式推导 -->
          <div
            v-if="drawerNodeDetail.node_info.core_formulas"
            class="p-4 rounded-2xl bg-apple-blue/[0.03] border border-apple-blue/15 space-y-2"
          >
            <div class="text-xs font-bold text-apple-gray-900 flex items-center gap-1.5">
              <svg class="w-4 h-4 text-apple-blue" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                <path stroke-linecap="round" stroke-linejoin="round" d="M4.745 3A23.933 23.933 0 003 12c0 3.183.62 6.22 1.745 9M19.5 3c.967 2.78 1.5 5.817 1.5 9s-.533 6.22-1.5 9M8.25 8.25l.412 1.648a3.75 3.75 0 003.676 2.852h0a3.75 3.75 0 003.676-2.852l.412-1.648" />
              </svg>
              <span>核心公式与必背结论</span>
            </div>
            <FormulaRenderer :content="drawerNodeDetail.node_info.core_formulas" />
          </div>

          <!-- 出题人风格避坑 -->
          <div
            v-if="drawerNodeDetail.node_info.examiner_style"
            class="p-4 rounded-2xl bg-amber-500/[0.06] border border-amber-500/20 space-y-1.5"
          >
            <div class="text-xs font-bold text-amber-800 flex items-center gap-1.5">
              <svg class="w-4 h-4 text-amber-600" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126zM12 15.75h.007v.008H12v-.008z" />
              </svg>
              <span>出题人风格与避坑要诀</span>
            </div>
            <div class="text-xs sm:text-sm text-apple-gray-800 leading-relaxed">
              <FormulaRenderer :content="drawerNodeDetail.node_info.examiner_style" />
            </div>
          </div>

          <!-- 错题关联概况与「+ 连接错题」 -->
          <div class="flex items-center justify-between pt-1">
            <div class="flex items-center gap-2">
              <span class="font-bold text-sm text-apple-gray-900 tracking-tight">本板块挂接错题</span>
              <span
                class="px-2 py-0.5 rounded-full text-xs font-mono font-semibold"
                :class="drawerNodeDetail.unresolved_count > 0 ? 'bg-rose-500/10 text-rose-600' : 'bg-emerald-500/10 text-emerald-600'"
              >
                {{ drawerNodeDetail.total }} 道 ({{ drawerNodeDetail.unresolved_count }} 题待攻克)
              </span>
            </div>

            <button
              type="button"
              @click="emit('open-link-modal')"
              class="px-2.5 py-1 rounded-xl bg-apple-blue text-white hover:bg-apple-blue-hover text-xs font-semibold transition-all shadow-apple-sm spring-press flex items-center gap-1"
            >
              <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.5">
                <path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
              </svg>
              <span>连接错题</span>
            </button>
          </div>

          <!-- 暂无错题状态 -->
          <div
            v-if="drawerNodeDetail.mistakes.length === 0"
            class="p-8 text-center rounded-2xl bg-black/[0.02] border border-dashed border-black/[0.08] space-y-2"
          >
            <div class="w-10 h-10 mx-auto rounded-full bg-black/[0.04] flex items-center justify-center text-apple-gray-400">
              <svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.8">
                <path stroke-linecap="round" stroke-linejoin="round" d="M12 6.042A8.967 8.967 0 006 3.75c-1.052 0-2.062.18-3 .512v14.25A8.987 8.987 0 016 18c2.305 0 4.408.867 6 2.292m0-14.25a8.966 8.966 0 016-2.292c1.052 0 2.062.18 3 .512v14.25A8.987 8.987 0 0018 18a8.967 8.967 0 00-6 2.292m0-14.25v14.25" />
              </svg>
            </div>
            <p class="text-xs sm:text-sm font-semibold text-apple-gray-800">当前板块暂无挂接错题</p>
            <p class="text-xs text-apple-gray-500">点击右上角“连接错题”，把相关错题归纳至本板块</p>
          </div>

          <!-- 错题卡片列表 -->
          <div v-else class="space-y-3">
            <div
              v-for="m in drawerNodeDetail.mistakes"
              :key="m.id"
              class="p-4 rounded-2xl bg-white border transition-all space-y-3 shadow-apple-sm hover:shadow-apple-card"
              :class="m.is_resolved ? 'border-emerald-500/20 bg-emerald-500/[0.02]' : 'border-black/[0.06] hover:border-black/[0.12]'"
            >
              <div class="flex items-center justify-between gap-2 border-b border-black/[0.04] pb-2 text-xs">
                <div class="flex items-center gap-1.5 flex-wrap">
                  <span
                    class="px-2 py-0.5 rounded-md font-semibold font-mono text-[11px]"
                    :class="getMasteryBadgeClass(m.mastery_level)"
                  >
                    {{ m.mastery_level_display }}
                  </span>
                  <span class="px-2 py-0.5 rounded-md bg-black/[0.04] text-apple-gray-700 font-medium text-[11px]">
                    {{ m.error_reason_type_display }}
                  </span>
                  <span v-if="paperLabel(m.question)" class="px-2 py-0.5 rounded-md bg-indigo-500/10 text-indigo-700 font-medium text-[11px]">
                    {{ paperLabel(m.question) }}
                  </span>
                  <span v-if="m.is_starred" class="inline-flex items-center gap-0.5 text-amber-500 font-bold text-[11px]">
                    <svg class="w-3 h-3 fill-amber-500" viewBox="0 0 20 20">
                      <path d="M9.049 2.927c.3-.921 1.603-.921 1.902 0l1.07 3.292a1 1 0 00.95.69h3.462c.969 0 1.371 1.24.588 1.81l-2.8 2.034a1 1 0 00-.364 1.118l1.07 3.292c.3.921-.755 1.688-1.54 1.118l-2.8-2.034a1 1 0 00-1.175 0l-2.8 2.034c-.784.57-1.838-.197-1.539-1.118l1.07-3.292a1 1 0 00-.364-1.118L2.98 8.72c-.783-.57-.38-1.81.588-1.81h3.461a1 1 0 00.951-.69l1.07-3.292z" />
                    </svg>
                    重点
                  </span>
                  <span v-if="m.is_resolved" class="inline-flex items-center gap-0.5 text-emerald-600 font-bold text-[11px]">
                    <svg class="w-3 h-3 text-emerald-600" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.5">
                      <path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5" />
                    </svg>
                    已攻克
                  </span>
                </div>

                <span class="text-[11px] text-apple-gray-400 font-mono">
                  做错 {{ m.error_count }} 次 · 复习 {{ m.review_count }} 次
                </span>
              </div>

              <!-- 题干 -->
              <div class="text-xs sm:text-sm text-apple-gray-800 leading-relaxed max-h-48 overflow-y-auto pr-1">
                <FormulaRenderer :content="getMistakeContent(m)" />
              </div>

              <!-- 错误复盘与避坑心得 -->
              <div
                v-if="m.my_mistake_detail || m.takeaway_notes"
                class="p-3 rounded-xl bg-amber-500/[0.05] border border-amber-500/15 space-y-1.5 text-xs text-apple-gray-800"
              >
                <div v-if="m.my_mistake_detail">
                  <span class="font-bold text-amber-800">思路复盘：</span>
                  <FormulaRenderer :content="m.my_mistake_detail" />
                </div>
                <div v-if="m.takeaway_notes" class="pt-1 border-t border-amber-500/10">
                  <span class="font-bold text-emerald-800">避坑要诀：</span>
                  <FormulaRenderer :content="m.takeaway_notes" />
                </div>
              </div>

              <!-- 操作栏 -->
              <div class="flex items-center justify-between pt-1 border-t border-black/[0.04] text-xs">
                <div class="flex items-center gap-1.5 flex-wrap">
                  <router-link
                    :to="m.question?.id ? `/questions/${m.question.id}` : `/mistakes/${m.id}`"
                    target="_blank"
                    class="px-2.5 py-1 rounded-lg bg-apple-blue/10 hover:bg-apple-blue/20 text-apple-blue font-semibold spring-press flex items-center gap-1"
                    title="在新标签页中打开题目进行做题练习"
                  >
                    <span>{{ m.question?.id ? '做真题' : '看错题' }}</span>
                    <span class="text-[10px]">↗</span>
                  </router-link>
                  <button
                    type="button"
                    @click="emit('review-mistake', m)"
                    class="px-2.5 py-1 rounded-lg bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-700 font-semibold spring-press flex items-center gap-1"
                    title="复习打卡"
                  >
                    <svg class="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.5">
                      <path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5" />
                    </svg>
                    <span>打卡</span>
                  </button>
                  <button
                    type="button"
                    @click="emit('toggle-star', m)"
                    class="px-2 py-1 rounded-lg hover:bg-black/[0.05] text-apple-gray-600 spring-press flex items-center gap-1"
                  >
                    <svg class="w-3.5 h-3.5" :class="m.is_starred ? 'text-amber-500 fill-amber-500' : 'text-apple-gray-400'" viewBox="0 0 20 20" fill="currentColor">
                      <path d="M9.049 2.927c.3-.921 1.603-.921 1.902 0l1.07 3.292a1 1 0 00.95.69h3.462c.969 0 1.371 1.24.588 1.81l-2.8 2.034a1 1 0 00-.364 1.118l1.07 3.292c.3.921-.755 1.688-1.54 1.118l-2.8-2.034a1 1 0 00-1.175 0l-2.8 2.034c-.784.57-1.838-.197-1.539-1.118l1.07-3.292a1 1 0 00-.364-1.118L2.98 8.72c-.783-.57-.38-1.81.588-1.81h3.461a1 1 0 00.951-.69l1.07-3.292z" />
                    </svg>
                    <span>{{ m.is_starred ? '已标星' : '标星' }}</span>
                  </button>
                  <button
                    type="button"
                    @click="emit('toggle-resolve', m)"
                    class="px-2 py-1 rounded-lg hover:bg-black/[0.05] text-apple-gray-600 spring-press flex items-center gap-1"
                  >
                    <svg class="w-3.5 h-3.5 text-apple-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                      <path stroke-linecap="round" stroke-linejoin="round" d="M3 3v1.5M3 21v-6m0 0l2.77-.693a9 9 0 016.208.682l.108.054a9 9 0 006.086.71l3.114-.732a1.5 1.5 0 001.142-1.455V5.592a1.5 1.5 0 00-1.142-1.455l-3.114.732a9 9 0 01-6.086-.71l-.108-.054a9 9 0 00-6.208-.682L3 4.5M3 15V4.5" />
                    </svg>
                    <span>{{ m.is_resolved ? '待复习' : '攻克' }}</span>
                  </button>
                </div>

                <button
                  type="button"
                  @click="emit('unlink-mistake', m.id)"
                  class="text-xs text-rose-500 hover:text-rose-700 font-medium spring-press"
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
import type { MindMapNodeDetailResponse, MistakeRecord } from '@/types'
import { paperLabel } from '@/utils/paper'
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
/* Apple 空间对称弹簧抽屉过渡 */
.apple-drawer-enter-active,
.apple-drawer-leave-active {
  transition: transform 0.32s cubic-bezier(0.16, 1, 0.3, 1), opacity 0.28s ease;
  will-change: transform, opacity;
}
.apple-drawer-enter-from,
.apple-drawer-leave-to {
  transform: translateX(100%);
  opacity: 0.5;
}
.apple-drawer-enter-to,
.apple-drawer-leave-from {
  transform: translateX(0);
  opacity: 1;
}
</style>
