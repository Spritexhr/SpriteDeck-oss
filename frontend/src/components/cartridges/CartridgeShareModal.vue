<template>
  <AppModal
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    :title="cartridge ? `分享口令 · ${cartridge.title}` : '分享口令管理'"
    subtitle="生成一次性或限期兑换口令，好友可一键预览并插入此卡带"
    max-width="lg"
  >
    <div v-if="cartridge" class="space-y-5">
      <!-- 未发版提醒 -->
      <div
        v-if="!cartridge.latest_version"
        class="px-3.5 py-2.5 rounded-lg bg-status-draft-bg dark:bg-dark-status-draft-bg border border-status-draft-border dark:border-dark-status-draft-border text-xs text-status-draft-text dark:text-dark-status-draft-text flex items-start gap-2"
      >
        <AlertTriangle class="w-4 h-4 shrink-0 mt-0.5" :stroke-width="1.5" aria-hidden="true" />
        <span>此卡带尚未发布版本，建议先在「卡带工坊」发布版本后再分享口令给他人兑换。</span>
      </div>

      <!-- 生成新口令表单 -->
      <form @submit.prevent="handleCreate" class="p-4 rounded-xl bg-surface-canvas dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle space-y-3">
        <div class="text-xs font-semibold text-ink-primary dark:text-dark-ink-primary">生成新口令</div>
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div class="sm:col-span-3">
            <label class="block text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary mb-1">口令备注标签（可选）</label>
            <input
              v-model="form.label"
              type="text"
              maxlength="80"
              placeholder="例如：研友交流群 / 室友专属"
              class="apple-input w-full"
            />
          </div>
          <div>
            <label class="block text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary mb-1">最大兑换次数</label>
            <input
              v-model="form.max_uses"
              type="number"
              min="1"
              placeholder="不限次数"
              class="apple-input w-full font-mono"
            />
          </div>
          <div>
            <label class="block text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary mb-1">有效天数</label>
            <input
              v-model="form.expires_days"
              type="number"
              min="1"
              max="3650"
              placeholder="永久有效"
              class="apple-input w-full font-mono"
            />
          </div>
          <div class="flex items-end">
            <button
              type="submit"
              :disabled="creating"
              class="apple-btn-primary w-full"
            >
              {{ creating ? '生成中...' : '+ 生成口令' }}
            </button>
          </div>
        </div>
      </form>

      <!-- 口令列表 -->
      <div class="space-y-2.5">
        <div class="flex items-center justify-between">
          <h4 class="text-xs font-semibold text-ink-primary dark:text-dark-ink-primary">
            已生成的口令（<span class="font-mono tabular-nums">{{ codes.length }}</span>）
          </h4>
          <button
            type="button"
            @click="loadCodes"
            class="text-xs font-medium text-accent dark:text-accent-dark hover:underline"
          >
            刷新
          </button>
        </div>

        <div v-if="loading" class="py-6 text-center text-xs text-ink-secondary dark:text-dark-ink-secondary animate-pulse">
          正在加载分享口令...
        </div>

        <div v-else-if="codes.length === 0" class="py-8 text-center text-xs text-ink-muted dark:text-dark-ink-muted rounded-xl border border-dashed border-border-strong dark:border-dark-border-strong">
          还没有生成任何分享口令
        </div>

        <div v-else class="space-y-2">
          <div
            v-for="item in codes"
            :key="item.id"
            class="p-3 rounded-xl border transition-colors flex flex-col sm:flex-row sm:items-center gap-3"
            :class="
              item.is_active
                ? 'bg-surface-card dark:bg-dark-surface-card border-border-subtle dark:border-dark-border-subtle'
                : 'bg-surface-canvas dark:bg-dark-surface-inset border-border-subtle dark:border-dark-border-subtle opacity-70'
            "
          >
            <div class="min-w-0 flex-1 space-y-1">
              <div class="flex flex-wrap items-center gap-2">
                <code class="px-2 py-0.5 rounded-md bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-ink-primary dark:text-dark-ink-primary font-mono text-xs font-semibold tracking-wide select-all">
                  {{ item.code }}
                </code>
                <span
                  class="px-2 py-0.5 rounded text-xs font-medium border"
                  :class="statusClass(item)"
                >
                  {{ statusText(item) }}
                </span>
                <span v-if="item.label" class="text-xs text-ink-secondary dark:text-dark-ink-secondary font-medium truncate">
                  {{ item.label }}
                </span>
              </div>
              <div class="flex flex-wrap items-center gap-x-3 gap-y-0.5 text-xs text-ink-muted dark:text-dark-ink-muted">
                <span>
                  已用 <strong class="font-mono tabular-nums text-ink-secondary dark:text-dark-ink-secondary">{{ item.used_count }}</strong>
                  <template v-if="item.max_uses"> / {{ item.max_uses }} 次</template>
                  <template v-else> 次（不限）</template>
                </span>
                <span class="font-mono tabular-nums">
                  有效期：{{ item.expires_at ? formatDate(item.expires_at) : '永久' }}
                </span>
              </div>
            </div>

            <div class="flex items-center gap-1.5 shrink-0">
              <button
                type="button"
                @click="copyText(item.code, '已复制分享口令')"
                class="apple-btn-secondary apple-btn-sm"
              >
                复制口令
              </button>
              <button
                type="button"
                @click="copyText(buildShareUrl(item.code), '已复制直达链接')"
                class="h-[1.875rem] px-2.5 rounded-lg text-xs font-medium bg-accent-subtle dark:bg-accent-dark-subtle text-accent dark:text-accent-dark hover:opacity-85 transition-opacity"
              >
                复制链接
              </button>
              <button
                v-if="item.is_active"
                type="button"
                :disabled="revokingId === item.id"
                @click="handleRevoke(item)"
                class="h-[1.875rem] px-2.5 rounded-lg text-xs font-medium text-danger-text dark:text-dark-danger-text hover:bg-danger-bg dark:hover:bg-dark-danger-bg transition-colors disabled:opacity-50"
              >
                撤销
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <template #footer>
      <button
        type="button"
        @click="$emit('update:modelValue', false)"
        class="apple-btn-secondary"
      >
        关闭
      </button>
    </template>
  </AppModal>
