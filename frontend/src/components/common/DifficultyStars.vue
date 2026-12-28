<template>
  <div class="inline-flex items-center gap-0.5 select-none" :title="`难度评定: ${value} / 5 星`">
    <Star
      v-for="i in 5"
      :key="i"
      class="w-3.5 h-3.5 transition-colors"
      :class="
        i <= value
          ? 'text-status-draft-text fill-status-draft-text dark:text-dark-status-draft-text dark:fill-dark-status-draft-text'
          : 'text-border-strong fill-transparent dark:text-dark-border-strong'
      "
      :stroke-width="1.5"
      aria-hidden="true"
    />
  </div>
</template>

<script setup lang="ts">
import { Star } from 'lucide-vue-next'

defineProps<{
  value: number
}>()
</script>
