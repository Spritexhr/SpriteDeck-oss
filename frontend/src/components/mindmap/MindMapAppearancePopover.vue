<template>
  <!-- 外观与结构可视化配置面板 (Apple Translucent Popover) -->
  <div class="relative">
    <button
      type="button"
      @click="open = !open"
      class="h-8 px-2.5 rounded-xl border text-xs font-semibold transition-all spring-press flex items-center gap-1.5 shadow-xs"
      :class="open
        ? 'bg-apple-blue/10 border-apple-blue/30 text-apple-blue'
        : 'bg-white/85 hover:bg-white border-black/[0.08] text-apple-gray-700'"
      title="切换导图主题风格、布局结构与连线脉络"
    >
      <!-- 当前主题双色圆点预览 -->
      <span class="flex items-center -space-x-1">
        <span
          class="w-2.5 h-2.5 rounded-full border border-white shadow-xs"
          :style="{ backgroundColor: activeThemeMeta.preview.root }"
        ></span>
        <span
          class="w-2.5 h-2.5 rounded-full border border-white shadow-xs"
          :style="{ backgroundColor: activeThemeMeta.preview.lines[1] || activeThemeMeta.preview.root }"
        ></span>
      </span>
      <span>外观</span>
      <svg
        class="w-3 h-3 text-apple-gray-400 transition-transform duration-200"
        :class="open ? 'rotate-180' : ''"
        viewBox="0 0 20 20"
        fill="currentColor"
      >
        <path fill-rule="evenodd" d="M5.23 7.21a.75.75 0 011.06.02L10 11.168l3.71-3.938a.75.75 0 111.08 1.04l-4.25 4.5a.75.75 0 01-1.08 0l-4.25-4.5a.75.75 0 01.02-1.06z" clip-rule="evenodd" />
      </svg>
    </button>

    <!-- 点击外部关闭遮罩 -->
    <div v-if="open" @click="open = false" class="fixed inset-0 z-30"></div>

    <!-- 毛玻璃弹出面板 -->
    <transition name="popover">
      <div
        v-if="open"
        class="absolute right-0 mt-2 w-[316px] rounded-2xl bg-white/95 backdrop-blur-apple-deep border border-black/[0.08] shadow-apple-modal p-3.5 z-40 space-y-3.5 text-xs select-none"
      >
        <!-- 1. 视觉主题色卡 -->
        <div class="space-y-2">
          <div class="flex items-center justify-between">
            <span class="font-bold text-apple-gray-800">视觉主题</span>
            <span class="text-[10px] text-apple-gray-400 font-medium">{{ activeThemeMeta.name }}</span>
          </div>

          <div class="grid grid-cols-2 gap-2">
            <button
              v-for="theme in MINDMAP_THEMES"
              :key="theme.id"
              type="button"
              @click="emit('change-theme', theme.id)"
              class="group text-left p-2 rounded-xl border transition-all spring-press space-y-1.5"
              :class="currentTheme === theme.id
                ? 'border-apple-blue bg-apple-blue/[0.05] shadow-apple-sm'
                : 'border-black/[0.07] hover:border-black/[0.15] bg-white'"
            >
              <!-- 微缩导图可视化示意 -->
              <div
                class="h-11 rounded-lg border px-2 flex items-center justify-between overflow-hidden relative"
                :style="{
                  backgroundColor: theme.preview.bg,
                  borderColor: theme.isDark ? 'rgba(255,255,255,0.1)' : 'rgba(0,0,0,0.06)',
                }"
              >
                <span
                  class="w-7 h-4 rounded-md shrink-0 shadow-xs"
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
                    class="font-bold text-[11px] truncate"
                    :class="currentTheme === theme.id ? 'text-apple-blue' : 'text-apple-gray-900'"
                  >
                    {{ theme.name }}
                  </div>
                  <div class="text-[10px] text-apple-gray-400 truncate">{{ theme.subtitle }}</div>
                </div>
                <span
                  v-if="currentTheme === theme.id"
                  class="w-4 h-4 rounded-full bg-apple-blue text-white flex items-center justify-center shrink-0"
                >
                  <svg class="w-2.5 h-2.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="3">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5" />
                  </svg>
                </span>
              </div>
            </button>
          </div>
        </div>

        <div class="h-[1px] bg-black/[0.06]"></div>

        <!-- 2. 结构布局 -->
        <div class="space-y-2">
          <span class="font-bold text-apple-gray-800 block">结构布局</span>
          <div class="grid grid-cols-2 gap-1.5">
            <button
              v-for="item in MINDMAP_LAYOUT_OPTIONS"
              :key="item.id"
              type="button"
              @click="emit('change-layout', item.id)"
              class="px-2.5 py-2 rounded-xl border text-left transition-all spring-press flex items-center gap-2"
              :class="currentLayout === item.id
                ? 'border-apple-blue bg-apple-blue/[0.06] text-apple-blue font-semibold'
                : 'border-black/[0.06] hover:bg-black/[0.025] text-apple-gray-700'"
              :title="item.description"
            >
              <svg class="w-4 h-4 shrink-0 opacity-85" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6">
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

        <div class="h-[1px] bg-black/[0.06]"></div>

        <!-- 3. 连线风格与彩虹脉络 -->
        <div class="space-y-2.5">
          <div class="flex items-center justify-between gap-2">
            <span class="font-semibold text-apple-gray-700">连线风格</span>
            <div class="inline-flex items-center p-0.5 rounded-xl bg-black/[0.04] border border-black/[0.04]">
              <button
                type="button"
                @click="emit('change-line-style', 'curve')"
                class="px-2.5 py-1 rounded-lg text-[11px] font-medium transition-all"
                :class="currentLineStyle === 'curve' ? 'bg-white text-apple-gray-900 shadow-xs font-semibold' : 'text-apple-gray-500 hover:text-apple-gray-900'"
              >
                贝塞尔曲线
              </button>
              <button
                type="button"
                @click="emit('change-line-style', 'straight')"
                class="px-2.5 py-1 rounded-lg text-[11px] font-medium transition-all"
                :class="currentLineStyle === 'straight' ? 'bg-white text-apple-gray-900 shadow-xs font-semibold' : 'text-apple-gray-500 hover:text-apple-gray-900'"
              >
                圆角折线
              </button>
            </div>
          </div>

          <div class="flex items-center justify-between gap-2">
            <div>
              <div class="font-semibold text-apple-gray-700">分支彩虹脉络</div>
              <div class="text-[10px] text-apple-gray-400">按主分支自动分色，清晰区分知识板块</div>
            </div>
            <button
              type="button"
              role="switch"
              :aria-checked="rainbowLinesEnabled"
              @click="emit('toggle-rainbow', !rainbowLinesEnabled)"
              class="w-9 h-5 rounded-full transition-colors relative shrink-0 spring-press"
              :class="rainbowLinesEnabled ? 'bg-apple-blue' : 'bg-black/[0.15]'"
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
  transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), opacity 0.16s ease;
  transform-origin: top right;
}
.popover-enter-from,
.popover-leave-to {
  opacity: 0;
  transform: translateY(-6px) scale(0.97);
}
</style>
