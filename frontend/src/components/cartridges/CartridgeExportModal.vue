<template>
  <AppModal
    :model-value="modelValue"
    @update:model-value="handleClose"
    :title="modalTitle"
    subtitle="生成脱敏后的 .spritedeck 离线卡带包，可跨设备分享或离线备份"
    max-width="lg"
    :closable="!downloading"
    :close-on-backdrop="!downloading"
  >
    <div v-if="loading && !estimateData" class="py-12 text-center text-xs text-ink-secondary dark:text-dark-ink-secondary animate-pulse">
      正在核算版本内容与预估体积...
    </div>

    <div v-else-if="loadError" class="py-10 text-center space-y-3">
      <div class="inline-flex items-center justify-center w-10 h-10 rounded-full bg-danger-bg dark:bg-dark-danger-bg text-danger-text dark:text-dark-danger-text">
        <AlertCircle class="w-5 h-5" :stroke-width="1.5" aria-hidden="true" />
      </div>
      <p class="text-sm font-medium text-danger-text dark:text-dark-danger-text">{{ loadError }}</p>
      <button
        type="button"
        @click="fetchEstimate(selectedReleaseId)"
        class="h-8 px-3 rounded-md bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary"
      >
        重新加载
      </button>
    </div>

    <form v-else-if="estimateData" id="cartridge-export-form" @submit.prevent="handleDownload" class="space-y-4">
      <!-- 版本选择 -->
      <div>
        <label
          for="export-release-select"
          class="block text-xs font-semibold text-ink-primary dark:text-dark-ink-primary mb-1.5"
        >
          导出版本快照
        </label>
        <div class="flex items-center gap-2">
          <select
            id="export-release-select"
            v-model="selectedReleaseId"
            :disabled="downloading || loading"
            @change="onReleaseChange"
            class="h-9 flex-1 px-3 rounded-lg bg-surface-canvas dark:bg-dark-surface-inset border border-border-strong dark:border-dark-border-strong text-xs font-mono text-ink-primary dark:text-dark-ink-primary focus:outline-none focus:border-accent dark:focus:border-accent-dark"
          >
            <option
              v-for="rel in estimateData.releases"
              :key="rel.id"
              :value="rel.id"
            >
              v{{ rel.version }}{{ formatReleaseOptionMeta(rel) }}
            </option>
          </select>
          <span
            v-if="loading"
            class="text-xs text-ink-muted dark:text-dark-ink-muted shrink-0"
          >
            核算中...
          </span>
        </div>
        <p v-if="currentStatsSummary" class="text-xs text-ink-secondary dark:text-dark-ink-secondary mt-1.5 font-mono tabular-nums">
          包含：{{ currentStatsSummary }}
        </p>
      </div>

      <!-- 打包模式单选卡片 -->
      <div class="space-y-2">
        <span class="block text-xs font-semibold text-ink-primary dark:text-dark-ink-primary">
          打包模式
        </span>
        <div
          role="radiogroup"
          aria-label="离线包打包模式"
          class="grid grid-cols-1 sm:grid-cols-2 gap-2.5"
        >
          <!-- 完整离线包 -->
          <button
            type="button"
            role="radio"
            :aria-checked="profile === 'full'"
            :disabled="downloading"
            @click="profile = 'full'"
            class="text-left p-3.5 rounded-xl border transition-colors flex flex-col gap-1.5"
            :class="
              profile === 'full'
                ? 'bg-accent-subtle dark:bg-accent-dark-subtle border-accent dark:border-accent-dark'
                : 'bg-surface-canvas dark:bg-dark-surface-inset border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong'
            "
          >
            <div class="flex items-center justify-between gap-2">
              <span class="inline-flex items-center gap-1.5 text-xs font-semibold text-ink-primary dark:text-dark-ink-primary">
                <Package class="w-4 h-4 text-accent dark:text-accent-dark" :stroke-width="1.5" aria-hidden="true" />
                完整离线包
              </span>
              <span class="text-xs font-mono tabular-nums font-semibold text-ink-primary dark:text-dark-ink-primary">
                约 {{ formatArchiveBytes(estimateData.estimate.full.estimated_bytes) }}
              </span>
            </div>
            <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary leading-relaxed">
              包含全部原卷扫描图、题干插图与答案图
            </p>
            <div class="text-xs font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted">
              媒体文件 {{ estimateData.estimate.full.media_count }} 张（{{ formatArchiveBytes(estimateData.estimate.full.media_bytes) }}）
            </div>
          </button>

          <!-- 轻享离线包 -->
          <button
            type="button"
            role="radio"
            :aria-checked="profile === 'light'"
            :disabled="downloading"
            @click="profile = 'light'"
            class="text-left p-3.5 rounded-xl border transition-colors flex flex-col gap-1.5"
            :class="
              profile === 'light'
                ? 'bg-accent-subtle dark:bg-accent-dark-subtle border-accent dark:border-accent-dark'
                : 'bg-surface-canvas dark:bg-dark-surface-inset border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong'
            "
          >
            <div class="flex items-center justify-between gap-2">
              <span class="inline-flex items-center gap-1.5 text-xs font-semibold text-ink-primary dark:text-dark-ink-primary">
                <Sparkles class="w-4 h-4 text-accent dark:text-accent-dark" :stroke-width="1.5" aria-hidden="true" />
                轻享离线包
              </span>
              <span class="text-xs font-mono tabular-nums font-semibold text-ink-primary dark:text-dark-ink-primary">
                约 {{ formatArchiveBytes(estimateData.estimate.light.estimated_bytes) }}
              </span>
            </div>
            <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary leading-relaxed">
              跳过原卷扫描图，省空间省流量，保留全部公式与插图
            </p>
            <div class="text-xs font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted">
              媒体文件 {{ estimateData.estimate.light.media_count }} 张
              <span v-if="savedBytes > 0" class="text-status-mounted-text dark:text-dark-status-mounted-text font-medium ml-1">
                省 {{ formatArchiveBytes(savedBytes) }}
              </span>
            </div>
          </button>
        </div>
      </div>

      <!-- 可选对外署名 -->
      <div>
        <label
          for="export-author-label"
          class="block text-xs font-semibold text-ink-primary dark:text-dark-ink-primary mb-1.5"
        >
          对外署名（可选）
        </label>
        <input
          id="export-author-label"
          v-model="authorLabel"
          type="text"
          maxlength="80"
          :disabled="downloading"
          placeholder="例如：考研互助组 · 2027 整理版"
          class="h-9 w-full px-3 rounded-lg bg-surface-canvas dark:bg-dark-surface-inset border border-border-strong dark:border-dark-border-strong text-xs text-ink-primary dark:text-dark-ink-primary placeholder:text-ink-muted dark:placeholder:text-dark-ink-muted focus:outline-none focus:border-accent dark:focus:border-accent-dark"
        />
        <p class="text-xs text-ink-muted dark:text-dark-ink-muted mt-1">
          留空则匿名脱敏，不写入登录账号。
        </p>
      </div>

      <!-- 隐私脱敏说明条 -->
      <div class="px-3.5 py-2.5 rounded-lg bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle flex items-start gap-2.5 text-xs text-ink-secondary dark:text-dark-ink-secondary">
        <ShieldCheck class="w-4 h-4 text-status-mounted-text dark:text-dark-status-mounted-text shrink-0 mt-0.5" :stroke-width="1.5" aria-hidden="true" />
        <p class="leading-relaxed">
          自动隐私脱敏：离线包仅包含卡带快照内容与 SHA-256 校验清单，不会写入登录账号、邮箱、个人错题记录、分享口令或内部数据库编号。
        </p>
      </div>
    </form>

    <template #footer>
      <button
        type="button"
        :disabled="downloading"
        @click="handleClose(false)"
        class="h-9 px-4 rounded-md border border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card text-xs font-medium text-ink-primary dark:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset disabled:opacity-50"
      >
        取消
      </button>
      <button
        type="submit"
        form="cartridge-export-form"
        :disabled="downloading || loading || !estimateData || !selectedReleaseId"
        class="h-9 px-4 rounded-lg bg-ink-primary hover:bg-btn-primary-hover dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover text-surface-canvas dark:text-dark-surface-sidebar text-xs font-medium inline-flex items-center gap-1.5 disabled:opacity-50"
      >
        <Download class="w-3.5 h-3.5" :stroke-width="1.75" aria-hidden="true" />
        <span>{{ downloading ? '正在打包下载...' : '下载 .spritedeck' }}</span>
      </button>
    </template>
  </AppModal>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { AlertCircle, Download, Package, ShieldCheck, Sparkles } from 'lucide-vue-next'