</template>

<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import { AlertTriangle } from 'lucide-vue-next'
import AppModal from '@/components/common/AppModal.vue'
import { api } from '@/api/client'
import { useFeedback } from '@/composables/useFeedback'
import type { CartridgeItem, CartridgeShareCode } from '@/types'

const props = defineProps<{
  modelValue: boolean
  cartridge: CartridgeItem | null
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  changed: []
}>()

const { toast, confirmDialog } = useFeedback()

const codes = ref<CartridgeShareCode[]>([])
const loading = ref(false)
const creating = ref(false)
const revokingId = ref<number | null>(null)

const form = reactive({
  label: '',
  max_uses: '' as string | number,
  expires_days: '' as string | number,
})

watch(
  () => [props.modelValue, props.cartridge?.id] as const,
  ([open, id]) => {
    if (open && id) {
      loadCodes()
    }
  },
  { immediate: true }
)

async function loadCodes() {
  if (!props.cartridge) return
  loading.value = true
  try {
    const res = await api.getShareCodes(props.cartridge.id)
    codes.value = res.share_codes || []
  } catch (err: any) {
    toast.error(err?.response?.data?.error || '获取分享口令失败')
  } finally {
    loading.value = false
  }
}

async function handleCreate() {
  if (!props.cartridge) return
  creating.value = true
  try {
    const maxUsesNum = String(form.max_uses).trim() ? Number(form.max_uses) : null
    const expDaysNum = String(form.expires_days).trim() ? Number(form.expires_days) : null
    const res = await api.createShareCode(props.cartridge.id, {
      label: form.label.trim(),
      max_uses: maxUsesNum && maxUsesNum > 0 ? maxUsesNum : null,
      expires_days: expDaysNum && expDaysNum > 0 ? expDaysNum : null,
    })
    codes.value.unshift(res.share_code)
    form.label = ''
    form.max_uses = ''
    form.expires_days = ''
    toast.success(`已生成口令 ${res.share_code.code}`)
    emit('changed')
  } catch (err: any) {
    toast.error(err?.response?.data?.error || '生成分享口令失败')
  } finally {
    creating.value = false
  }
}

async function handleRevoke(item: CartridgeShareCode) {
  const ok = await confirmDialog({
    title: '撤销分享口令？',
    message: `撤销后口令「${item.code}」将无法再用于新用户兑换，已插卡用户不受影响。`,
    confirmText: '确认撤销',
    danger: true,
  })
  if (!ok) return
  revokingId.value = item.id
  try {
    const res = await api.revokeShareCode(item.id)
    const idx = codes.value.findIndex(c => c.id === item.id)
    if (idx !== -1) codes.value[idx] = res.share_code
    toast.success('口令已撤销')
    emit('changed')
  } catch (err: any) {
    toast.error(err?.response?.data?.error || '撤销失败')
  } finally {
    revokingId.value = null
  }
}

function buildShareUrl(code: string): string {
  const origin = typeof window !== 'undefined' ? window.location.origin : ''
  return `${origin}/cartridges/share/${encodeURIComponent(code)}`
}

async function copyText(text: string, successMsg: string) {
  try {
    await navigator.clipboard.writeText(text)
    toast.success(successMsg, 2000)
  } catch {
    toast.info(`请手动复制：${text}`, 4000)
  }
}

function statusText(item: CartridgeShareCode): string {
  if (item.is_revoked) return '已撤销'
  if (item.is_expired) return '已过期'
  if (item.is_exhausted) return '已用尽'
  return '有效'
}

function statusClass(item: CartridgeShareCode): string {
  if (item.is_active) {
    return 'bg-status-mounted-bg dark:bg-dark-status-mounted-bg text-status-mounted-text dark:text-dark-status-mounted-text border-status-mounted-border dark:border-dark-status-mounted-border'
  }
  return 'bg-status-unmounted-bg dark:bg-dark-status-unmounted-bg text-status-unmounted-text dark:text-dark-status-unmounted-text border-status-unmounted-border dark:border-dark-status-unmounted-border'
}

function formatDate(iso: string): string {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
</script>
