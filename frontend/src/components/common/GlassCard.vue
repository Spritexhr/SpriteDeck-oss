<template>
  <div 
    class="glass-card rounded-2xl relative overflow-hidden transition-all"
    :class="[
      hoverable ? 'spring-hover spring-press cursor-pointer hover:border-black/10' : 'border border-black/[0.05]',
      paddings[padding || 'md']
    ]"
  >
    <!-- 苹果标志性顶边微光高光线 (Light-catching edge) -->
    <div class="absolute inset-x-0 top-0 h-[1px] bg-gradient-to-r from-transparent via-white/90 to-transparent pointer-events-none"></div>
    
    <slot />
  </div>
</template>

<script setup lang="ts">
withDefaults(defineProps<{
  hoverable?: boolean
  padding?: 'none' | 'sm' | 'md' | 'lg' | 'xl'
}>(), {
  hoverable: false,
  padding: 'md'
})

const paddings = {
  none: 'p-0',
  sm: 'p-3 sm:p-4',
  md: 'p-4 sm:p-5 lg:p-6',
  lg: 'p-6 sm:p-7 lg:p-8',
  xl: 'p-8 sm:p-10',
}
</script>
