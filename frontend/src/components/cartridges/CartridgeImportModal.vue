<template>
  <AppModal
    :model-value="modelValue"
    @update:model-value="handleModalToggle"
    :title="modalTitle"
    :subtitle="modalSubtitle"
    max-width="lg"
    :closable="!committing"
    :close-on-backdrop="!committing && stage !== 'uploading'"
  >
    <!-- 阶段 1：选择文件 / 上传与校验进度 -->
    <div v-if="stage === 'select' || stage === 'uploading'" class="space-y-4">
      <div
        v-if="stage === 'select'"
        class="rounded-xl border-2 border-dashed p-8 text-center transition-colors cursor-pointer"
        :class="
          isDragging
            ? 'border-accent dark:border-accent-dark bg-accent-subtle dark:bg-accent-dark-subtle'
            : 'border-border-strong dark:border-dark-border-strong bg-surface-canvas dark:bg-dark-surface-inset hover:border-accent dark:hover:border-accent-dark'
        "
        role="button"
        tabindex="0"
        aria-label="点击或拖拽选择 .spritedeck 离线包"
        @click="triggerFilePicker"
        @keydown.enter.prevent="triggerFilePicker"
        @keydown.space.prevent="triggerFilePicker"
        @dragover.prevent="isDragging = true"
        @dragleave.prevent="isDragging = false"
        @drop.prevent="handleDrop"
      >
        <input
          ref="fileInputRef"
          type="file"
          accept=".spritedeck"
          class="hidden"
          @change="handleFileInput"
        />
        <div class="w-11 h-11 mx-auto rounded-xl bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle flex items-center justify-center text-accent dark:text-accent-dark mb-3">
          <Upload class="w-5 h-5" :stroke-width="1.5" aria-hidden="true" />
        </div>
        <p class="text-sm font-medium text-ink-primary dark:text-dark-ink-primary">
          拖拽 <code class="font-mono text-xs px-1 py-0.5 rounded bg-surface-inset dark:bg-dark-surface-card">.spritedeck</code> 离线包到此处，或点击选择文件
        </p>
        <p class="text-xs text-ink-muted dark:text-dark-ink-muted mt-1.5">
          单个文件上限 500 MB；超过 10 MB 自动启用 8 MB 分片断点级上传与 SHA-256 校验
        </p>
      </div>

      <!-- 上传与校验进度 -->
      <div
        v-else
        class="rounded-xl border border-border-subtle dark:border-dark-border-subtle bg-surface-canvas dark:bg-dark-surface-inset p-5 space-y-3"
      >
        <div class="flex items-start justify-between gap-3">
          <div class="flex items-start gap-3 min-w-0">
            <div class="w-9 h-9 rounded-lg bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle flex items-center justify-center text-accent dark:text-accent-dark shrink-0">
              <FileArchive class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
            </div>
            <div class="min-w-0">
              <p class="text-xs font-semibold text-ink-primary dark:text-dark-ink-primary truncate">
                {{ selectedFileName }}
              </p>
              <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary mt-0.5 font-mono tabular-nums">
                {{ progressStatusText }}
              </p>
            </div>
          </div>
          <span class="text-xs font-mono tabular-nums font-semibold text-ink-primary dark:text-dark-ink-primary shrink-0">
            {{ uploadProgress.percent }}%
          </span>
        </div>

        <div class="h-2 w-full rounded-full bg-surface-inset dark:bg-dark-surface-card overflow-hidden border border-border-subtle dark:border-dark-border-subtle">
          <div
            class="h-full bg-accent dark:bg-accent-dark transition-all duration-150"
            :style="{ width: `${Math.max(2, uploadProgress.percent)}%` }"
          ></div>
        </div>

        <div class="flex items-center justify-between text-xs text-ink-muted dark:text-dark-ink-muted font-mono tabular-nums">
          <span>{{ formatArchiveBytes(uploadProgress.loaded) }} / {{ formatArchiveBytes(uploadProgress.total) }}</span>
          <span v-if="uploadProgress.totalChunks && uploadProgress.totalChunks > 1">
            分片 {{ uploadProgress.chunkIndex || 1 }} / {{ uploadProgress.totalChunks }}
          </span>
          <span v-else>{{ uploadProgress.percent >= 100 ? '服务端校验中...' : '单包直传' }}</span>
        </div>
      </div>

      <!-- 错误提示 -->
      <div
        v-if="uploadError"
        class="px-3.5 py-2.5 rounded-lg bg-danger-bg dark:bg-dark-danger-bg border border-danger-text/20 flex items-start gap-2 text-xs text-danger-text dark:text-dark-danger-text"
      >
        <AlertCircle class="w-4 h-4 shrink-0 mt-0.5" :stroke-width="1.5" aria-hidden="true" />
        <span class="min-w-0 break-all leading-relaxed">{{ uploadError }}</span>
      </div>
    </div>

    <!-- 阶段 2：校验预览与导入模式选择 -->
    <div v-else-if="stage === 'preview' && inspection" class="space-y-4">
      <!-- SHA-256 校验通过标识 -->
      <div class="px-3.5 py-2 rounded-lg bg-status-mounted-bg dark:bg-dark-status-mounted-bg border border-status-mounted-border dark:border-dark-status-mounted-border flex flex-wrap items-center justify-between gap-2 text-xs">
        <span class="inline-flex items-center gap-1.5 font-medium text-status-mounted-text dark:text-dark-status-mounted-text">
          <ShieldCheck class="w-4 h-4 shrink-0" :stroke-width="1.75" aria-hidden="true" />
          SHA-256 完整性校验通过
        </span>
        <code class="font-mono tabular-nums text-status-mounted-text dark:text-dark-status-mounted-text">
          {{ shortChecksum }}
        </code>
      </div>

      <!-- 同源状态横幅 -->
      <div
        class="px-3.5 py-2 rounded-lg border text-xs flex items-center justify-between gap-2"
        :class="existingBannerClass"
      >
        <span>{{ existingBannerText }}</span>
        <span v-if="inspection.existing_version" class="font-mono tabular-nums font-medium shrink-0">
          本地 v{{ inspection.existing_version }}
        </span>
      </div>

      <!-- 元信息卡片 -->
      <div class="rounded-xl border border-border-subtle dark:border-dark-border-subtle bg-surface-canvas dark:bg-dark-surface-inset p-4 space-y-2">
        <div class="flex flex-wrap items-start justify-between gap-2">
          <h4 class="font-serif text-base font-medium text-ink-primary dark:text-dark-ink-primary leading-snug">
            {{ inspection.title }}
          </h4>
          <span
            class="px-2 py-0.5 rounded text-xs font-medium border shrink-0"
            :class="
              inspection.export_profile === 'light'
                ? 'bg-status-draft-bg dark:bg-dark-status-draft-bg text-status-draft-text dark:text-dark-status-draft-text border-status-draft-border dark:border-dark-status-draft-border'
                : 'bg-surface-card dark:bg-dark-surface-card text-ink-secondary dark:text-dark-ink-secondary border-border-subtle dark:border-dark-border-subtle'
            "
          >
            {{ inspection.export_profile === 'light' ? '轻享离线包' : '完整离线包' }}
          </span>
        </div>
        <div class="flex flex-wrap items-center gap-2 text-xs text-ink-secondary dark:text-dark-ink-secondary">
          <span class="font-mono tabular-nums px-1.5 py-0.5 rounded bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle text-ink-primary dark:text-dark-ink-primary">
            v{{ inspection.version }}
          </span>
          <span v-if="subjectDisplay" class="px-1.5 py-0.5 rounded bg-accent-subtle dark:bg-accent-dark-subtle text-accent dark:text-accent-dark font-medium">
            {{ subjectDisplay }}
          </span>
          <span>署名：{{ inspection.author?.trim() ? inspection.author : '匿名' }}</span>
        </div>
        <p v-if="inspection.summary" class="text-xs text-ink-secondary dark:text-dark-ink-secondary leading-relaxed">
          {{ inspection.summary }}
        </p>
      </div>

      <!-- 4 项统计 -->
      <div class="grid grid-cols-4 gap-2">
        <div class="p-2.5 rounded-lg bg-surface-canvas dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-center">
          <div class="text-base font-medium font-mono tabular-nums text-ink-primary dark:text-dark-ink-primary">{{ inspection.stats?.papers_count ?? previewPapers.length }}</div>
          <div class="text-xs text-ink-muted dark:text-dark-ink-muted">试卷</div>
        </div>
        <div class="p-2.5 rounded-lg bg-surface-canvas dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-center">
          <div class="text-base font-medium font-mono tabular-nums text-ink-primary dark:text-dark-ink-primary">{{ inspection.stats?.questions_count ?? 0 }}</div>
          <div class="text-xs text-ink-muted dark:text-dark-ink-muted">题目</div>
        </div>
        <div class="p-2.5 rounded-lg bg-surface-canvas dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-center">
          <div class="text-base font-medium font-mono tabular-nums text-ink-primary dark:text-dark-ink-primary">{{ inspection.stats?.notes_count ?? previewNotes.length }}</div>
          <div class="text-xs text-ink-muted dark:text-dark-ink-muted">笔记</div>
        </div>
        <div class="p-2.5 rounded-lg bg-surface-canvas dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-center">
          <div class="text-base font-medium font-mono tabular-nums text-ink-primary dark:text-dark-ink-primary">{{ inspection.stats?.mindmaps_count ?? previewMindmaps.length }}</div>
          <div class="text-xs text-ink-muted dark:text-dark-ink-muted">导图</div>
        </div>
      </div>

      <!-- 精简目录预览 -->
      <div
        v-if="hasPreviewEntries"
        class="rounded-xl border border-border-subtle dark:border-dark-border-subtle bg-surface-card dark:bg-dark-surface-card overflow-hidden"
      >
        <div class="px-3.5 py-2 bg-surface-canvas dark:bg-dark-surface-inset border-b border-border-subtle dark:border-dark-border-subtle text-xs font-semibold text-ink-primary dark:text-dark-ink-primary">
          目录内容预览
        </div>
        <div class="max-h-36 overflow-y-auto divide-y divide-border-subtle dark:divide-dark-border-subtle text-xs">
          <div
            v-for="(p, idx) in previewPapers.slice(0, 6)"
            :key="`p-${p.uid || idx}`"
            class="px-3.5 py-1.5 flex items-center justify-between gap-2"
          >
            <span class="text-ink-primary dark:text-dark-ink-primary truncate">{{ p.category_name }} {{ p.sequence }}</span>
            <span class="font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted shrink-0">
              {{ p.question_count != null ? `${p.question_count} 题` : '试卷' }}
            </span>
          </div>
          <div
            v-for="(n, idx) in previewNotes.slice(0, 4)"
            :key="`n-${n.uid || idx}`"
            class="px-3.5 py-1.5 flex items-center justify-between gap-2"
          >
            <span class="text-ink-primary dark:text-dark-ink-primary truncate">{{ n.title }}</span>
            <span class="text-ink-muted dark:text-dark-ink-muted shrink-0">笔记</span>
          </div>
          <div
            v-for="(m, idx) in previewMindmaps.slice(0, 4)"
            :key="`m-${m.uid || idx}`"
            class="px-3.5 py-1.5 flex items-center justify-between gap-2"
          >
            <span class="text-ink-primary dark:text-dark-ink-primary truncate">{{ m.title }}</span>
            <span class="text-ink-muted dark:text-dark-ink-muted shrink-0">导图</span>
          </div>
        </div>
      </div>

      <!-- 导入模式双选 -->
      <div class="space-y-2">
        <span class="block text-xs font-semibold text-ink-primary dark:text-dark-ink-primary">选择导入方式</span>
        <div role="radiogroup" aria-label="导入方式" class="space-y-2">
          <button
            type="button"
            role="radio"
            :aria-checked="importMode === 'mount_cartridge'"
            :disabled="committing"
            @click="importMode = 'mount_cartridge'"
            class="w-full text-left p-3 rounded-xl border transition-colors"
            :class="
              importMode === 'mount_cartridge'
                ? 'bg-accent-subtle dark:bg-accent-dark-subtle border-accent dark:border-accent-dark'
                : 'bg-surface-canvas dark:bg-dark-surface-inset border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong'
            "
          >
            <div class="text-xs font-semibold text-ink-primary dark:text-dark-ink-primary">
              挂载为只读离线卡带（推荐）
            </div>
            <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary mt-0.5 leading-relaxed">
              与个人库完全隔离，随时热插拔；后续导入同源新版可无损升级，不影响已收藏错题。
            </p>
          </button>

          <button
            type="button"
            role="radio"
            :aria-checked="importMode === 'import_personal'"
            :disabled="committing || !inspection.can_import_personal"
            @click="inspection.can_import_personal && (importMode = 'import_personal')"
            class="w-full text-left p-3 rounded-xl border transition-colors disabled:opacity-60 disabled:cursor-not-allowed"
            :class="
              importMode === 'import_personal' && inspection.can_import_personal
                ? 'bg-accent-subtle dark:bg-accent-dark-subtle border-accent dark:border-accent-dark'
                : 'bg-surface-canvas dark:bg-dark-surface-inset border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong'
            "
          >
            <div class="text-xs font-semibold text-ink-primary dark:text-dark-ink-primary">
              直接导入个人可编辑库
            </div>
            <p
              v-if="inspection.can_import_personal"
              class="text-xs text-ink-secondary dark:text-dark-ink-secondary mt-0.5 leading-relaxed"
            >
              复制到个人学科、试卷、笔记与思维导图中自由编辑；重复内容自动跳过。
            </p>
            <p
              v-else
              class="text-xs text-status-draft-text dark:text-dark-status-draft-text mt-0.5 leading-relaxed"
            >
              {{ inspection.personal_import_disabled_reason || '原作者已关闭复刻权限，仅支持挂载为只读离线卡带' }}
            </p>
          </button>
        </div>
      </div>

      <div
        v-if="commitError"
        class="px-3.5 py-2.5 rounded-lg bg-danger-bg dark:bg-dark-danger-bg border border-danger-text/20 flex items-start gap-2 text-xs text-danger-text dark:text-dark-danger-text"
      >
        <AlertCircle class="w-4 h-4 shrink-0 mt-0.5" :stroke-width="1.5" aria-hidden="true" />
        <span class="leading-relaxed">{{ commitError }}</span>
      </div>
    </div>

    <template #footer>
      <template v-if="stage === 'select'">
        <button
          type="button"
          @click="handleModalToggle(false)"
          class="h-9 px-4 rounded-md border border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card text-xs font-medium text-ink-primary dark:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset"
        >
          取消
        </button>
      </template>

      <template v-else-if="stage === 'uploading'">
        <button
          type="button"
          @click="cancelUpload"
          class="h-9 px-4 rounded-md border border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card text-xs font-medium text-ink-primary dark:text-dark-ink-primary hover:text-danger-text dark:hover:text-dark-danger-text hover:bg-danger-bg dark:hover:bg-dark-danger-bg transition-colors"
        >
          取消上传
        </button>
      </template>

      <template v-else>
        <button
          type="button"
          :disabled="committing"
          @click="resetToSelect(true)"
          class="h-9 px-4 rounded-md border border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card text-xs font-medium text-ink-primary dark:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset disabled:opacity-50"
        >
          重新选择
        </button>
        <button
          type="button"
          :disabled="committing || !stagingToken"
          @click="handleCommit"
          class="h-9 px-4 rounded-lg bg-ink-primary hover:bg-btn-primary-hover dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover text-surface-canvas dark:text-dark-surface-sidebar text-xs font-medium disabled:opacity-50"
        >
          {{ committing ? '正在导入...' : '确认导入' }}
        </button>
      </template>
    </template>
  </AppModal>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { AlertCircle, FileArchive, ShieldCheck, Upload } from 'lucide-vue-next'
