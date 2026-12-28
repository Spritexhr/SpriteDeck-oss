<template>
  <!-- 导图库引导页：未选导图前不挂载画布，采用 Claude Warm Paper 编辑部风格 -->
  <div class="h-full overflow-y-auto bg-surface-canvas dark:bg-dark-surface-canvas">
    <div class="max-w-6xl mx-auto px-4 pt-3 sm:pt-7 pb-12 sm:px-6 lg:px-10 space-y-5">
      <!-- 页面衬线标题与唯一暖炭主按钮 -->
      <PageHeader
        title="思维导图"
        subtitle="自动同步考纲全景，或创建专题导图串联核心公式与错题复盘"
      >
        <template #actions>
          <AppButton
            variant="primary"
            size="md"
            class="whitespace-nowrap"
            @click="emit('create')"
          >
            <Plus class="w-4 h-4" :stroke-width="1.75" aria-hidden="true" />
            <span>新建导图</span>
          </AppButton>
        </template>
      </PageHeader>

      <!-- 单行筛选条：左侧学科分段切换 + 右侧轻量搜索框 -->
      <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div class="min-w-0 overflow-x-auto no-scrollbar">
          <div class="apple-segmented-container" role="tablist" aria-label="学科筛选">
            <button
              v-for="chip in subjectChips"
              :key="String(chip.id)"
              type="button"
              role="tab"
              :aria-selected="subjectFilter === chip.id"
              @click="emit('update:subjectFilter', chip.id)"
              class="apple-segmented-btn"
              :class="subjectFilter === chip.id ? 'apple-segmented-btn-active' : ''"
            >
              <span>{{ chip.name }}</span>
              <span class="apple-segmented-badge">{{ chip.count }}</span>
            </button>
          </div>
        </div>

        <div class="relative w-full lg:w-64 shrink-0">
          <Search
            class="w-4 h-4 text-ink-muted dark:text-dark-ink-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
            :stroke-width="1.5"
            aria-hidden="true"
          />
          <input
            :value="galleryQuery"
            @input="emit('update:galleryQuery', ($event.target as HTMLInputElement).value)"
            type="text"
            placeholder="搜索导图名称或说明..."
            class="apple-input apple-input-search w-full"
          />
          <button
            v-if="galleryQuery"
            type="button"
            @click="emit('update:galleryQuery', '')"
            class="absolute right-2.5 top-1/2 -translate-y-1/2 text-ink-muted hover:text-ink-primary dark:text-dark-ink-muted dark:hover:text-dark-ink-primary p-0.5 rounded transition-colors"
            title="清空搜索"
            aria-label="清空搜索"
          >
            <X class="w-3.5 h-3.5" :stroke-width="1.75" aria-hidden="true" />
          </button>
        </div>
      </div>

      <!-- 加载骨架 -->
      <div v-if="listLoading" class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div
          v-for="n in 4"
          :key="n"
          class="h-40 rounded-xl bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle animate-pulse"
        ></div>
      </div>

      <!-- 错误重试 -->
      <div
        v-else-if="listError"
        class="rounded-xl bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle py-12 px-6 text-center flex flex-col items-center justify-center gap-3"
      >
        <div class="w-10 h-10 rounded-lg bg-danger-bg dark:bg-dark-danger-bg text-danger-text dark:text-dark-danger-text flex items-center justify-center">
          <AlertCircle class="w-5 h-5" :stroke-width="1.5" aria-hidden="true" />
        </div>
        <div class="space-y-1">
          <h3 class="font-serif text-lg font-medium text-ink-primary dark:text-dark-ink-primary">
            {{ listError }}
          </h3>
          <p class="text-sm text-ink-secondary dark:text-dark-ink-secondary">
            网络或服务端响应异常，请重新加载导图列表
          </p>
        </div>
        <AppButton variant="primary" size="sm" @click="emit('retry')">重新加载</AppButton>
      </div>

      <!-- 空筛选结果 -->
      <div
        v-else-if="gallerySections.length === 0 && filteredCartridgeMaps.length === 0"
        class="rounded-xl bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle py-16 px-6 text-center flex flex-col items-center justify-center gap-3"
      >
        <div class="w-10 h-10 rounded-lg bg-surface-inset dark:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary flex items-center justify-center">
          <Network class="w-5 h-5" :stroke-width="1.5" aria-hidden="true" />
        </div>
        <div class="space-y-1">
          <h3 class="font-serif text-lg font-medium text-ink-primary dark:text-dark-ink-primary">
            没有符合筛选的导图
          </h3>
          <p class="text-sm text-ink-secondary dark:text-dark-ink-secondary">
            换一个学科分类、前往卡带中心插卡，或新建一张专题导图
          </p>
        </div>
        <div class="flex items-center justify-center gap-2 pt-1 flex-wrap">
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
        </div>
      </div>

      <!-- 导图内容区 -->
      <div v-else class="space-y-9">
        <!-- 来自已插卡带 只读导图分区 -->
        <section v-if="filteredCartridgeMaps.length > 0" class="space-y-4">
          <div class="flex items-center justify-between gap-3 pb-2.5 border-b border-border-subtle dark:border-dark-border-subtle">
            <div class="flex items-center gap-2.5 min-w-0">
              <Layers class="w-4 h-4 text-ink-secondary dark:text-dark-ink-secondary shrink-0" :stroke-width="1.5" aria-hidden="true" />
              <h2 class="text-[15px] font-semibold text-ink-primary dark:text-dark-ink-primary tracking-tight">
                来自已插卡带
              </h2>
              <span class="text-xs px-2 py-0.5 rounded-md bg-surface-inset dark:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary border border-border-subtle dark:border-dark-border-subtle shrink-0">
                只读 · 可复刻
              </span>
            </div>
            <span class="text-xs text-ink-muted dark:text-dark-ink-muted font-mono tabular-nums shrink-0">
              {{ filteredCartridgeMaps.length }} 张
            </span>
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <button
              v-for="item in filteredCartridgeMaps"
              :key="item.id"
              type="button"
              @click="emit('enter-map', item.id)"
              class="group w-full text-left p-5 rounded-xl bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong transition-colors flex flex-col justify-between gap-3 cursor-pointer min-h-[144px]"
            >
              <div class="space-y-2">
                <div class="flex items-start justify-between gap-2.5">
                  <span class="text-sm font-semibold text-ink-primary dark:text-dark-ink-primary leading-snug line-clamp-2">
                    {{ item.title }}
                  </span>
                  <span class="shrink-0 text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary px-2 py-0.5 rounded-md bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle">
                    只读
                  </span>
                </div>
                <div class="flex items-center gap-2 flex-wrap text-xs text-ink-secondary dark:text-dark-ink-secondary">
                  <span class="inline-flex items-center gap-1">
                    <Layers class="w-3.5 h-3.5 text-ink-muted dark:text-dark-ink-muted" :stroke-width="1.5" aria-hidden="true" />
                    {{ item.source_meta?.cartridge_title || '卡带' }}
                    <template v-if="item.source_meta?.version">
                      <span class="font-mono">v{{ item.source_meta.version }}</span>
                    </template>
                  </span>
                  <span v-if="item.subject_name" class="text-ink-muted dark:text-dark-ink-muted">· {{ item.subject_name }}</span>
                </div>
                <p v-if="item.description" class="text-xs text-ink-secondary dark:text-dark-ink-secondary line-clamp-2 leading-relaxed">
                  {{ item.description }}
                </p>
              </div>

              <div class="flex items-center justify-between pt-3 border-t border-border-subtle dark:border-dark-border-subtle text-xs">
                <span class="text-ink-muted dark:text-dark-ink-muted font-mono tabular-nums">{{ item.updated_at || '—' }}</span>
                <span class="inline-flex items-center gap-1 font-medium text-ink-secondary dark:text-dark-ink-secondary group-hover:text-ink-primary dark:group-hover:text-dark-ink-primary transition-colors">
                  <span>查看</span>
                  <ArrowRight class="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform" :stroke-width="1.5" aria-hidden="true" />
                </span>
              </div>
            </button>
          </div>
        </section>

        <!-- 个人学科分组导图画廊 -->
        <section
          v-for="section in gallerySections"
          :key="section.key"
          class="space-y-4"
        >
          <!-- 学科分组头部：沉静克制，无彩色圆点与重复亮色胶囊 -->
          <div class="flex items-center justify-between gap-3 pb-2.5 border-b border-border-subtle dark:border-dark-border-subtle">
            <div class="flex items-baseline gap-2.5 min-w-0">
              <h2 class="text-[15px] font-semibold text-ink-primary dark:text-dark-ink-primary tracking-tight truncate">
                {{ section.subjectName }}
              </h2>
              <span class="text-xs text-ink-muted dark:text-dark-ink-muted font-mono tabular-nums shrink-0">
                {{ section.userMaps.length }} 个专题
              </span>
            </div>

            <button
              v-if="!galleryQuery"
              type="button"
              @click="emit('create', section.subjectId)"
              class="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors shrink-0 spring-press"
            >
              <Plus class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
              <span>新建专题</span>
            </button>
          </div>

          <!-- 两层全宽布局：上方紧凑「考纲全景」横条，下方全宽 3 列等高「我的专题」网格 -->
          <div class="space-y-5">
            <!-- 第一层：考纲全景（全宽横向紧凑条，避免被专题数量竖向拉长） -->
            <div v-if="section.systemMap || !galleryQuery" class="space-y-2">
              <h3 class="text-xs font-medium text-ink-muted dark:text-dark-ink-muted px-0.5">
                考纲全景
              </h3>
              <button
                v-if="section.systemMap"
                type="button"
                @click="emit('enter-map', section.systemMap.id)"
                class="group w-full text-left px-5 py-4 rounded-xl bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong transition-colors flex flex-col sm:flex-row sm:items-center justify-between gap-4 cursor-pointer"
              >
                <div class="flex items-start sm:items-center gap-3.5 min-w-0 flex-1">
                  <span class="w-9 h-9 rounded-lg bg-surface-inset dark:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary flex items-center justify-center shrink-0">
                    <Network class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
                  </span>
                  <div class="min-w-0 space-y-0.5">
                    <div class="flex flex-wrap items-center gap-x-2.5 gap-y-0.5 min-w-0">
                      <span class="text-sm font-semibold text-ink-primary dark:text-dark-ink-primary leading-snug truncate">
                        {{ section.systemMap.title }}
                      </span>
                      <span class="text-xs text-ink-muted dark:text-dark-ink-muted shrink-0">
                        自动同步考纲章节与考点
                      </span>
                    </div>
                    <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary line-clamp-1 leading-relaxed">
                      {{ section.systemMap.description || '系统按考纲自动生成的全景导图' }}
                    </p>
                  </div>
                </div>

                <div class="flex items-center gap-3 shrink-0 self-end sm:self-center">
                  <span
                    class="px-2 py-0.5 rounded-md text-xs font-mono font-medium tabular-nums"
                    :class="(section.systemMap.mistake_count ?? 0) > 0
                      ? 'bg-accent-subtle dark:bg-accent-dark-subtle text-accent dark:text-accent-dark'
                      : 'text-ink-muted dark:text-dark-ink-muted'"
                  >
                    {{ section.systemMap.mistake_count ?? 0 }} 错题
                  </span>
                  <span class="inline-flex items-center gap-1 text-xs font-medium text-ink-primary dark:text-dark-ink-primary group-hover:text-accent dark:group-hover:text-accent-dark transition-colors whitespace-nowrap">
                    <span>进入画布</span>
                    <ArrowRight class="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform" :stroke-width="1.5" aria-hidden="true" />
                  </span>
                </div>
              </button>
              <div
                v-else
                class="w-full rounded-xl border border-border-subtle dark:border-dark-border-subtle bg-surface-card/50 dark:bg-dark-surface-card/50 px-5 py-3 text-xs text-ink-muted dark:text-dark-ink-muted"
              >
                这一学科暂无考纲全景导图
              </div>
            </div>

            <!-- 第二层：我的专题（全宽 3 列等高网格，与上方已插卡带网格对齐） -->
            <div class="space-y-2">
              <div class="flex items-center justify-between px-0.5">
                <h3 class="text-xs font-medium text-ink-muted dark:text-dark-ink-muted">
                  我的专题
                </h3>
                <span v-if="section.userMaps.length > 0" class="text-xs font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted">
                  {{ section.userMaps.length }} 张
                </span>
              </div>

              <div
                v-if="section.userMaps.length > 0"
                class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4"
              >
                <button
                  v-for="item in section.userMaps"
                  :key="item.id"
                  type="button"
                  @click="emit('enter-map', item.id)"
                  class="group w-full h-full text-left p-5 rounded-xl bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong transition-colors flex flex-col justify-between gap-3 cursor-pointer min-h-[144px]"
                >
                  <div class="space-y-1.5">
                    <div class="flex items-start justify-between gap-2">
                      <span class="text-sm font-semibold text-ink-primary dark:text-dark-ink-primary leading-snug line-clamp-2">
                        {{ item.title }}
                      </span>
                      <span
                        v-if="item.is_default"
                        class="shrink-0 text-xs font-medium px-2 py-0.5 rounded-md bg-status-draft-bg dark:bg-dark-status-draft-bg text-status-draft-text dark:text-dark-status-draft-text border border-status-draft-border dark:border-dark-status-draft-border"
                      >
                        默认
                      </span>
                    </div>
                    <p v-if="item.description" class="text-xs text-ink-secondary dark:text-dark-ink-secondary line-clamp-2 leading-relaxed">
                      {{ item.description }}
                    </p>
                  </div>

                  <div class="flex items-center justify-between pt-3 border-t border-border-subtle dark:border-dark-border-subtle text-xs">
                    <span class="text-ink-muted dark:text-dark-ink-muted font-mono tabular-nums">{{ item.updated_at || '—' }}</span>
                    <span class="inline-flex items-center gap-1 font-medium text-ink-secondary dark:text-dark-ink-secondary group-hover:text-ink-primary dark:group-hover:text-dark-ink-primary transition-colors">
                      <span>打开</span>
                      <ArrowRight class="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform" :stroke-width="1.5" aria-hidden="true" />
                    </span>
                  </div>
                </button>
              </div>

              <button
                v-if="section.userMaps.length === 0 && !galleryQuery"
                type="button"
                @click="emit('create', section.subjectId)"
                class="group w-full text-left px-5 py-4 rounded-xl border border-dashed border-border-strong dark:border-dark-border-strong bg-transparent hover:bg-surface-inset/60 dark:hover:bg-dark-surface-inset/45 transition-colors flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <div class="space-y-0.5 min-w-0">
                  <div class="text-sm font-medium text-ink-primary dark:text-dark-ink-primary">
                    这一学科还没有专题导图
                  </div>
                  <div class="text-xs text-ink-muted dark:text-dark-ink-muted leading-relaxed">
                    从空白或指定考纲章节一键生成，自由添加公式节点与错题关联
                  </div>
                </div>
                <span class="shrink-0 inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle group-hover:border-border-strong dark:group-hover:border-dark-border-strong group-hover:text-ink-primary dark:group-hover:text-dark-ink-primary transition-colors self-start sm:self-center">
                  <Plus class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
                  <span>新建</span>
                </span>
              </button>
              <div
                v-else-if="section.userMaps.length === 0"
                class="w-full rounded-xl border border-border-subtle dark:border-dark-border-subtle bg-surface-card/50 dark:bg-dark-surface-card/50 px-5 py-4 text-xs text-ink-muted dark:text-dark-ink-muted"
              >
                没有匹配的专题导图
              </div>
            </div>
          </div>
        </section>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { AlertCircle, ArrowRight, Layers, Network, Plus, Search, X } from 'lucide-vue-next'
