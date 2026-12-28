<template>
  <AppModal
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    title="口令兑换插卡"
    subtitle="输入分享口令（如 SD-XXXX-XXXX）或完整分享链接，预览后即可一键插入"
    max-width="md"
  >
    <form id="cartridge-redeem-form" @submit.prevent="handleSubmit" class="space-y-3">
      <div>
        <label
          for="redeem-code-input"
          class="block text-xs font-semibold text-ink-primary dark:text-dark-ink-primary mb-1.5"
        >
          分享口令或链接
        </label>
        <input
          id="redeem-code-input"
          ref="inputRef"
          v-model="rawInput"
          type="text"
          autocomplete="off"
          placeholder="SD-XXXX-XXXX 或 https://.../cartridges/share/..."
          class="apple-input w-full font-mono text-xs"
        />
        <p class="text-xs text-ink-muted dark:text-dark-ink-muted mt-1.5">
          兑换前会先打开目录预览，确认无误再插入卡带盒。
        </p>
      </div>
    </form>

    <template #footer>
      <button
        type="button"
        @click="$emit('update:modelValue', false)"
        class="h-9 px-4 rounded-md border border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card text-xs font-medium text-ink-primary dark:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset"
      >
        取消
      </button>
      <button
        type="submit"
        form="cartridge-redeem-form"
        :disabled="!rawInput.trim() || loading"
        class="h-9 px-4 rounded-lg bg-ink-primary hover:bg-btn-primary-hover dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover text-surface-canvas dark:text-dark-surface-sidebar text-xs font-medium disabled:opacity-50"
      >
        {{ loading ? '识别中...' : '识别并预览' }}
      </button>
    </template>
  </AppModal>
</template>

<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import AppModal from '@/components/common/AppModal.vue'
import { extractShareCode } from '@/utils/cartridgeDisplay'
import { useCartridgesStore } from '@/stores/cartridges'
import { useFeedback } from '@/composables/useFeedback'

const props = defineProps<{
  modelValue: boolean
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  preview: [payload: { cartridgeId: number; shareCode: string }]
}>()

const cartridgesStore = useCartridgesStore()
const { toast } = useFeedback()

const rawInput = ref('')
const loading = ref(false)
const inputRef = ref<HTMLInputElement | null>(null)

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      nextTick(() => inputRef.value?.focus())
    }
  }
)

async function handleSubmit() {
  const code = extractShareCode(rawInput.value)
  if (!code) return
  loading.value = true
  try {
    const res = await cartridgesStore.redeemCode(code, true)
    rawInput.value = ''
    emit('update:modelValue', false)
    emit('preview', { cartridgeId: res.cartridge.id, shareCode: res.share_code.code })
  } catch (err: any) {
    toast.error(err?.response?.data?.error || '口令无效或已过期')
  } finally {
    loading.value = false
  }
}
</script>
