<template>
  <AppModal
    :model-value="authStore.guestAuthPrompt.open"
    title="登录或注册后继续操作"
    subtitle="当前为公共只读预览模式"
    max-width="sm"
    @update:model-value="(val) => { if (!val) authStore.closeGuestAuthPrompt() }"
  >
    <div class="space-y-4">
      <div class="px-3.5 py-3 rounded-lg bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle border-l-2 border-l-accent dark:border-l-accent-dark text-xs leading-relaxed text-ink-secondary dark:text-dark-ink-secondary">
        {{ promptMessage }}
      </div>

      <div class="space-y-2">
        <button
          v-if="authStore.registrationEnabled"
          type="button"
          @click="goToAuth('register')"
          class="apple-btn-primary w-full !h-10 text-sm"
        >
          {{ authStore.registrationRequiresInvite ? '凭邀请码注册' : '立即注册' }}
        </button>

        <button
          type="button"
          @click="goToAuth('login')"
          class="w-full h-10 rounded-lg border border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-sm font-medium text-ink-primary dark:text-dark-ink-primary transition-colors"
        >
          已有账号，去登录
        </button>

        <button
          type="button"
          @click="authStore.closeGuestAuthPrompt()"
          class="w-full h-9 rounded-lg text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset/70 dark:hover:bg-dark-surface-inset/70 transition-colors"
        >
          继续预览
        </button>
      </div>
    </div>
  </AppModal>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppModal from '@/components/common/AppModal.vue'
import { useAuthStore } from '@/stores/auth'
import { DEFAULT_GUEST_PROMPT_MESSAGE, buildAuthLocation } from '@/utils/guestAccess'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const promptMessage = computed(() => authStore.guestAuthPrompt.message || DEFAULT_GUEST_PROMPT_MESSAGE)

function goToAuth(mode: 'login' | 'register') {
  const targetRedirect = authStore.guestAuthPrompt.redirect || route.fullPath
  authStore.closeGuestAuthPrompt()
  void router.push(buildAuthLocation(mode, targetRedirect))
}
</script>
