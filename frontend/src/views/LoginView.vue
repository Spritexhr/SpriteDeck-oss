<template>
  <div class="min-h-screen w-full flex items-center justify-center bg-surface-canvas dark:bg-dark-surface-canvas text-ink-primary dark:text-dark-ink-primary p-4 sm:p-6 relative overflow-hidden selection:bg-accent/20 selection:text-ink-primary dark:selection:bg-accent-dark/30 dark:selection:text-dark-ink-primary">
    <!-- 右上角轻量亮暗切换 -->
    <button
      type="button"
      @click="toggleTheme"
      :aria-label="isDark ? '切换为亮色模式' : '切换为暗色模式'"
      :title="isDark ? '切换为亮色模式' : '切换为暗色模式'"
      class="fixed top-4 right-4 z-20 w-9 h-9 rounded-lg border border-border-subtle dark:border-dark-border-subtle bg-surface-card dark:bg-dark-surface-card text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset inline-flex items-center justify-center transition-colors"
    >
      <Sun v-if="isDark" class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
      <Moon v-else class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
    </button>

    <!-- 登录 / 首次初始化暖纸卡片容器 -->
    <div class="w-full max-w-[400px] relative z-10">
      <div class="bg-surface-card dark:bg-dark-surface-card rounded-xl border border-border-subtle dark:border-dark-border-subtle shadow-overlay-light dark:shadow-overlay-dark p-7 sm:p-8 transition-colors">
        <!-- 头部品牌字标（对齐侧栏星芒徽标 + Newsreader 衬线） -->
        <div class="text-center space-y-2.5 mb-7">
          <div class="inline-flex items-center justify-center gap-2.5">
            <svg
              class="w-7 h-7 text-accent dark:text-accent-dark shrink-0"
              viewBox="0 0 24 24"
              fill="none"
              aria-hidden="true"
            >
              <path
                d="M12 2.5l1.95 6.05L19.5 6.5l-2.95 5.5 5.45 2.5-6.05 1.1L17.5 21.5l-5.5-3.45L6.5 21.5l1.55-5.9L2 14.5l5.45-2.5L4.5 6.5l5.55 2.05L12 2.5z"
                fill="currentColor"
              />
            </svg>
            <h1 class="font-serif text-[26px] font-medium tracking-[-0.02em] text-ink-primary dark:text-dark-ink-primary leading-none">
              SpriteDeck
            </h1>
          </div>
          <p class="text-xs sm:text-sm text-ink-secondary dark:text-dark-ink-secondary">
            {{ isSetupMode ? edition.setupSubtitle : edition.loginSubtitle }}
          </p>
        </div>

        <!-- 首次初始化提示条 -->
        <div
          v-if="isSetupMode"
          class="mb-5 px-3.5 py-2.5 rounded-lg bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle border-l-2 border-l-accent dark:border-l-accent-dark text-ink-secondary dark:text-dark-ink-secondary text-xs leading-relaxed"
        >
          检测到系统尚未创建账号。请设置唯一所有者账号与强密码，完成后将自动关闭初始化入口与公开注册。
        </div>

        <!-- 错误提示横幅 -->
        <transition name="fade">
          <div
            v-if="errorMessage"
            role="alert"
            class="mb-5 px-3.5 py-2.5 rounded-lg bg-danger-bg dark:bg-dark-danger-bg border border-danger-text/25 dark:border-dark-danger-text/30 text-danger-text dark:text-dark-danger-text text-xs flex items-center gap-2 font-medium animate-shake"
          >
            <AlertCircle class="w-4 h-4 shrink-0" :stroke-width="1.5" aria-hidden="true" />
            <span class="flex-1">{{ errorMessage }}</span>
          </div>
        </transition>

        <!-- 表单区 -->
        <form @submit.prevent="handleSubmit" class="space-y-4">
          <!-- 用户名 -->
          <div class="space-y-1.5">
            <label for="login-username" class="block text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary">
              用户名
            </label>
            <div class="relative flex items-center">
              <User class="w-4 h-4 text-ink-muted dark:text-dark-ink-muted absolute left-3 pointer-events-none" :stroke-width="1.5" aria-hidden="true" />
              <input
                id="login-username"
                ref="usernameInputRef"
                v-model="username"
                type="text"
                autocomplete="username"
                required
                :placeholder="isSetupMode ? '设置所有者用户名（如 owner）' : '请输入登录用户名'"
                class="apple-input w-full !pl-9 !pr-3.5 !h-10"
              />
            </div>
          </div>

          <!-- 邮箱（仅首次初始化可选） -->
          <div v-if="isSetupMode" class="space-y-1.5">
            <label for="login-email" class="block text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary">
              邮箱（可选）
            </label>
            <div class="relative flex items-center">
              <Mail class="w-4 h-4 text-ink-muted dark:text-dark-ink-muted absolute left-3 pointer-events-none" :stroke-width="1.5" aria-hidden="true" />
              <input
                id="login-email"
                v-model="email"
                type="email"
                autocomplete="email"
                placeholder="name@example.com（可留空）"
                class="apple-input w-full !pl-9 !pr-3.5 !h-10"
              />
            </div>
          </div>

          <!-- 密码 -->
          <div class="space-y-1.5">
            <label for="login-password" class="block text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary">
              密码
            </label>
            <div class="relative flex items-center">
              <Lock class="w-4 h-4 text-ink-muted dark:text-dark-ink-muted absolute left-3 pointer-events-none" :stroke-width="1.5" aria-hidden="true" />
              <input
                id="login-password"
                v-model="password"
                :type="showPassword ? 'text' : 'password'"
                :autocomplete="isSetupMode ? 'new-password' : 'current-password'"
                required
                :placeholder="isSetupMode ? '请设置至少 8 位强密码' : '请输入密码'"
                class="apple-input w-full !pl-9 !pr-10 !h-10"
              />
              <button
                type="button"
                @click="showPassword = !showPassword"
                class="absolute right-2.5 w-7 h-7 rounded-md inline-flex items-center justify-center text-ink-muted dark:text-dark-ink-muted hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
                :aria-label="showPassword ? '隐藏密码' : '显示密码'"
                :title="showPassword ? '隐藏密码' : '显示密码'"
              >
                <EyeOff v-if="showPassword" class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
                <Eye v-else class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
              </button>
            </div>
          </div>

          <!-- 确认密码（仅首次初始化） -->
          <div v-if="isSetupMode" class="space-y-1.5">
            <label for="login-confirm-password" class="block text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary">
              确认密码
            </label>
            <div class="relative flex items-center">
              <CheckCircle2 class="w-4 h-4 text-ink-muted dark:text-dark-ink-muted absolute left-3 pointer-events-none" :stroke-width="1.5" aria-hidden="true" />
              <input
                id="login-confirm-password"
                v-model="confirmPassword"
                :type="showPassword ? 'text' : 'password'"
                autocomplete="new-password"
                required
                placeholder="请再次输入密码"
                class="apple-input w-full !pl-9 !pr-3.5 !h-10"
              />
            </div>
          </div>

          <!-- 唯一暖炭黑实心主按钮 -->
          <div class="pt-1.5">
            <button
              type="submit"
              :disabled="loading || statusLoading"
              class="apple-btn-primary w-full !h-10 text-sm"
            >
              <Loader2 v-if="loading" class="w-4 h-4 animate-spin" :stroke-width="1.75" aria-hidden="true" />
              <span v-if="isSetupMode">{{ loading ? '正在初始化...' : '创建唯一账号并进入' }}</span>
              <span v-else>{{ loading ? '正在验证身份...' : '登录' }}</span>
            </button>
          </div>
        </form>

        <!-- 账号模式说明 -->
        <p class="mt-4 text-center text-xs text-ink-muted dark:text-dark-ink-muted leading-relaxed">
          {{ isSetupMode ? edition.setupAccountHint : edition.loginAccountHint }}
        </p>

        <!-- 底部安全与版本信息 -->
        <div class="mt-6 pt-4 border-t border-border-subtle dark:border-dark-border-subtle flex items-center justify-between text-xs text-ink-muted dark:text-dark-ink-muted">
          <span class="flex items-center gap-1.5">
            <ShieldCheck class="w-3.5 h-3.5 text-status-mounted-text dark:text-dark-status-mounted-text shrink-0" :stroke-width="1.5" aria-hidden="true" />
            <span>{{ edition.loginFooterSecurity }}</span>
          </span>
          <span class="font-mono tabular-nums">{{ edition.versionBadge }}</span>
        </div>
      </div>

      <p class="mt-4 text-center text-xs text-ink-muted dark:text-dark-ink-muted">
        轻灵题库 SpriteDeck
      </p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import {
  AlertCircle,
  CheckCircle2,
  Eye,
  EyeOff,
  Loader2,
  Lock,
  Mail,
  Moon,
  ShieldCheck,
  Sun,
  User,
} from 'lucide-vue-next'
import { useAuthStore } from '@/stores/auth'
import { useTheme } from '@/composables/useTheme'
import { getEditionCopy } from '@/config/edition'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const { isDark, toggleTheme } = useTheme()
const edition = computed(() => getEditionCopy(authStore.isSingleUserMode))