import type { MindMapListItem } from '@/types'
import type { GallerySection } from '@/utils/mindmapFormat'
import PageHeader from '@/components/common/PageHeader.vue'
import AppButton from '@/components/common/AppButton.vue'

const props = withDefaults(defineProps<{
  subjectChips: Array<{ id: number | 'all' | 'none'; name: string; count: number }>
  subjectFilter: number | 'all' | 'none'
  galleryQuery: string
  listLoading: boolean
  listError: string
  gallerySections: GallerySection<MindMapListItem>[]
  cartridgeMaps?: Array<MindMapListItem & { source_meta?: any; read_only?: boolean }>
}>(), {
  cartridgeMaps: () => [],
})

const emit = defineEmits<{
  'update:subjectFilter': [value: number | 'all' | 'none']
  'update:galleryQuery': [value: string]
  create: [subjectId?: number | null]
  'enter-map': [mapId: string]
  retry: []
  'clear-filter': []
}>()

const filteredCartridgeMaps = computed(() => {
  const q = props.galleryQuery.trim().toLowerCase()
  return (props.cartridgeMaps || []).filter(item => {
    if (!q) return true
    return (
      (item.title || '').toLowerCase().includes(q) ||
      (item.description || '').toLowerCase().includes(q) ||
      (item.source_meta?.cartridge_title || '').toLowerCase().includes(q)
    )
  })
})
</script>
