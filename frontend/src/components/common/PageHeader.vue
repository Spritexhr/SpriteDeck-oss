<template>
  <header class="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-3">
    <div class="min-w-0 space-y-1">
      <div v-if="$slots.prefix" class="flex items-center gap-2">
        <slot name="prefix" />
      </div>
      <div class="flex items-baseline gap-2.5 flex-wrap min-w-0">
        <h1 class="font-serif text-[26px] font-medium text-ink-primary dark:text-dark-ink-primary tracking-[-0.02em] leading-tight">
          {{ title }}
        </h1>
        <slot name="badge" />
      </div>
      <p
        v-if="subtitle || $slots.subtitle"
        class="text-xs sm:text-sm leading-normal text-ink-secondary dark:text-dark-ink-secondary"
      >
        <slot name="subtitle">{{ subtitle }}</slot>
      </p>
    </div>

    <div v-if="$slots.actions" class="flex items-center gap-2 flex-wrap shrink-0 self-start sm:self-auto">
      <slot name="actions" />
    </div>
  </header>
</template>

<script setup lang="ts">
withDefaults(
  defineProps<{
    title: string
    subtitle?: string
  }>(),
  {
    subtitle: '',
  }
)
</script>
