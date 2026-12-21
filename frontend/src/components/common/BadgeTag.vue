<template>
  <span 
    class="inline-flex items-center px-2.5 py-0.5 rounded-lg text-xs font-semibold tracking-tight border select-none transition-colors"
    :class="variantClasses"
  >
    <slot />
  </span>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(defineProps<{
  variant?: 'primary' | 'subject' | 'year' | 'calc' | 'choice' | 'fill' | 'judge' | 'concept' | 'trap' | 'method' | 'success' | 'warning' | 'danger' | 'neutral'
}>(), {
  variant: 'neutral'
})

const variantClasses = computed(() => {
  switch (props.variant) {
    case 'primary':
      return 'bg-blue-500/10 text-apple-blue border-blue-500/20'
    case 'subject':
      return 'bg-indigo-500/10 text-apple-indigo border-indigo-500/20'
    case 'year':
      return 'bg-black/[0.04] text-apple-gray-700 border-black/[0.08] font-mono'
    case 'calc':
      return 'bg-purple-500/10 text-apple-purple border-purple-500/20'
    case 'choice':
      return 'bg-sky-500/10 text-sky-700 border-sky-500/20'
    case 'fill':
      return 'bg-teal-500/10 text-teal-700 border-teal-500/20'
    case 'judge':
      return 'bg-orange-500/10 text-orange-700 border-orange-500/20'
    case 'concept':
      return 'bg-rose-500/10 text-apple-red border-rose-500/20'
    case 'danger':
      return 'bg-rose-500/10 text-apple-red border-rose-500/20'
    case 'trap':
      return 'bg-amber-500/10 text-amber-700 border-amber-500/20'
    case 'warning':
      return 'bg-amber-500/10 text-amber-700 border-amber-500/20'
    case 'method':
      return 'bg-indigo-500/10 text-apple-indigo border-indigo-500/20'
    case 'success':
      return 'bg-emerald-500/10 text-apple-green border-emerald-500/20'
    case 'neutral':
    default:
      return 'bg-black/[0.03] text-apple-gray-600 border-black/[0.06]'
  }
})
</script>
