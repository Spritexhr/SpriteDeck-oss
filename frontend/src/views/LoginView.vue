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

    <!-- 登录 / 注册 / 首次初始化暖纸卡片容器 -->
    <div class="w-full max-w-[420px] relative z-10">
      <div class="bg-surface-card dark:bg-dark-surface-card rounded-xl border border-border-subtle dark:border-dark-border-subtle shadow-overlay-light dark:shadow-overlay-dark p-7 sm:p-8 transition-colors">
        <!-- 头部品牌字标（滑卡 S 徽标 + Newsreader 衬线） -->
        <div class="text-center space-y-2.5 mb-6">
          <div class="inline-flex items-center justify-center gap-2.5">
            <BrandMark class="w-7 h-7 text-accent dark:text-accent-dark shrink-0" />
            <h1 class="font-serif text-[26px] font-medium tracking-[-0.02em] text-ink-primary dark:text-dark-ink-primary leading-none">
              SpriteDeck
            </h1>
          </div>
          <p class="text-xs sm:text-sm text-ink-secondary dark:text-dark-ink-secondary">
            {{ subtitleText }}
          </p>
        </div>

        <!-- 多用户版：登录 / 邀请码注册 分段切换 -->
        <div
          v-if="showRegisterToggle"
          role="tablist"
          aria-label="登录或注册切换"
          class="apple-segmented-container w-full grid grid-cols-2 mb-5"
        >
          <button
            type="button"
            role="tab"
            :aria-selected="!isRegisterMode"
            @click="switchMode('login')"
            class="apple-segmented-btn justify-center"
            :class="!isRegisterMode ? 'apple-segmented-btn-active' : ''"
          >
            登录
          </button>
          <button
            type="button"
            role="tab"
            :aria-selected="isRegisterMode"
            @click="switchMode('register')"
            class="apple-segmented-btn justify-center"
            :class="isRegisterMode ? 'apple-segmented-btn-active' : ''"
          >
            {{ authStore.registrationRequiresInvite ? '邀请码注册' : '注册账号' }}
          </button>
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
                :placeholder="usernamePlaceholder"
                class="apple-input w-full !pl-9 !pr-3.5 !h-10"
              />
            </div>
          </div>

          <!-- 邀请码（多用户注册且要求邀请码） -->
          <div v-if="isRegisterMode && authStore.registrationRequiresInvite" class="space-y-1.5">
            <label for="login-invite-code" class="block text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary">
              邀请码
            </label>
            <div class="relative flex items-center">
              <Ticket class="w-4 h-4 text-ink-muted dark:text-dark-ink-muted absolute left-3 pointer-events-none" :stroke-width="1.5" aria-hidden="true" />
              <input
                id="login-invite-code"
                v-model="inviteCode"
                type="text"
                autocomplete="off"
                required
                placeholder="请输入内测邀请码"
                class="apple-input w-full !pl-9 !pr-3.5 !h-10"
              />
            </div>
          </div>

          <!-- 邮箱（首次初始化或注册可选） -->
          <div v-if="isSetupMode || isRegisterMode" class="space-y-1.5">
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
                :autocomplete="isSetupMode || isRegisterMode ? 'new-password' : 'current-password'"
                required
                :placeholder="isSetupMode || isRegisterMode ? '请设置至少 8 位密码' : '请输入密码'"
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

          <!-- 确认密码（首次初始化或注册） -->
          <div v-if="isSetupMode || isRegisterMode" class="space-y-1.5">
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

          <!-- 拼图拖动验证码（仅多用户且后端开启时展示） -->
          <SliderCaptcha
            v-if="showCaptcha"
            ref="captchaRef"
            v-model="captchaToken"
          />

          <!-- 唯一暖炭黑实心主按钮 -->
          <div class="pt-1.5">
            <button
              type="submit"
              :disabled="loading || statusLoading"
              class="apple-btn-primary w-full !h-10 text-sm"
            >
              <Loader2 v-if="loading" class="w-4 h-4 animate-spin" :stroke-width="1.75" aria-hidden="true" />
              <span v-if="isSetupMode">{{ loading ? '正在初始化...' : '创建唯一账号并进入' }}</span>
              <span v-else-if="isRegisterMode">{{ loading ? '正在创建账号...' : '注册并进入工作台' }}</span>
              <span v-else>{{ loading ? '正在验证身份...' : '登录' }}</span>
            </button>
          </div>
        </form>

        <!-- 返回公共只读预览链接 -->
        <div
          v-if="!isSetupMode && authStore.guestPreviewEnabled"
          class="mt-4 text-center"
        >
          <router-link
            to="/"
            class="inline-flex items-center gap-1 text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-accent dark:hover:text-accent-dark transition-colors"
          >
            <ArrowLeft class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
            <span>返回公共只读预览</span>
          </router-link>
        </div>

        <!-- 账号模式说明 -->
        <p v-if="accountHint" class="mt-4 text-center text-xs text-ink-muted dark:text-dark-ink-muted leading-relaxed">
          {{ accountHint }}
        </p>

        <!-- 底部版本信息 -->
        <div
          class="mt-6 pt-4 border-t border-border-subtle dark:border-dark-border-subtle flex items-center text-xs text-ink-muted dark:text-dark-ink-muted"
          :class="edition.loginFooterSecurity ? 'justify-between' : 'justify-end'"
        >
          <span v-if="edition.loginFooterSecurity" class="flex items-center gap-1.5">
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
import { ref, computed, onMounted, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Eye,
  EyeOff,
  Loader2,
  Lock,
  Mail,
  Moon,
  ShieldCheck,
  Sun,
  Ticket,
  User,
} from 'lucide-vue-next'
import BrandMark from '@/components/common/BrandMark.vue'
import SliderCaptcha from '@/components/common/SliderCaptcha.vue'
import { useAuthStore } from '@/stores/auth'
import { useCartridgesStore } from '@/stores/cartridges'
import { useTheme } from '@/composables/useTheme'
import { getEditionCopy } from '@/config/edition'
import { sanitizeRedirectPath } from '@/utils/guestAccess'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const cartridgesStore = useCartridgesStore()
const { isDark, toggleTheme } = useTheme()
const edition = computed(() => getEditionCopy(authStore.isSingleUserMode))

