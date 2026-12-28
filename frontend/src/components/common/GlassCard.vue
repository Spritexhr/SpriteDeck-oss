<template>
  <div
    class="bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl relative overflow-hidden transition-colors"
    :class="[
      hoverable ? 'cursor-pointer hover:border-border-strong dark:hover:border-dark-border-strong' : '',
      paddings[padding || 'md']
    ]"
  >
    <slot />
  </div>
</template>

<script setup lang="ts">
withDefaults(defineProps<{
  hoverable?: boolean
  padding?: 'none' | 'sm' | 'md' | 'lg' | 'xl'
}>(), {
  hoverable: false,
  padding: 'md',
})

const paddings = {
  none: 'p-0',
  sm: 'p-3 sm:p-4',
  md: 'p-4 sm:p-5 lg:p-6',
  lg: 'p-6 sm:p-7 lg:p-8',
  xl: 'p-8 sm:p-10',
}
</script>