import AppModal from '@/components/common/AppModal.vue'
import { api } from '@/api/client'
import { useCartridgesStore } from '@/stores/cartridges'
import { useFeedback } from '@/composables/useFeedback'
import {
  formatArchiveBytes,
  MAX_ARCHIVE_SIZE_BYTES,
  validateArchiveFileName,
} from '@/utils/cartridgeArchive'
import { normalizeSubjectLabel } from '@/utils/cartridgeDisplay'
import type {
  CartridgeImportCommitResult,
  CartridgeImportInspection,
  CartridgeImportMode,
} from '@/types'

const props = defineProps<{
  modelValue: boolean
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  imported: [result: CartridgeImportCommitResult]
}>()

const cartridgesStore = useCartridgesStore()
const { toast } = useFeedback()

type Stage = 'select' | 'uploading' | 'preview'
const stage = ref<Stage>('select')
const isDragging = ref(false)
const fileInputRef = ref<HTMLInputElement | null>(null)
const selectedFileName = ref('')
const uploadError = ref('')
const commitError = ref('')
const stagingToken = ref('')
const inspection = ref<CartridgeImportInspection | null>(null)
const importMode = ref<CartridgeImportMode>('mount_cartridge')
const committing = ref(false)

let abortController: AbortController | null = null

const uploadProgress = reactive({
  loaded: 0,
  total: 0,
  percent: 0,
  chunkIndex: 0,
  totalChunks: 1,
})

