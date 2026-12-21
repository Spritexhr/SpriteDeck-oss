<template>
  <!-- 导图库引导页：未选导图前不挂载画布 -->
  <div class="flex-1 min-h-0 overflow-y-auto bg-[#F5F5F7]">
    <div class="max-w-7xl mx-auto px-4 py-5 sm:px-6 sm:py-6 lg:px-8 space-y-6">
      <PageHeader
        title="知识思维导图"
        subtitle="学科大纲全景图与专题攻坚导图，直观掌握知识树、核心公式与薄弱错题分布"
      >
        <template #actions>
          <AppButton variant="primary" @click="emit('create')">
            <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
            </svg>
            <span>新建导图</span>
          </AppButton>
        </template>
      </PageHeader>

      <!-- 筛选过滤栏 (Apple 毛玻璃卡片) -->
      <GlassCard padding="none" class="p-2 sm:p-2.5 flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div class="apple-segmented-container overflow-x-auto no-scrollbar select-none">
          <button
            v-for="chip in subjectChips"
            :key="String(chip.id)"
            type="button"
            @click="emit('update:subjectFilter', chip.id)"
            class="apple-segmented-btn shrink-0"
            :class="subjectFilter === chip.id ? 'apple-segmented-btn-active' : ''"
          >
            <span>{{ chip.name }}</span>
            <span class="apple-segmented-badge">{{ chip.count }}</span>
          </button>
        </div>

        <div class="relative w-full md:w-72 shrink-0 pr-1">
          <input
            :value="galleryQuery"
            @input="emit('update:galleryQuery', ($event.target as HTMLInputElement).value)"
            type="text"
            placeholder="搜索导图名称或说明..."
            class="apple-input apple-input-search w-full"
          />
          <svg class="w-3.5 h-3.5 text-apple-gray-400 absolute left-3 top-2.5 pointer-events-none" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
          </svg>
          <button
            v-if="galleryQuery"
            type="button"
            @click="emit('update:galleryQuery', '')"
            class="absolute right-2.5 top-2 text-apple-gray-400 hover:text-apple-gray-600 p-0.5 spring-press"
            title="清空"
          >
            <svg class="w-3.5 h-3.5" viewBox="0 0 20 20" fill="currentColor">
              <path fill-rule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clip-rule="evenodd" />
            </svg>
          </button>
        </div>
      </GlassCard>

      <!-- 加载骨架 -->
      <div v-if="listLoading" class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div v-for="n in 4" :key="n" class="h-36 rounded-2xl glass-card animate-pulse"></div>
      </div>

      <!-- 错误重试 -->
      <EmptyState
        v-else-if="listError"
        icon="⚠️"
        :title="listError"
        description="网络或服务端响应异常，请重新加载导图列表"
        compact
      >
        <template #action>
          <AppButton variant="primary" size="sm" @click="emit('retry')">重新加载</AppButton>
        </template>
      </EmptyState>

      <!-- 空筛选结果 -->
      <EmptyState
        v-else-if="gallerySections.length === 0"
        icon="🧠"
        title="没有符合筛选的导图"
        description="换一个学科分类，或新建一张专题导图"
      >
        <template #action>
          <AppButton
            v-if="galleryQuery || subjectFilter !== 'all'"
            variant="secondary"
            size="sm"
            @click="emit('clear-filter')"
          >
            清除筛选
          </AppButton>
          <AppButton variant="primary" size="sm" @click="emit('create')">
            新建导图
          </AppButton>
        </template>
      </EmptyState>

      <!-- 学科分组导图画廊 -->
      <div v-else class="space-y-8 pb-4">
        <section
          v-for="(section, sIdx) in gallerySections"
          :key="section.key"
          class="space-y-3.5"
        >
          <div class="flex items-center justify-between gap-3">
            <div class="flex items-center gap-2.5">
              <span
                class="w-2.5 h-2.5 rounded-full shrink-0"
                :style="{ backgroundColor: subjectDotColor(sIdx) }"
              ></span>
              <h2 class="text-base font-bold text-apple-gray-900 tracking-tight">{{ section.subjectName }}</h2>
            </div>
            <div class="flex items-center gap-2">
              <span class="text-[11px] px-2.5 py-0.5 rounded-full bg-black/[0.045] text-apple-gray-600 font-mono font-semibold">
                专题 {{ section.userMaps.length }}
              </span>
              <button
                v-if="!galleryQuery"
                type="button"
                @click="emit('create', section.subjectId)"
                class="text-[11px] px-2.5 py-0.5 rounded-full bg-apple-blue/10 hover:bg-apple-blue/15 text-apple-blue font-semibold transition-colors spring-press"
              >
                + 新建专题
              </button>
            </div>
          </div>

          <div class="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
            <!-- 左侧：考纲全景主卡（占 5 列） -->
            <div class="lg:col-span-5 space-y-2">
              <h3 class="text-[11px] font-semibold uppercase tracking-wider text-apple-gray-400 px-0.5">
                考纲全景
              </h3>
              <button
                v-if="section.systemMap"
                type="button"
                @click="emit('enter-map', section.systemMap.id)"
                class="group w-full text-left p-5 rounded-2xl glass-card spring-hover border border-black/[0.06] hover:border-apple-blue/40 shadow-apple-sm transition-all space-y-3 cursor-pointer"
              >
                <div class="flex items-start justify-between gap-3">
                  <div class="flex items-start gap-3 min-w-0">
                    <span
                      class="w-9 h-9 rounded-xl text-white flex items-center justify-center shrink-0 shadow-apple-sm"
                      :style="{ backgroundColor: subjectDotColor(sIdx) }"
                    >
                      <svg class="w-4.5 h-4.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <circle cx="12" cy="12" r="2.5" fill="currentColor" />
                        <path stroke-linecap="round" stroke-linejoin="round" d="M12 9.5V5.5m0 13v-4M9.5 12H5.5m13 0h-4M7.5 7.5l2.5 2.5m4 4l2.5 2.5m-2.5-6.5l2.5-2.5M7.5 16.5l2.5-2.5" />
                      </svg>
                    </span>
                    <div class="min-w-0">
                      <span class="text-sm font-bold text-apple-gray-900 leading-snug block group-hover:text-apple-blue transition-colors">
                        {{ section.systemMap.title }}
                      </span>
                      <span class="text-[11px] text-apple-gray-400 font-medium">
                        自动同步考纲章节与考点
                      </span>
                    </div>
                  </div>
                  <span
                    class="shrink-0 px-2 py-0.5 rounded-lg text-[11px] font-bold font-mono"
                    :class="(section.systemMap.mistake_count ?? 0) > 0
                      ? 'bg-rose-500/10 text-rose-600'
                      : 'bg-black/[0.05] text-apple-gray-500'"
                  >
                    {{ section.systemMap.mistake_count ?? 0 }} 错题
                  </span>
                </div>

                <p class="text-xs text-apple-gray-500 line-clamp-2 leading-relaxed">
                  {{ section.systemMap.description || '系统按考纲自动生成的全景导图' }}
                </p>

                <div class="pt-1 flex items-center justify-between text-xs border-t border-black/[0.04]">
                  <span class="text-[11px] text-apple-gray-400 font-mono">
                    支持多主题与 LaTeX 公式
                  </span>
                  <span class="inline-flex items-center gap-1 font-semibold text-apple-blue group-hover:translate-x-0.5 transition-transform">
                    <span>进入画布</span>
                    <span>→</span>
                  </span>
                </div>
              </button>
              <p v-else class="text-xs text-apple-gray-400 px-1 py-6">这一学科没有匹配的考纲全景。</p>
            </div>

            <!-- 右侧：自定义专题列表（占 7 列，多专题自动双列网格） -->
            <div class="lg:col-span-7 space-y-2">
              <h3 class="text-[11px] font-semibold uppercase tracking-wider text-apple-gray-400 px-0.5">
                我的专题
              </h3>
              <div
                v-if="section.userMaps.length > 0"
                class="grid grid-cols-1 sm:grid-cols-2 gap-3"
              >
                <button
                  v-for="item in section.userMaps"
                  :key="item.id"
                  type="button"
                  @click="emit('enter-map', item.id)"
                  class="group w-full text-left p-4 rounded-2xl glass-card spring-hover border border-black/[0.06] hover:border-apple-blue/40 shadow-apple-sm transition-all flex flex-col justify-between gap-2.5 cursor-pointer min-h-[120px]"
                >
                  <div class="space-y-1.5">
                    <div class="flex items-start justify-between gap-2">
                      <span class="text-sm font-bold text-apple-gray-900 leading-snug line-clamp-2 group-hover:text-apple-blue transition-colors">
                        {{ item.title }}
                      </span>
                      <span
                        v-if="item.is_default"
                        class="shrink-0 text-[10px] font-bold text-amber-700 px-2 py-0.5 rounded-md bg-amber-500/12"
                      >
                        默认
                      </span>
                    </div>
                    <p v-if="item.description" class="text-xs text-apple-gray-500 line-clamp-2 leading-relaxed">
                      {{ item.description }}
                    </p>
                  </div>

                  <div class="flex items-center justify-between pt-1.5 border-t border-black/[0.04] text-[11px]">
                    <span class="text-apple-gray-400 font-mono">{{ item.updated_at || '—' }}</span>
                    <span class="font-semibold text-apple-gray-500 group-hover:text-apple-blue transition-colors">
                      打开 →
                    </span>
                  </div>
                </button>
              </div>

              <button
                v-if="section.userMaps.length === 0 && !galleryQuery"
                type="button"
                @click="emit('create', section.subjectId)"
                class="w-full text-left p-5 rounded-2xl border border-dashed border-black/[0.12] hover:border-apple-blue/45 hover:bg-apple-blue/[0.03] text-xs text-apple-gray-500 hover:text-apple-blue spring-press transition-all flex items-center justify-between gap-3"
              >
                <div class="space-y-0.5">
                  <div class="font-semibold text-apple-gray-700">这一学科还没有专题导图</div>
                  <div class="text-[11px] text-apple-gray-400">可从空白或指定考纲章节一键生成，自由添加公式节点与错题关联</div>
                </div>
                <span class="shrink-0 px-2.5 py-1 rounded-xl bg-apple-blue/10 text-apple-blue font-semibold">
                  + 新建
                </span>
              </button>
              <p v-else-if="section.userMaps.length === 0" class="text-xs text-apple-gray-400 px-1 py-6">
                没有匹配的专题导图。
              </p>
            </div>
          </div>
        </section>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { MindMapListItem } from '@/types'
import type { GallerySection } from '@/utils/mindmapFormat'
import PageHeader from '@/components/common/PageHeader.vue'
import GlassCard from '@/components/common/GlassCard.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import AppButton from '@/components/common/AppButton.vue'

const SUBJECT_PALETTE = ['#0071E3', '#0D9488', '#D97706', '#E11D48', '#059669', '#0284C7']

function subjectDotColor(index: number): string {
  return SUBJECT_PALETTE[index % SUBJECT_PALETTE.length]
}

defineProps<{
  subjectChips: Array<{ id: number | 'all' | 'none'; name: string; count: number }>
  subjectFilter: number | 'all' | 'none'
  galleryQuery: string
  listLoading: boolean
  listError: string
  gallerySections: GallerySection<MindMapListItem>[]
}>()

const emit = defineEmits<{
  'update:subjectFilter': [value: number | 'all' | 'none']
  'update:galleryQuery': [value: string]
  create: [subjectId?: number | null]
  'enter-map': [mapId: string]
  retry: []
  'clear-filter': []
}>()
</script>
