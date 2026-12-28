<template>
  <div class="space-y-1.5" @click.stop>
    <div class="flex items-center justify-between gap-2">
      <div class="flex items-center gap-1.5">
        <span
          class="w-1.5 h-1.5 rounded-full shrink-0"
          :class="
            variant === 'answer'
              ? 'bg-status-mounted-text dark:bg-dark-status-mounted-text'
              : 'bg-accent dark:bg-accent-dark'
          "
        ></span>
        <span
          class="text-xs font-medium tracking-tight"
          :class="
            variant === 'answer'
              ? 'text-status-mounted-text dark:text-dark-status-mounted-text'
              : 'text-ink-secondary dark:text-dark-ink-secondary'
          "
        >
          {{ label }}
        </span>
      </div>
      <span class="text-xs text-ink-muted dark:text-dark-ink-muted">点击放大</span>
    </div>

    <button
      type="button"
      @click="emit('preview', src, caption || label)"
      class="group relative inline-flex max-w-full rounded-xl overflow-hidden border bg-surface-card dark:bg-dark-surface-card p-1.5 hover:border-border-strong dark:hover:border-dark-border-strong transition-colors cursor-zoom-in"
      :class="
        variant === 'answer'
          ? 'border-status-mounted-border dark:border-dark-status-mounted-border'
          : 'border-border-subtle dark:border-dark-border-subtle'
      "
      :title="`点击全屏放大查看${label}`"
    >
      <img
        :src="src"
        :alt="caption || label"
        class="object-contain rounded-lg transition-transform duration-200 group-hover:scale-[1.01]"
        :class="compact ? 'max-h-48' : 'max-h-80'"
      />
      <div class="absolute inset-0 bg-ink-primary/45 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center text-surface-canvas text-xs font-medium pointer-events-none">
        点击放大查看
      </div>
    </button>
  </div>
</template>

<script setup lang="ts">
withDefaults(
  defineProps<{
    src: string
    label: string
    caption?: string
    variant?: 'diagram' | 'answer'
    compact?: boolean
  }>(),
  {
    caption: '',
    variant: 'diagram',
    compact: false,
  }
)

const emit = defineEmits<{
  preview: [url: string, title: string]
}>()
</script>