const modalTitle = computed(() => {
  if (stage.value === 'preview') return '确认导入离线包'
  if (stage.value === 'uploading') return '正在上传并校验'
  return '导入 .spritedeck 离线包'
})

const modalSubtitle = computed(() => {
  if (stage.value === 'preview') return '请核对卡带来源校验信息并选择导入方式'
  if (stage.value === 'uploading') return '服务端将流式校验包结构、图片完整性与 SHA-256 签名'
  return '支持挂载为只读离线卡带，或按权限导入至个人可编辑库'
})

const progressStatusText = computed(() => {
  if (uploadProgress.percent >= 100) return '上传完成，正在执行完整性校验...'
  if (uploadProgress.totalChunks > 1) {
    return `分片上传中（第 ${uploadProgress.chunkIndex || 1}/${uploadProgress.totalChunks} 片）`
  }
  return '正在上传离线包...'
})

const shortChecksum = computed(() => {
  const sum = inspection.value?.archive_checksum_sha256 || ''
  return sum ? `SHA-256: ${sum.slice(0, 12)}…` : '已通过校验'
})

const subjectDisplay = computed(() => {
  if (!inspection.value) return ''
  return normalizeSubjectLabel(inspection.value.subject_name, inspection.value.subject_tag)
})

const previewPapers = computed(() => inspection.value?.preview?.papers || [])
const previewNotes = computed(() => inspection.value?.preview?.notes || [])
const previewMindmaps = computed(() => inspection.value?.preview?.mindmaps || [])
const hasPreviewEntries = computed(
  () => previewPapers.value.length > 0 || previewNotes.value.length > 0 || previewMindmaps.value.length > 0,
)