import AppModal from '@/components/common/AppModal.vue'
import { api } from '@/api/client'
import { useFeedback } from '@/composables/useFeedback'
import { formatArchiveBytes } from '@/utils/cartridgeArchive'
import { formatCartridgeCompactStats } from '@/utils/cartridgeDisplay'
import type {
  CartridgeExportEstimate,
  CartridgeExportProfile,
  CartridgeExportReleaseOption,
} from '@/types'

const props = defineProps<{
  modelValue: boolean
  cartridgeId: number | null
  cartridgeTitle?: string
  initialReleaseId?: number | null
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  exported: [payload: { filename: string; checksum: string; profile: string }]
}>()

const { toast } = useFeedback()

const loading = ref(false)
const loadError = ref('')
const downloading = ref(false)
const estimateData = ref<CartridgeExportEstimate | null>(null)
const selectedReleaseId = ref<number | null>(null)
const profile = ref<CartridgeExportProfile>('full')
const authorLabel = ref('')

const modalTitle = computed(() => {
  const title = estimateData.value?.title || props.cartridgeTitle || ''
  return title ? `导出离线包 · ${title}` : '导出离线包'
})

const currentStatsSummary = computed(() => {
  return formatCartridgeCompactStats(estimateData.value?.estimate?.stats)
})