const username = ref('')
const inviteCode = ref('')
const email = ref('')
const password = ref('')
const confirmPassword = ref('')
const captchaToken = ref('')
const captchaRef = ref<{ reset: () => void } | null>(null)
const showPassword = ref(false)
const loading = ref(false)
const statusLoading = ref(true)
const isSetupMode = ref(false)
const authMode = ref<'login' | 'register'>(route.query.tab === 'register' ? 'register' : 'login')
const errorMessage = ref('')
const usernameInputRef = ref<HTMLInputElement | null>(null)

const showRegisterToggle = computed(() => !isSetupMode.value && authStore.registrationEnabled)
const isRegisterMode = computed(() => showRegisterToggle.value && authMode.value === 'register')
const showCaptcha = computed(() => !isSetupMode.value && authStore.captchaEnabled)

const subtitleText = computed(() => {
  if (isSetupMode.value) return edition.value.setupSubtitle
  if (isRegisterMode.value) {
    return authStore.registrationRequiresInvite ? '凭内测邀请码开通独立学习空间' : '创建独立个人学习空间'
  }
  return edition.value.loginSubtitle
})

const usernamePlaceholder = computed(() => {
  if (isSetupMode.value) return '设置所有者用户名（如 owner）'
  if (isRegisterMode.value) return '3~32 位字母、数字或下划线'
  return '请输入登录用户名'
})

const accountHint = computed(() => {
  if (isSetupMode.value) return edition.value.setupAccountHint
  if (isRegisterMode.value) return '注册后默认自动挂载公开示范卡带，可随时在卡带盒热插拔'
  if (authStore.registrationEnabled) return ''
  return edition.value.loginAccountHint
})

watch(
  () => route.query.tab,
  (tab) => {
    authMode.value = tab === 'register' ? 'register' : 'login'
    errorMessage.value = ''
  },
)

function resetCaptcha() {
  captchaToken.value = ''
  captchaRef.value?.reset()
}

function switchMode(mode: 'login' | 'register') {
  authMode.value = mode
  errorMessage.value = ''
  if (showCaptcha.value) {
    resetCaptcha()
  }
}

onMounted(async () => {
  try {
    const status = await authStore.fetchAuthStatus()
    isSetupMode.value = !status.initialized && status.allow_setup
    if (!authStore.registrationEnabled) {
      authMode.value = 'login'
    }
  } catch {
    isSetupMode.value = false
  } finally {
    statusLoading.value = false
    usernameInputRef.value?.focus()
  }
})

function finalizeNavigation() {
  cartridgesStore.setScope('all')
  cartridgesStore.bumpRevision()
  const redirect = sanitizeRedirectPath(route.query.redirect as string | undefined)
  void router.replace(redirect)
}

async function handleSubmit() {
  if (isSetupMode.value) {
    await handleSetup()
  } else if (isRegisterMode.value) {
    await handleRegister()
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
      finalizeNavigation()
    } else {
      errorMessage.value = res.message || '初始化失败'
    }
  } catch (err: any) {
    errorMessage.value = err.message || '初始化异常，请稍后重试'
  } finally {
    loading.value = false
  }
}

async function handleRegister() {
  if (!username.value.trim() || !password.value) {
    errorMessage.value = '请填写用户名和密码'
    return
  }
  if (authStore.registrationRequiresInvite && !inviteCode.value.trim()) {
    errorMessage.value = '请输入内测邀请码'
    return
  }
  if (password.value.length < 8) {
    errorMessage.value = '密码长度至少为 8 位'
    return
  }
  if (password.value !== confirmPassword.value) {
    errorMessage.value = '两次输入的密码不一致'
    return
  }
  if (showCaptcha.value && !captchaToken.value) {
    errorMessage.value = '请先向右拖动滑块完成拼图验证'
    return
  }

  errorMessage.value = ''
  loading.value = true

  try {
    const res = await authStore.register({
      username: username.value.trim(),
      password: password.value,
      confirm_password: confirmPassword.value,
      invite_code: inviteCode.value.trim(),
      email: email.value.trim(),
      captcha_token: captchaToken.value,
    })
    if (res.success) {
      finalizeNavigation()
    } else {
      errorMessage.value = res.message || '注册失败'
      if (showCaptcha.value) resetCaptcha()
    }
  } catch (err: any) {
    errorMessage.value = err.message || '注册异常，请稍后重试'
    if (showCaptcha.value) resetCaptcha()
  } finally {
    loading.value = false
  }
}

async function handleLogin() {
  if (!username.value.trim() || !password.value) {
    errorMessage.value = '请输入用户名和密码'
    return
  }
  if (showCaptcha.value && !captchaToken.value) {
    errorMessage.value = '请先向右拖动滑块完成拼图验证'
    return
  }

  errorMessage.value = ''
  loading.value = true

  try {
    const res = await authStore.login(username.value.trim(), password.value, captchaToken.value)
    if (res.success) {
      finalizeNavigation()
    } else {
      errorMessage.value = res.message || '用户名或密码错误'
      if (showCaptcha.value) resetCaptcha()
    }
  } catch (err: any) {
    errorMessage.value = err.message || '登录异常，请稍后重试'
    if (showCaptcha.value) resetCaptcha()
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