const existingBannerText = computed(() => {
  const info = inspection.value
  if (!info) return ''
  if (info.existing_status === 'upgrade') {
    return `检测到同源卡带可升级：v${info.existing_version || '?'} → v${info.version}`
  }
  if (info.existing_status === 'duplicate_version') {
    return `本地已存在同版本 v${info.version}，挂载操作将幂等保持现有槽位`
  }
  return '全新离线卡带，尚未在本账号挂载过同源版本'
})

const existingBannerClass = computed(() => {
  const status = inspection.value?.existing_status
  if (status === 'upgrade') {
    return 'bg-status-draft-bg dark:bg-dark-status-draft-bg border-status-draft-border dark:border-dark-status-draft-border text-status-draft-text dark:text-dark-status-draft-text'
  }
  return 'bg-surface-inset dark:bg-dark-surface-inset border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary'
})

function silentCleanupStaging() {
  const token = stagingToken.value
  stagingToken.value = ''
  if (token) {
    void api.cancelCartridgeImport(token).catch(() => {})
  }
}

function resetToSelect(cleanupServer = false) {
  if (abortController) {
    abortController.abort()
    abortController = null
  }
  if (cleanupServer) {
    silentCleanupStaging()
  }
  stage.value = 'select'
  isDragging.value = false
  uploadError.value = ''
  commitError.value = ''
  inspection.value = null
  importMode.value = 'mount_cartridge'
  selectedFileName.value = ''
  uploadProgress.loaded = 0
  uploadProgress.total = 0
  uploadProgress.percent = 0
  uploadProgress.chunkIndex = 0
  uploadProgress.totalChunks = 1
  if (fileInputRef.value) fileInputRef.value.value = ''
}