const savedBytes = computed(() => {
  if (!estimateData.value) return 0
  const diff =
    estimateData.value.estimate.full.estimated_bytes -
    estimateData.value.estimate.light.estimated_bytes
  return diff > 0 ? diff : 0
})

function formatReleaseOptionMeta(rel: CartridgeExportReleaseOption): string {
  const parts: string[] = []
  if (rel.created_at) {
    const d = new Date(rel.created_at)
    if (!Number.isNaN(d.getTime())) {
      parts.push(
        `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`,
      )
    }
  }
  const qCount = rel.stats?.questions_count ?? 0
  if (qCount > 0) parts.push(`${qCount} 题`)
  return parts.length > 0 ? `（${parts.join(' · ')}）` : ''
}

function handleClose(next: boolean) {
  if (!next && downloading.value) return
  emit('update:modelValue', next)
}

async function fetchEstimate(releaseId?: number | null) {
  if (!props.cartridgeId) return
  loading.value = true
  loadError.value = ''
  try {
    const res = await api.getCartridgeExportEstimate(props.cartridgeId, releaseId || undefined)
    estimateData.value = res
    selectedReleaseId.value = res.estimate.release_id
  } catch (err: any) {
    loadError.value = err?.response?.data?.error || err?.message || '读取导出估算信息失败'
  } finally {
    loading.value = false
  }
}

async function onReleaseChange() {
  if (!selectedReleaseId.value) return
  await fetchEstimate(selectedReleaseId.value)
}

watch(
  () => [props.modelValue, props.cartridgeId, props.initialReleaseId] as const,
  ([open, id, initRelId]) => {
    if (!open || !id) return
    estimateData.value = null
    loadError.value = ''
    profile.value = 'full'
    authorLabel.value = ''
    selectedReleaseId.value = initRelId || null
    void fetchEstimate(initRelId || undefined)
  },
)

async function handleDownload() {
  if (!props.cartridgeId || !selectedReleaseId.value || downloading.value) return
  downloading.value = true
  try {
    const version = estimateData.value?.estimate.version || 'latest'
    const fallbackTitle = (estimateData.value?.title || props.cartridgeTitle || 'cartridge')
      .replace(/[\\/:*?"<>|]/g, '_')
      .trim()
    const suffix = profile.value === 'light' ? '_light' : ''
    const result = await api.downloadCartridgeArchive(props.cartridgeId, {
      release_id: selectedReleaseId.value,
      profile: profile.value,
      author_label: authorLabel.value.trim() || undefined,
      fallback_filename: `${fallbackTitle}_v${version}${suffix}.spritedeck`,
    })
    toast.success(`已导出「${result.filename}」`)
    emit('exported', result)
    emit('update:modelValue', false)
  } catch (err: any) {
    toast.error(err?.message || '导出离线包失败')
  } finally {
    downloading.value = false
  }
}
</script>