const username = ref('')
const email = ref('')
const password = ref('')
const confirmPassword = ref('')
const showPassword = ref(false)
const loading = ref(false)
const statusLoading = ref(true)
const isSetupMode = ref(false)
const errorMessage = ref('')
const usernameInputRef = ref<HTMLInputElement | null>(null)

onMounted(async () => {
  try {
    const status = await authStore.fetchAuthStatus()
    isSetupMode.value = !status.initialized && status.allow_setup
  } catch {
    isSetupMode.value = false
  } finally {
    statusLoading.value = false
    usernameInputRef.value?.focus()
  }
})

async function handleSubmit() {
  if (isSetupMode.value) {
    await handleSetup()
  } else {
    await handleLogin()
  }
}

async function handleSetup() {
  if (!username.value.trim() || !password.value) {
    errorMessage.value = '请填写用户名和密码'
    return
  }
  if (password.value !== confirmPassword.value) {
    errorMessage.value = '两次输入的密码不一致'
    return
  }

  errorMessage.value = ''
  loading.value = true

  try {
    const res = await authStore.setupOwner({
      username: username.value.trim(),
      password: password.value,
      confirm_password: confirmPassword.value,
      email: email.value.trim(),
    })
    if (res.success) {
      const redirect = (route.query.redirect as string) || '/'
      router.replace(redirect)
    } else {
      errorMessage.value = res.message || '初始化失败'
    }
  } catch (err: any) {
    errorMessage.value = err.message || '初始化异常，请稍后重试'
  } finally {
    loading.value = false
  }
}

async function handleLogin() {
  if (!username.value.trim() || !password.value) {
    errorMessage.value = '请输入用户名和密码'
    return
  }

  errorMessage.value = ''
  loading.value = true

  try {
    const res = await authStore.login(username.value.trim(), password.value)
    if (res.success) {
      const redirect = (route.query.redirect as string) || '/'
      router.replace(redirect)
    } else {
      errorMessage.value = res.message || '用户名或密码错误'
    }
  } catch (err: any) {
    errorMessage.value = err.message || '登录异常，请稍后重试'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

@keyframes shake {
  0%, 100% { transform: translateX(0); }
  20%, 60% { transform: translateX(-4px); }
  40%, 80% { transform: translateX(4px); }
}
.animate-shake {
  animation: shake 0.35s ease-in-out;
}
</style>
