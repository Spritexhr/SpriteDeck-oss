<template>
  <div class="inline-flex items-center gap-0.5 select-none" :title="`难度评定: ${value} / 5 星`">
    <svg
      v-for="i in 5"
      :key="i"
      class="w-3.5 h-3.5 transition-colors"
      :class="i <= value ? 'text-amber-400 fill-amber-400 drop-shadow-[0_1px_2px_rgba(251,191,36,0.2)]' : 'text-black/10 fill-black/10'"
      viewBox="0 0 24 24"
      stroke="currentColor"
      stroke-width="1.25"
    >
      <path stroke-linecap="round" stroke-linejoin="round" d="M11.049 2.927c.3-.921 1.603-.921 1.902 0l1.519 4.674a1 1 0 00.95.69h4.915c.969 0 1.371 1.24.588 1.81l-3.976 2.888a1 1 0 00-.363 1.118l1.518 4.674c.3.922-.755 1.688-1.538 1.118l-3.976-2.888a1 1 0 00-1.176 0l-3.976 2.888c-.783.57-1.838-.197-1.538-1.118l1.518-4.674a1 1 0 00-.363-1.118l-3.976-2.888c-.784-.57-.38-1.81.588-1.81h4.914a1 1 0 00.951-.69l1.519-4.674z" />
    </svg>
  </div>
</template>

<script setup lang="ts">
defineProps<{
  value: number
}>()
</script>
