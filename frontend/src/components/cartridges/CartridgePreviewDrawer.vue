<template>
  <Teleport to="body">
    <Transition name="drawer-fade">
      <div
        v-if="modelValue"
        class="fixed inset-0 z-50 bg-ink-primary/25 dark:bg-black/50 flex justify-end"
        @click.self="$emit('update:modelValue', false)"
      >
        <div
          role="dialog"
          aria-modal="true"
          :aria-label="detail?.title || '卡带详情预览'"
          class="w-full max-w-lg h-full bg-surface-card dark:bg-dark-surface-card border-l border-border-subtle dark:border-dark-border-subtle shadow-overlay-light dark:shadow-overlay-dark flex flex-col overflow-hidden"
        >
          <!-- 顶部卡带细色带 -->
          <div
            class="h-1 w-full shrink-0"
            :style="{ backgroundColor: detail?.cover_color || '#BD5836' }"
          ></div>

          <!-- 头部 -->
          <div class="px-5 py-4 border-b border-border-subtle dark:border-dark-border-subtle bg-surface-card dark:bg-dark-surface-card flex items-start justify-between gap-3 shrink-0">
            <div class="flex items-start gap-3 min-w-0">
              <div class="w-10 h-10 rounded-lg bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary flex items-center justify-center shrink-0">
                <Package class="w-5 h-5" :stroke-width="1.5" aria-hidden="true" />
              </div>
              <div class="min-w-0">
                <h3 class="font-serif text-lg font-medium text-ink-primary dark:text-dark-ink-primary leading-snug">
                  {{ detail?.title || '卡带详情预览' }}
                </h3>
                <div class="flex flex-wrap items-center gap-1.5 mt-1 text-xs text-ink-secondary dark:text-dark-ink-secondary">
                  <span v-if="detail?.author_username">作者：{{ detail.author_username }}</span>
                  <span v-if="detail?.latest_version" class="font-mono tabular-nums px-1.5 py-0.5 rounded bg-surface-inset dark:bg-dark-surface-inset text-ink-primary dark:text-dark-ink-primary font-medium leading-none">
                    v{{ detail.latest_version }}
                  </span>
                  <span v-if="detail?.subject_name" class="px-1.5 py-0.5 rounded bg-accent-subtle dark:bg-accent-dark-subtle text-accent dark:text-accent-dark font-medium leading-none">
                    {{ detail.subject_name }}
                  </span>
                </div>
              </div>
            </div>
            <button
              type="button"
              @click="$emit('update:modelValue', false)"
              class="w-8 h-8 rounded-md flex items-center justify-center text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors shrink-0"
              title="关闭"
              aria-label="关闭预览抽屉"
            >
              <X class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
            </button>
          </div>

          <!-- 内容区 -->
          <div class="flex-1 overflow-y-auto p-5 space-y-5">
            <div v-if="loading" class="py-16 text-center text-xs text-ink-secondary dark:text-dark-ink-secondary animate-pulse">
              正在读取卡带快照目录...
            </div>

            <div v-else-if="errorMsg" class="py-12 text-center space-y-2">
              <div class="text-sm font-semibold text-danger-text dark:text-dark-danger-text">{{ errorMsg }}</div>
              <div class="text-xs text-ink-secondary dark:text-dark-ink-secondary">请确认卡带是否公开或口令仍然有效</div>
            </div>

            <template v-else-if="detail">
              <!-- 口令来源横幅 -->
              <div
                v-if="shareCode"
                class="px-3.5 py-2.5 rounded-lg bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle border-l-2 border-l-accent dark:border-l-accent-dark text-xs text-ink-secondary dark:text-dark-ink-secondary flex items-center justify-between gap-2"
              >
                <span>通过分享口令 <code class="font-mono font-semibold text-ink-primary dark:text-dark-ink-primary">{{ shareCode }}</code> 预览</span>
                <span v-if="detail.is_installed" class="font-medium text-status-mounted-text dark:text-dark-status-mounted-text">已在卡带盒中</span>
              </div>

              <!-- 简介 -->
              <div class="space-y-1.5">
                <h4 class="text-xs font-semibold text-ink-primary dark:text-dark-ink-primary">卡带简介</h4>
                <p class="text-xs sm:text-sm text-ink-secondary dark:text-dark-ink-secondary leading-relaxed whitespace-pre-wrap">
                  {{ detail.summary || '作者暂未填写简介。' }}
                </p>
              </div>

              <!-- 内容规模概览 -->
              <div class="grid grid-cols-4 gap-2">
                <div class="p-2.5 rounded-lg bg-surface-canvas dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-center">
                  <div class="text-base font-medium font-mono tabular-nums text-ink-primary dark:text-dark-ink-primary">{{ detail.stats?.papers_count ?? papers.length }}</div>
                  <div class="text-xs text-ink-muted dark:text-dark-ink-muted">试卷</div>
                </div>
                <div class="p-2.5 rounded-lg bg-surface-canvas dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-center">
                  <div class="text-base font-medium font-mono tabular-nums text-ink-primary dark:text-dark-ink-primary">{{ detail.stats?.questions_count ?? 0 }}</div>
                  <div class="text-xs text-ink-muted dark:text-dark-ink-muted">题目</div>
                </div>
                <div class="p-2.5 rounded-lg bg-surface-canvas dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-center">
                  <div class="text-base font-medium font-mono tabular-nums text-ink-primary dark:text-dark-ink-primary">{{ detail.stats?.notes_count ?? notes.length }}</div>
                  <div class="text-xs text-ink-muted dark:text-dark-ink-muted">笔记</div>
                </div>
                <div class="p-2.5 rounded-lg bg-surface-canvas dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-center">
                  <div class="text-base font-medium font-mono tabular-nums text-ink-primary dark:text-dark-ink-primary">{{ detail.stats?.mindmaps_count ?? mindmaps.length }}</div>
                  <div class="text-xs text-ink-muted dark:text-dark-ink-muted">导图</div>
                </div>
              </div>

              <!-- 内容目录预览（三大清单） -->
              <div class="space-y-3">
                <h4 class="text-xs font-semibold text-ink-primary dark:text-dark-ink-primary">
                  快照内容目录
                  <span v-if="detail.preview?.version" class="font-mono tabular-nums font-normal text-ink-muted dark:text-dark-ink-muted ml-1">
                    (v{{ detail.preview.version }})
                  </span>
                </h4>

                <!-- 1. 试卷清单 -->
                <div class="rounded-xl border border-border-subtle dark:border-dark-border-subtle bg-surface-card dark:bg-dark-surface-card overflow-hidden">
                  <div class="px-3.5 py-2 bg-surface-canvas dark:bg-dark-surface-inset border-b border-border-subtle dark:border-dark-border-subtle flex items-center justify-between text-xs font-medium text-ink-primary dark:text-dark-ink-primary">
                    <span>试卷清单</span>
                    <span class="font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted">{{ papers.length }} 份</span>
                  </div>
                  <div v-if="papers.length === 0" class="px-3.5 py-3 text-xs text-ink-muted dark:text-dark-ink-muted">不包含试卷</div>
                  <ul v-else class="divide-y divide-border-subtle dark:divide-dark-border-subtle">
                    <li
                      v-for="p in papers"
                      :key="p.id"
                      class="px-3.5 py-2 flex items-center justify-between gap-2 text-xs"
                    >
                      <div class="min-w-0">
                        <span class="font-medium text-ink-primary dark:text-dark-ink-primary">{{ p.category_name }}</span>
                        <span class="text-ink-secondary dark:text-dark-ink-secondary ml-1.5">{{ p.sequence }}</span>
                        <span class="text-ink-muted dark:text-dark-ink-muted ml-1.5 font-mono tabular-nums">({{ p.question_count }} 题)</span>
                      </div>
                      <button
                        v-if="canForkItem"
                        type="button"
                        :disabled="forkingKey === `paper-${p.id}`"
                        @click="handleFork('paper', p.id, `${p.category_name} ${p.sequence}`)"
                        class="shrink-0 px-2 py-0.5 rounded-md text-xs font-medium text-accent dark:text-accent-dark bg-accent-subtle dark:bg-accent-dark-subtle hover:opacity-85 transition-opacity disabled:opacity-50"
                      >
                        {{ forkingKey === `paper-${p.id}` ? '复刻中...' : '复刻' }}
                      </button>
                    </li>
                  </ul>
                </div>

                <!-- 2. 笔记标题 -->
                <div class="rounded-xl border border-border-subtle dark:border-dark-border-subtle bg-surface-card dark:bg-dark-surface-card overflow-hidden">
                  <div class="px-3.5 py-2 bg-surface-canvas dark:bg-dark-surface-inset border-b border-border-subtle dark:border-dark-border-subtle flex items-center justify-between text-xs font-medium text-ink-primary dark:text-dark-ink-primary">
                    <span>学科笔记</span>
                    <span class="font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted">{{ notes.length }} 篇</span>
                  </div>
                  <div v-if="notes.length === 0" class="px-3.5 py-3 text-xs text-ink-muted dark:text-dark-ink-muted">不包含笔记</div>
                  <ul v-else class="divide-y divide-border-subtle dark:divide-dark-border-subtle">
                    <li
                      v-for="n in notes"
                      :key="n.id"
                      class="px-3.5 py-2 flex items-center justify-between gap-2 text-xs"
                    >
                      <span class="text-ink-primary dark:text-dark-ink-primary font-medium truncate">{{ n.title }}</span>
                      <button
                        v-if="canForkItem"
                        type="button"
                        :disabled="forkingKey === `note-${n.id}`"
                        @click="handleFork('note', n.id, n.title)"
                        class="shrink-0 px-2 py-0.5 rounded-md text-xs font-medium text-accent dark:text-accent-dark bg-accent-subtle dark:bg-accent-dark-subtle hover:opacity-85 transition-opacity disabled:opacity-50"
                      >
                        {{ forkingKey === `note-${n.id}` ? '复刻中...' : '复刻' }}
                      </button>
                    </li>
                  </ul>
                </div>

                <!-- 3. 导图标题 -->
                <div class="rounded-xl border border-border-subtle dark:border-dark-border-subtle bg-surface-card dark:bg-dark-surface-card overflow-hidden">
                  <div class="px-3.5 py-2 bg-surface-canvas dark:bg-dark-surface-inset border-b border-border-subtle dark:border-dark-border-subtle flex items-center justify-between text-xs font-medium text-ink-primary dark:text-dark-ink-primary">
                    <span>思维导图</span>
                    <span class="font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted">{{ mindmaps.length }} 张</span>
                  </div>
                  <div v-if="mindmaps.length === 0" class="px-3.5 py-3 text-xs text-ink-muted dark:text-dark-ink-muted">不包含思维导图</div>
                  <ul v-else class="divide-y divide-border-subtle dark:divide-dark-border-subtle">
                    <li
                      v-for="m in mindmaps"
                      :key="m.id"
                      class="px-3.5 py-2 flex items-center justify-between gap-2 text-xs"
                    >
                      <div class="min-w-0">
                        <div class="text-ink-primary dark:text-dark-ink-primary font-medium truncate">{{ m.title }}</div>
                        <div v-if="m.description" class="text-xs text-ink-muted dark:text-dark-ink-muted truncate">{{ m.description }}</div>
                      </div>
                      <button
                        v-if="canForkItem"
                        type="button"
                        :disabled="forkingKey === `mindmap-${m.id}`"
                        @click="handleFork('mindmap', m.id, m.title)"
                        class="shrink-0 px-2 py-0.5 rounded-md text-xs font-medium text-accent dark:text-accent-dark bg-accent-subtle dark:bg-accent-dark-subtle hover:opacity-85 transition-opacity disabled:opacity-50"
                      >
                        {{ forkingKey === `mindmap-${m.id}` ? '复刻中...' : '复刻' }}
                      </button>
                    </li>
                  </ul>
                </div>
              </div>

              <!-- 发版历史 -->
              <div v-if="releases.length > 0" class="space-y-2">
                <h4 class="text-xs font-semibold text-ink-primary dark:text-dark-ink-primary">发版历史</h4>
                <div class="space-y-1.5">
                  <div
                    v-for="rel in releases"
                    :key="rel.id"
                    class="px-3 py-2.5 rounded-lg bg-surface-canvas dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-xs"
                  >
                    <div class="flex items-center justify-between">
                      <span class="font-mono tabular-nums font-semibold text-ink-primary dark:text-dark-ink-primary">v{{ rel.version }}</span>
                      <span class="font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted">{{ formatDate(rel.created_at) }}</span>
                    </div>
                    <p v-if="rel.changelog" class="text-xs text-ink-secondary dark:text-dark-ink-secondary mt-1 leading-relaxed">
                      {{ rel.changelog }}
                    </p>
                  </div>
                </div>
              </div>
            </template>
          </div>

          <!-- 底部主操作栏 -->
          <div
            v-if="detail && !loading"
            class="px-5 py-3.5 border-t border-border-subtle dark:border-dark-border-subtle bg-surface-canvas dark:bg-dark-surface-sidebar flex items-center justify-between gap-2.5 shrink-0"
          >
            <div class="text-xs text-ink-muted dark:text-dark-ink-muted truncate">
              <template v-if="detail.allow_fork">允许按需复刻至个人库</template>
              <template v-else>作者设为仅只读浏览</template>
            </div>
            <div class="flex items-center gap-2 shrink-0">
              <button
                v-if="detail.can_export && detail.latest_version"
                type="button"
                @click="$emit('export-archive', { id: detail.id, title: detail.title, releaseId: detail.latest_release?.id || detail.preview?.release_id || null })"
                class="apple-btn-secondary inline-flex items-center gap-1.5"
              >
                <Download class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
                <span>导出离线包</span>
              </button>
              <button
                type="button"
                @click="$emit('update:modelValue', false)"
                class="apple-btn-secondary"
              >
                关闭
              </button>
              <button
                v-if="detail.is_installed && detail.is_mounted"
                type="button"
                @click="handleFocus"
                class="apple-btn-primary"
              >
                聚焦此卡带刷题
              </button>
              <button
                v-else-if="detail.latest_version"
                type="button"
                :disabled="installing"
                @click="handleInstall"
                class="apple-btn-primary"
              >
                {{ installing ? '插卡中...' : (detail.is_installed ? '重新插入卡槽' : '一键插卡') }}
              </button>
            </div>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Download, Package, X } from 'lucide-vue-next'