function handleModalToggle(next: boolean) {
  if (!next) {
    if (committing.value) return
    resetToSelect(true)
  }
  emit('update:modelValue', next)
}

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      resetToSelect(false)
    } else {
      silentCleanupStaging()
    }
  },
)

onBeforeUnmount(() => {
  if (abortController) {
    abortController.abort()
    abortController = null
  }
  silentCleanupStaging()
})

function triggerFilePicker() {
  fileInputRef.value?.click()
}

function handleFileInput(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (file) void startUpload(file)
}

function handleDrop(event: DragEvent) {
  isDragging.value = false
  const file = event.dataTransfer?.files?.[0]
  if (file) void startUpload(file)
}

function cancelUpload() {
  if (abortController) {
    abortController.abort()
    abortController = null
  }
  resetToSelect(true)
  toast.info('已取消上传')
}

async function startUpload(file: File) {
  uploadError.value = ''
  if (!validateArchiveFileName(file.name)) {
    const msg = '仅支持导入 .spritedeck 格式的离线卡带包'
    uploadError.value = msg
    toast.error(msg)
    return
  }
  if (file.size > MAX_ARCHIVE_SIZE_BYTES) {
    const msg = '离线包体积超过 500 MB 上限，无法上传'
    uploadError.value = msg
    toast.error(msg)
    return
  }
  if (file.size === 0) {
    const msg = '所选文件为空文件，请重新选择'
    uploadError.value = msg
    toast.error(msg)
    return
  }

  selectedFileName.value = file.name
  uploadProgress.loaded = 0
  uploadProgress.total = file.size
  uploadProgress.percent = 0
  uploadProgress.chunkIndex = 0
  uploadProgress.totalChunks = 1
  stage.value = 'uploading'

  const controller = new AbortController()
  abortController = controller

  try {
    const res = await api.uploadAndInspectCartridgeArchive(file, {
      signal: controller.signal,
      onProgress: (p) => {
        uploadProgress.loaded = p.loaded
        uploadProgress.total = p.total
        uploadProgress.percent = p.percent
        uploadProgress.chunkIndex = p.chunkIndex || 0
        uploadProgress.totalChunks = p.totalChunks || 1
      },
    })
    if (controller.signal.aborted) {
      if (res.staging_token) void api.cancelCartridgeImport(res.staging_token).catch(() => {})
      return
    }
    stagingToken.value = res.staging_token
    inspection.value = res.inspection
    importMode.value = 'mount_cartridge'
    commitError.value = ''
    stage.value = 'preview'
  } catch (err: any) {
    if (err?.name === 'AbortError' || err?.code === 'ERR_CANCELED') {
      return
    }
    const msg = err?.response?.data?.error || err?.message || '上传或校验失败，请重试'
    stage.value = 'select'
    uploadError.value = msg
    toast.error(msg)
  } finally {
    if (abortController === controller) {
      abortController = null
    }
  }
}

