<template>
  <!-- 外观与结构可视化配置面板（Claude Warm Paper 亮暗双模 Popover） -->
  <div class="relative">
    <button
      type="button"
      @click="open = !open"
      class="h-8 px-2.5 rounded-lg border text-xs font-medium transition-colors spring-press flex items-center gap-1.5"
      :class="open
        ? 'bg-accent-subtle dark:bg-accent-dark-subtle border-accent/40 dark:border-accent-dark/40 text-accent dark:text-accent-dark'
        : 'bg-surface-card dark:bg-dark-surface-card hover:bg-surface-inset dark:hover:bg-dark-surface-inset border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary'"
      title="切换导图主题风格、布局结构与连线脉络"
    >
      <!-- 当前主题双色圆点预览 -->
      <span class="flex items-center -space-x-1">
        <span
          class="w-2.5 h-2.5 rounded-full border border-surface-card dark:border-dark-surface-card"
          :style="{ backgroundColor: activeThemeMeta.preview.root }"
        ></span>
        <span
          class="w-2.5 h-2.5 rounded-full border border-surface-card dark:border-dark-surface-card"
          :style="{ backgroundColor: activeThemeMeta.preview.lines[1] || activeThemeMeta.preview.root }"
        ></span>
      </span>
      <span>外观</span>
      <ChevronDown
        class="w-3.5 h-3.5 text-ink-muted dark:text-dark-ink-muted transition-transform duration-200"
        :class="open ? 'rotate-180' : ''"
        :stroke-width="1.5"
        aria-hidden="true"
      />
    </button>

    <!-- 点击外部关闭遮罩 -->
    <div v-if="open" @click="open = false" class="fixed inset-0 z-30"></div>

    <!-- 弹出面板 -->
    <transition name="popover">
      <div
        v-if="open"
        class="absolute right-0 mt-2 w-[328px] rounded-xl bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong shadow-overlay-light dark:shadow-overlay-dark p-4 z-40 space-y-4 text-xs select-none"
      >
        <!-- 1. 视觉主题色卡 -->
        <div class="space-y-2">
          <div class="flex items-center justify-between">
            <span class="font-semibold text-ink-primary dark:text-dark-ink-primary">视觉主题</span>
            <span class="text-xs text-ink-muted dark:text-dark-ink-muted">{{ activeThemeMeta.name }}</span>
          </div>

          <div class="grid grid-cols-2 gap-2">
            <button
              v-for="theme in MINDMAP_THEMES"
              :key="theme.id"
              type="button"
              @click="emit('change-theme', theme.id)"
              class="group text-left p-2 rounded-lg border transition-colors spring-press space-y-1.5"
              :class="currentTheme === theme.id
                ? 'border-accent dark:border-accent-dark bg-accent-subtle dark:bg-accent-dark-subtle'
                : 'border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong bg-surface-canvas/60 dark:bg-dark-surface-canvas/50'"
            >
              <!-- 微缩导图可视化示意 -->
              <div
                class="h-11 rounded-md border px-2 flex items-center justify-between overflow-hidden relative"
                :style="{
                  backgroundColor: theme.preview.bg,
                  borderColor: theme.isDark ? 'rgba(255,255,255,0.12)' : 'rgba(20,20,19,0.08)',
                }"
              >
                <span
                  class="w-7 h-4 rounded shrink-0"
                  :style="{ backgroundColor: theme.preview.root }"
                ></span>

                <!-- 贝塞尔曲线微缩连线 -->
                <svg class="w-5 h-9 shrink-0" viewBox="0 0 20 36" fill="none">
                  <path d="M0 18 C 8 18, 10 7, 20 7" :stroke="theme.preview.lines[0]" stroke-width="1.6" stroke-linecap="round" />
                  <path d="M0 18 C 9 18, 11 18, 20 18" :stroke="theme.preview.lines[1]" stroke-width="1.6" stroke-linecap="round" />
                  <path d="M0 18 C 8 18, 10 29, 20 29" :stroke="theme.preview.lines[2]" stroke-width="1.6" stroke-linecap="round" />
                </svg>

                <div class="flex flex-col gap-1.5 flex-1">
                  <span
                    v-for="(lineColor, idx) in theme.preview.lines.slice(0, 3)"
                    :key="idx"
                    class="h-2 rounded-sm block"
                    :style="theme.preview.useLineStyle
                      ? { backgroundColor: 'transparent', borderBottom: `1.5px solid ${lineColor}` }
                      : { backgroundColor: theme.preview.node, border: `1px solid ${theme.preview.border}` }"
                  ></span>
                </div>
              </div>

              <div class="flex items-center justify-between gap-1 px-0.5">
                <div class="min-w-0">
                  <div
                    class="font-medium text-xs truncate"
                    :class="currentTheme === theme.id
                      ? 'text-accent dark:text-accent-dark'
                      : 'text-ink-primary dark:text-dark-ink-primary'"
                  >
                    {{ theme.name }}
                  </div>
                  <div class="text-[11px] text-ink-muted dark:text-dark-ink-muted truncate">{{ theme.subtitle }}</div>
                </div>
                <span
                  v-if="currentTheme === theme.id"
                  class="w-4 h-4 rounded-full bg-accent dark:bg-accent-dark text-white dark:text-dark-surface-sidebar flex items-center justify-center shrink-0"
                >
                  <Check class="w-2.5 h-2.5" :stroke-width="3" aria-hidden="true" />
                </span>
              </div>
            </button>
          </div>
        </div>

        <div class="h-[1px] bg-border-subtle dark:bg-dark-border-subtle"></div>

        <!-- 2. 结构布局 -->
        <div class="space-y-2">
          <span class="font-semibold text-ink-primary dark:text-dark-ink-primary block">结构布局</span>
          <div class="grid grid-cols-2 gap-1.5">
            <button
              v-for="item in MINDMAP_LAYOUT_OPTIONS"
              :key="item.id"
              type="button"
              @click="emit('change-layout', item.id)"
              class="px-2.5 py-2 rounded-lg border text-left transition-colors spring-press flex items-center gap-2"
              :class="currentLayout === item.id
                ? 'border-accent dark:border-accent-dark bg-accent-subtle dark:bg-accent-dark-subtle text-accent dark:text-accent-dark font-medium'
                : 'border-border-subtle dark:border-dark-border-subtle hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary'"
              :title="item.description"
            >
              <svg class="w-4 h-4 shrink-0 opacity-85" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5">
                <template v-if="item.id === 'logicalStructure'">
                  <rect x="2" y="8" width="5" height="4" rx="1" />
                  <path d="M7 10h3m0 0V5h3m-3 5v5h3" stroke-linecap="round" />
                  <rect x="13" y="3.5" width="5" height="3" rx="0.8" />
                  <rect x="13" y="13.5" width="5" height="3" rx="0.8" />
                </template>
                <template v-else-if="item.id === 'mindMap'">
                  <rect x="7.5" y="8" width="5" height="4" rx="1" />
                  <path d="M7.5 10H5V6H3m2 4v4H3m9.5-4H15V6h2m-2 4v4h2" stroke-linecap="round" />
                </template>
                <template v-else-if="item.id === 'catalogOrganization'">
                  <rect x="7" y="2.5" width="6" height="3.5" rx="1" />
                  <path d="M10 6v3M4 9h12M4 9v6h2m10-6v6h-2" stroke-linecap="round" />
                </template>
                <template v-else>
                  <rect x="7.5" y="2.5" width="5" height="3.5" rx="1" />
                  <path d="M10 6v3M4.5 9h11M4.5 9v3m11-3v3" stroke-linecap="round" />
                  <rect x="2.5" y="12" width="4" height="3.5" rx="0.8" />
                  <rect x="13.5" y="12" width="4" height="3.5" rx="0.8" />
                </template>
              </svg>
              <span class="truncate">{{ item.label }}</span>
            </button>
          </div>
        </div>

        <div class="h-[1px] bg-border-subtle dark:bg-dark-border-subtle"></div>

        <!-- 3. 连线风格与彩虹脉络 -->
        <div class="space-y-3">
          <div class="flex items-center justify-between gap-2">
            <span class="font-medium text-ink-primary dark:text-dark-ink-primary">连线风格</span>
            <div class="inline-flex items-center p-0.5 rounded-lg bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle">
              <button
                type="button"
                @click="emit('change-line-style', 'curve')"
                class="px-2.5 py-1 rounded-md text-xs font-medium transition-colors"
                :class="currentLineStyle === 'curve'
                  ? 'bg-surface-card dark:bg-dark-surface-card text-ink-primary dark:text-dark-ink-primary'
                  : 'text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary'"
              >
                曲线
              </button>
              <button
                type="button"
                @click="emit('change-line-style', 'straight')"
                class="px-2.5 py-1 rounded-md text-xs font-medium transition-colors"
                :class="currentLineStyle === 'straight'
                  ? 'bg-surface-card dark:bg-dark-surface-card text-ink-primary dark:text-dark-ink-primary'
                  : 'text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary'"
              >
                折线
              </button>
            </div>
          </div>

          <div class="flex items-center justify-between gap-3">
            <div class="min-w-0">
              <div class="font-medium text-ink-primary dark:text-dark-ink-primary">分支彩虹脉络</div>
              <div class="text-[11px] text-ink-muted dark:text-dark-ink-muted">按主分支分色，区分知识板块</div>
            </div>
            <button
              type="button"
              role="switch"
              :aria-checked="rainbowLinesEnabled"
              @click="emit('toggle-rainbow', !rainbowLinesEnabled)"
              class="w-9 h-5 rounded-full transition-colors relative shrink-0 spring-press"
              :class="rainbowLinesEnabled
                ? 'bg-accent dark:bg-accent-dark'
                : 'bg-border-strong dark:bg-dark-border-strong'"
            >
              <span
                class="block w-4 h-4 rounded-full bg-white shadow-xs transition-transform duration-200 absolute top-0.5 left-0.5"
                :class="rainbowLinesEnabled ? 'translate-x-4' : 'translate-x-0'"
              ></span>
            </button>
          </div>
        </div>
      </div>
    </transition>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { Check, ChevronDown } from 'lucide-vue-next'
import {
  MINDMAP_LAYOUT_OPTIONS,
  MINDMAP_THEMES,
  getMindMapThemeMeta,
  type MindMapLayoutId,
  type MindMapLineStyle,
  type MindMapThemeId,
} from '@/utils/mindmapThemes'

const props = defineProps<{
  currentTheme: MindMapThemeId
  currentLayout: MindMapLayoutId
  currentLineStyle: MindMapLineStyle
  rainbowLinesEnabled: boolean
}>()

const emit = defineEmits<{
  'change-theme': [themeId: MindMapThemeId]
  'change-layout': [layoutId: MindMapLayoutId]
  'change-line-style': [lineStyle: MindMapLineStyle]
  'toggle-rainbow': [enabled: boolean]
}>()

const open = ref(false)
const activeThemeMeta = computed(() => getMindMapThemeMeta(props.currentTheme))
</script>

<style scoped>
.popover-enter-active,
.popover-leave-active {
  transition: transform 0.18s cubic-bezier(0.16, 1, 0.3, 1), opacity 0.14s ease;
  transform-origin: top right;
}
.popover-enter-from,
.popover-leave-to {
  opacity: 0;
  transform: translateY(-6px) scale(0.97);
}
</style>