import { useRouter } from 'vue-router'
import { api } from '@/api/client'
import { useCartridgesStore } from '@/stores/cartridges'
import { useFeedback } from '@/composables/useFeedback'
import type { CartridgePreviewDetail } from '@/types'

const props = defineProps<{
  modelValue: boolean
  identifier?: number | string | null
  shareCode?: string | null
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  installed: [cartridgeId: number]
  'export-archive': [payload: { id: number; title: string; releaseId?: number | null }]
}>()

const router = useRouter()
const cartridgesStore = useCartridgesStore()
const { toast } = useFeedback()

const detail = ref<CartridgePreviewDetail | null>(null)
const loading = ref(false)
const errorMsg = ref('')
const installing = ref(false)
const forkingKey = ref<string | null>(null)

const papers = computed(() => detail.value?.preview?.papers || [])
const notes = computed(() => detail.value?.preview?.notes || [])
const mindmaps = computed(() => detail.value?.preview?.mindmaps || [])
const releases = computed(() => detail.value?.releases || [])

// 只有已插卡（或本人制作）且 allow_fork 为 true 时开放单项复刻按钮
const canForkItem = computed(() => {
  if (!detail.value || !detail.value.allow_fork) return false
  return Boolean(detail.value.is_installed || detail.value.is_owner)
})

