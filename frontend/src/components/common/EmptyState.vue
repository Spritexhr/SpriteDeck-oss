<template>
  <div
    class="bg-surface-card dark:bg-dark-surface-card rounded-xl border border-border-subtle dark:border-dark-border-subtle text-center flex flex-col items-center justify-center"
    :class="compact ? 'py-8 px-4' : 'py-14 px-6'"
  >
    <div
      v-if="$slots.icon"
      class="w-10 h-10 mb-3 rounded-lg bg-surface-inset dark:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary flex items-center justify-center"
      aria-hidden="true"
    >
      <slot name="icon" />
    </div>
    <div v-else-if="icon" class="text-3xl sm:text-4xl mb-3 select-none" aria-hidden="true">
      {{ icon }}
    </div>
    <h3 class="font-serif text-lg font-medium text-ink-primary dark:text-dark-ink-primary">
      {{ title }}
    </h3>
    <p v-if="description" class="text-xs sm:text-sm text-ink-secondary dark:text-dark-ink-secondary mt-1.5 max-w-md leading-relaxed">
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
