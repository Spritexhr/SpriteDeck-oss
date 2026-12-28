<template>
  <AppModal
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    :title="cartridge ? `发布新版本 · ${cartridge.title}` : '发布新版本'"
    :subtitle="edition.cartridgePublishSubtitle"
    max-width="md"
  >
    <form id="cartridge-publish-form" @submit.prevent="confirmPublish" class="space-y-3.5">
      <div>
        <label
          for="publish-version"
          class="block text-xs font-semibold text-ink-primary dark:text-dark-ink-primary mb-1"
        >
          语义版本号
        </label>
        <input
          id="publish-version"
          v-model="version"
          type="text"
          placeholder="例如：1.1.0"
          class="apple-input w-full font-mono text-xs"
        />
        <p class="text-xs text-ink-muted dark:text-dark-ink-muted mt-1">留空则由后端自动递增版本号</p>
      </div>
      <div>
        <label
          for="publish-changelog"
          class="block text-xs font-semibold text-ink-primary dark:text-dark-ink-primary mb-1"
        >
          更新日志
        </label>
        <textarea
          id="publish-changelog"
          v-model="changelog"
          rows="3"
          placeholder="简述本次新增或勘误的内容..."
          class="w-full rounded-lg bg-surface-canvas dark:bg-dark-surface-inset border border-border-strong dark:border-dark-border-strong px-3 py-2 text-sm text-ink-primary dark:text-dark-ink-primary placeholder:text-ink-muted dark:placeholder:text-dark-ink-muted focus:outline-none focus:border-accent dark:focus:border-accent-dark resize-none"
        ></textarea>
      </div>
    </form>

    <template #footer>
      <button
        type="button"
        @click="$emit('update:modelValue', false)"
        class="h-9 px-4 rounded-md border border-border-strong dark:border-dark-border-strong text-xs font-medium text-ink-primary dark:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset"
      >
        取消
      </button>
      <button
        type="submit"
        form="cartridge-publish-form"
        :disabled="publishing"
        class="h-9 px-4 rounded-lg bg-ink-primary hover:bg-btn-primary-hover dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover text-surface-canvas dark:text-dark-surface-sidebar text-xs font-medium disabled:opacity-50"
      >
        {{ publishing ? '发布中...' : '确认发布快照' }}
      </button>
    </template>
  </AppModal>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import AppModal from '@/components/common/AppModal.vue'
import { api } from '@/api/client'
import { getEditionCopy } from '@/config/edition'
import { useFeedback } from '@/composables/useFeedback'
import type { CartridgeItem } from '@/types'

const props = defineProps<{
  modelValue: boolean
  cartridge: CartridgeItem | null
  singleUserMode?: boolean
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  published: []
}>()

const { toast } = useFeedback()
const edition = computed(() => getEditionCopy(Boolean(props.singleUserMode)))
const version = ref('')
const changelog = ref('')
const publishing = ref(false)

watch(
  () => [props.modelValue, props.cartridge?.id] as const,
  async ([open, id]) => {
    if (!open || !id) return
    version.value = ''
    changelog.value = ''
    try {
      const detail = await api.getCartridgeDetail(id)
      if (detail.cartridge.next_version_suggestion) {
        version.value = detail.cartridge.next_version_suggestion
      }
    } catch {
      // 忽略建议版本号拉取失败
    }
  }
)

async function confirmPublish() {
  if (!props.cartridge) return
  publishing.value = true
  try {
    const res = await api.publishCartridge(props.cartridge.id, {
      version: version.value.trim() || undefined,
      changelog: changelog.value.trim(),
    })
    toast.success(`已发布 v${res.release.version} 快照`)
    emit('update:modelValue', false)
    emit('published')
  } catch (err: any) {
    toast.error(err?.response?.data?.error || '发布版本失败')
  } finally {
    publishing.value = false
  }
}
</script>
