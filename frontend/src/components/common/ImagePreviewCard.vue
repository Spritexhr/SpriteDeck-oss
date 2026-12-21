<template>
  <div class="space-y-1.5" @click.stop>
    <div class="flex items-center justify-between gap-2">
      <div class="flex items-center gap-1.5">
        <span
          class="w-1.5 h-1.5 rounded-full shrink-0"
          :class="variant === 'answer' ? 'bg-emerald-500' : 'bg-apple-blue'"
        ></span>
        <span
          class="text-xs font-bold tracking-tight"
          :class="variant === 'answer' ? 'text-emerald-800' : 'text-apple-gray-700'"
        >
          {{ label }}
        </span>
      </div>
      <span class="text-[11px] text-apple-gray-400 font-medium">点击放大</span>
    </div>

    <button
      type="button"
      @click="emit('preview', src, caption || label)"
      class="group relative inline-flex max-w-full rounded-xl overflow-hidden border bg-white p-1.5 shadow-xs hover:shadow-apple-md transition-all spring-press cursor-zoom-in"
      :class="variant === 'answer' ? 'border-emerald-500/20' : 'border-black/[0.08]'"
      :title="`点击全屏放大查看${label}`"
    >
      <img
        :src="src"
        :alt="caption || label"
        class="object-contain rounded-lg transition-transform duration-200 group-hover:scale-[1.01]"
        :class="compact ? 'max-h-48' : 'max-h-80'"
      />
      <div class="absolute inset-0 bg-black/35 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center text-white text-xs font-semibold pointer-events-none">
        点击放大查看 ↗
      </div>
    </button>
  </div>
</template>

<script setup lang="ts">
const props = withDefaults(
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
