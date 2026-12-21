<template>
  <div
    class="glass-card rounded-2xl border border-black/[0.05] text-center flex flex-col items-center justify-center"
    :class="compact ? 'py-8 px-4' : 'py-14 px-6'"
  >
    <div v-if="icon" class="text-3xl sm:text-4xl mb-3 select-none" aria-hidden="true">
      {{ icon }}
    </div>
    <h3 class="text-sm sm:text-base font-bold text-apple-gray-800">
      {{ title }}
    </h3>
    <p v-if="description" class="text-xs sm:text-sm text-apple-gray-500 mt-1.5 max-w-md leading-relaxed">
      {{ description }}
    </p>
    <div v-if="$slots.action" class="mt-4 flex items-center justify-center gap-2 flex-wrap">
      <slot name="action" />
    </div>
  </div>
</template>

<script setup lang="ts">
withDefaults(
  defineProps<{
    icon?: string
    title: string
    description?: string
    compact?: boolean
  }>(),
  {
    icon: '',
    description: '',
    compact: false,
  }
)
</script>