async function handleCommit() {
  if (!stagingToken.value || committing.value) return
  committing.value = true
  commitError.value = ''
  try {
    const res = await api.commitCartridgeImport({
      staging_token: stagingToken.value,
      mode: importMode.value,
      auto_mount: true,
    })
    // 已成功提交，清空 stagingToken 防止关闭弹窗时误删
    stagingToken.value = ''
    await cartridgesStore.loadSlots()
    cartridgesStore.bumpRevision()

    if (res.mode === 'mount_cartridge') {
      const title = res.cartridge?.title || inspection.value?.title || '离线卡带'
      if (res.action === 'upgraded') {
        toast.success(`已升级离线卡带「${title}」`)
      } else if (res.action === 'already_exists' || res.idempotent) {
        toast.info(`「${title}」已存在同版本，已确认挂载`)
      } else {
        toast.success(`已挂载离线卡带「${title}」`)
      }
    } else {
      const created = res.created || {}
      const totalCreated = Object.values(created).reduce((acc, n) => acc + (Number(n) || 0), 0)
      const skipped = res.skipped_duplicates || {}
      const totalSkipped = Object.values(skipped).reduce((acc, n) => acc + (Number(n) || 0), 0)
      const subj = res.subject_name ? `「${res.subject_name}」` : '个人库'
      toast.success(
        totalSkipped > 0
          ? `已导入至${subj}（新增 ${totalCreated} 项，跳过重复 ${totalSkipped} 项）`
          : `已导入至${subj}（新增 ${totalCreated} 项）`,
      )
    }

    emit('imported', res)
    emit('update:modelValue', false)
  } catch (err: any) {
    commitError.value = err?.response?.data?.error || err?.message || '导入失败，请稍后重试'
    toast.error(commitError.value)
  } finally {
    committing.value = false
  }
}
</script>
