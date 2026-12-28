<template>
  <div
    v-if="totalPages > 1"
    class="flex flex-wrap items-center justify-between gap-3 pt-2"
  >
    <span class="text-xs font-normal text-ink-secondary dark:text-dark-ink-secondary font-mono tabular-nums">
      <template v-if="total !== undefined">
        共 <strong class="text-ink-primary dark:text-dark-ink-primary font-medium">{{ total }}</strong> 条 ·
      </template>
      第 <strong class="text-ink-primary dark:text-dark-ink-primary font-medium">{{ page }}</strong> / {{ totalPages }} 页
    </span>

    <div class="flex items-center gap-2">
      <button
        type="button"
        :disabled="page <= 1"
        @click="$emit('change', page - 1)"
        class="apple-btn-secondary apple-btn-sm disabled:opacity-40 disabled:cursor-not-allowed"
      >
        ← 上一页
      </button>
      <button
        type="button"
        :disabled="page >= totalPages"
        @click="$emit('change', page + 1)"
        class="apple-btn-secondary apple-btn-sm disabled:opacity-40 disabled:cursor-not-allowed"
      >
        下一页 →
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
defineProps<{
  page: number
  totalPages: number
  total?: number
}>()

defineEmits<{
  change: [page: number]
}>()
</script>
