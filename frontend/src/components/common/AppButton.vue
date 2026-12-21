<template>
  <button
    :type="type"
    :disabled="disabled || loading"
    class="inline-flex items-center justify-center font-semibold select-none transition-all spring-press disabled:opacity-50 disabled:cursor-not-allowed disabled:pointer-events-none"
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
    'bg-apple-blue hover:bg-apple-blue-hover text-white shadow-apple-sm border border-transparent',
  secondary:
    'bg-white/85 hover:bg-white text-apple-gray-700 hover:text-apple-gray-900 border border-black/[0.08] hover:border-black/[0.15] shadow-apple-sm',
  ghost:
    'bg-transparent hover:bg-black/[0.05] text-apple-gray-600 hover:text-apple-gray-900 border border-transparent',
  danger:
    'bg-apple-red hover:bg-red-600 text-white shadow-apple-sm border border-transparent',
  pill:
    'rounded-full bg-white/85 hover:bg-white text-apple-gray-700 hover:text-apple-gray-900 border border-black/[0.08] hover:border-black/[0.15] shadow-apple-sm',
}

const sizeClasses: Record<AppButtonSize | 'pill', string> = {
  xs: 'h-7 px-2.5 text-xs rounded-lg gap-1',
  sm: 'h-[30px] px-3 text-xs rounded-[10px] gap-1.5',
  md: 'h-9 px-4 text-[13px] rounded-xl gap-1.5',
  pill: 'px-3.5 py-1.5 text-xs rounded-full gap-1.5',
}
</script>