watch(
  () => [props.modelValue, props.identifier, props.shareCode] as const,
  ([open, id, code]) => {
    if (open && (id || code)) {
      loadDetail()
    }
  },
  { immediate: true }
)

async function loadDetail() {
  loading.value = true
  errorMsg.value = ''
  detail.value = null
  try {
    let targetId = props.identifier
    if (!targetId && props.shareCode) {
      const redeemRes = await api.redeemShareCode(props.shareCode, true)
      targetId = redeemRes.cartridge.id
    }
    if (!targetId) {
      errorMsg.value = '缺少卡带标识'
      return
    }
    const res = await api.getCartridgeDetail(targetId, props.shareCode || undefined)
    detail.value = res.cartridge
  } catch (err: any) {
    errorMsg.value = err?.response?.data?.error || '获取卡带详情失败'
  } finally {
    loading.value = false
  }
}

async function handleInstall() {
  if (!detail.value) return
  installing.value = true
  try {
    if (props.shareCode && !detail.value.is_installed) {
      await cartridgesStore.redeemCode(props.shareCode, false)
    } else if (detail.value.is_installed && detail.value.installed_slot_id && !detail.value.is_mounted) {
      await cartridgesStore.toggleSlot(detail.value.installed_slot_id, true)
    } else {
      await cartridgesStore.install(detail.value.id)
    }
    toast.success(`已插入「${detail.value.title}」`)
    emit('installed', detail.value.id)
    await loadDetail()
  } catch (err: any) {
    toast.error(err?.response?.data?.error || '插卡失败，请稍后重试')
  } finally {
    installing.value = false
  }
}

