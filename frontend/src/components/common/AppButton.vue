<template>
  <button
    :type="type"
    :disabled="disabled || loading"
    class="inline-flex items-center justify-center font-medium select-none transition-colors spring-press disabled:opacity-50 disabled:cursor-not-allowed disabled:pointer-events-none"
    :class="[
      variantClasses[variant],
      sizeClasses[variant === 'pill' ? 'pill' : size],
      block ? 'w-full' : ''
    ]"
  >
    <svg
      v-if="loading"
      class="w-3.5 h-3.5 animate-spin shrink-0"
      fill="none"
      viewBox="0 0 24 24"
      aria-hidden="true"
    >
      <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="3" />
      <path class="opacity-85" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
    </svg>
    <slot />
  </button>
</template>

<script setup lang="ts">
export type AppButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'pill'
export type AppButtonSize = 'xs' | 'sm' | 'md'

withDefaults(
  defineProps<{
    variant?: AppButtonVariant
    size?: AppButtonSize
    type?: 'button' | 'submit' | 'reset'
    loading?: boolean
    disabled?: boolean
    block?: boolean
  }>(),
  {
    variant: 'secondary',
    size: 'md',
    type: 'button',
    loading: false,
    disabled: false,
    block: false,
  }
)

const variantClasses: Record<AppButtonVariant, string> = {
  primary:
    'bg-ink-primary hover:bg-btn-primary-hover text-surface-canvas dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover dark:text-dark-surface-sidebar border border-transparent',
  secondary:
    'bg-surface-card hover:bg-surface-inset text-ink-primary border border-border-strong dark:bg-dark-surface-card dark:hover:bg-dark-surface-inset dark:text-dark-ink-primary dark:border-dark-border-strong',
  ghost:
    'bg-transparent hover:bg-surface-inset text-ink-secondary hover:text-ink-primary dark:hover:bg-dark-surface-inset dark:text-dark-ink-secondary dark:hover:text-dark-ink-primary border border-transparent',
  danger:
    'bg-danger-text hover:opacity-90 text-white border border-transparent',
  pill:
    'rounded-full bg-surface-card hover:bg-surface-inset text-ink-primary border border-border-strong dark:bg-dark-surface-card dark:hover:bg-dark-surface-inset dark:text-dark-ink-primary dark:border-dark-border-strong',
}

const sizeClasses: Record<AppButtonSize | 'pill', string> = {
  xs: 'min-h-7 px-2.5 text-xs rounded-md gap-1',
  sm: 'min-h-8 px-3 text-xs rounded-lg gap-1.5',
  md: 'min-h-9 px-4 text-sm rounded-lg gap-1.5',
  pill: 'px-3.5 py-1.5 text-xs rounded-full gap-1.5',
}
</script>
