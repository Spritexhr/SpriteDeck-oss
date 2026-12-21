<template>
  <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
    <div class="min-w-0 space-y-1">
      <div v-if="$slots.prefix" class="flex items-center gap-2">
        <slot name="prefix" />
      </div>
      <div class="flex items-center gap-2.5 flex-wrap">
        <h1 class="text-xl sm:text-2xl font-bold text-apple-gray-900 tracking-tight leading-tight">
          {{ title }}
        </h1>
        <slot name="badge" />
      </div>
      <p v-if="subtitle" class="text-xs sm:text-sm text-apple-gray-500 font-medium">
        {{ subtitle }}
      </p>
    </div>

    <div v-if="$slots.actions" class="flex items-center gap-2 flex-wrap shrink-0">
      <slot name="actions" />
    </div>
  </div>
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