function handleFocus() {
  if (!detail.value) return
  cartridgesStore.setScope('cartridge', detail.value.id)
  emit('update:modelValue', false)
  router.push('/questions')
}

async function handleFork(itemType: 'paper' | 'note' | 'mindmap', itemId: number, label: string) {
  const key = `${itemType}-${itemId}`
  forkingKey.value = key
  try {
    await cartridgesStore.forkItem(itemType, itemId)
    toast.success(`已复刻「${label}」至个人库`)
  } catch (err: any) {
    toast.error(err?.response?.data?.error || '复刻失败，请稍后重试')
  } finally {
    forkingKey.value = null
  }
}

function formatDate(iso?: string | null): string {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
</script>

<style scoped>
.drawer-fade-enter-active {
  transition: opacity 0.22s ease;
}
.drawer-fade-enter-active > div {
  transition: transform 0.28s cubic-bezier(0.16, 1, 0.3, 1);
}
.drawer-fade-leave-active {
  transition: opacity 0.16s ease;
}
.drawer-fade-leave-active > div {
  transition: transform 0.18s ease;
}
.drawer-fade-enter-from,
.drawer-fade-leave-to {
  opacity: 0;
}
.drawer-fade-enter-from > div,
.drawer-fade-leave-to > div {
  transform: translateX(100%);
}
</style>
