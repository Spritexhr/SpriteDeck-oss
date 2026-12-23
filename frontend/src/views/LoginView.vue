<template>
  <div class="min-h-screen w-full flex items-center justify-center bg-[#F5F5F7] p-4 sm:p-6 relative overflow-hidden selection:bg-apple-blue/15 selection:text-apple-blue">
    <!-- 环境微光弥散光斑 (Apple Ambient Radiance) -->
    <div class="absolute -top-32 -left-32 w-96 h-96 bg-blue-500/10 rounded-full blur-3xl pointer-events-none"></div>
    <div class="absolute top-1/2 -right-32 w-96 h-96 bg-purple-500/10 rounded-full blur-3xl pointer-events-none"></div>
    <div class="absolute -bottom-32 left-1/3 w-80 h-80 bg-indigo-500/10 rounded-full blur-3xl pointer-events-none"></div>

    <!-- 登录 / 首次初始化卡片容器 -->
    <div class="w-full max-w-md relative z-10">
      <div class="bg-white/80 backdrop-blur-2xl rounded-3xl border border-white/80 shadow-[0_20px_50px_rgba(0,0,0,0.08)] p-7 sm:p-9 transition-all duration-300">
        <!-- 头部 Branding -->
        <div class="text-center space-y-3 mb-6">
          <div class="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-gradient-to-tr from-apple-blue to-blue-400 text-white shadow-lg shadow-apple-blue/20 ring-4 ring-white/60 mx-auto">
            <svg class="w-8 h-8" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
            </svg>
          </div>
          <div>
            <h1 class="text-2xl font-bold tracking-tight text-apple-gray-900">轻灵题库 SpriteDeck</h1>
            <p class="text-xs sm:text-sm text-apple-gray-500 mt-1 font-medium">
              {{ isSetupMode ? edition.setupSubtitle : edition.loginSubtitle }}
            </p>
          </div>
        </div>

        <!-- 首次初始化提示条 -->
        <div
          v-if="isSetupMode"
          class="mb-5 p-3 rounded-2xl bg-blue-500/10 border border-blue-500/20 text-blue-700 text-xs leading-relaxed font-medium"
        >
          检测到系统尚未创建账号。请设置唯一所有者账号与强密码，完成后将自动关闭初始化入口与公开注册。
        </div>

        <!-- 错误提示横幅 -->
        <transition name="fade">
          <div
            v-if="errorMessage"
            class="mb-5 p-3 rounded-2xl bg-red-500/10 border border-red-500/20 text-red-600 text-xs sm:text-sm flex items-center gap-2.5 font-medium animate-shake"
          >
            <svg class="w-4 h-4 shrink-0 text-red-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
            </svg>
            <span class="flex-1">{{ errorMessage }}</span>
          </div>
        </transition>

        <!-- 表单区 -->
        <form @submit.prevent="handleSubmit" class="space-y-3.5">
          <!-- 用户名 -->
          <div class="space-y-1">
            <label class="block text-xs font-semibold text-apple-gray-700 tracking-wide">
              用户名
            </label>
            <div class="relative flex items-center">
              <div class="absolute left-3.5 text-apple-gray-400 pointer-events-none">
                <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
                </svg>
              </div>
              <input
                ref="usernameInputRef"
                v-model="username"
                type="text"
                autocomplete="username"
                required
                :placeholder="isSetupMode ? '设置所有者用户名（如 owner）' : '请输入登录用户名'"
                class="w-full pl-10 pr-4 py-2.5 text-sm rounded-xl bg-black/[0.03] hover:bg-black/[0.05] focus:bg-white border border-black/[0.08] focus:border-apple-blue focus:ring-4 focus:ring-apple-blue/15 text-apple-gray-900 placeholder:text-apple-gray-400 font-medium transition-all outline-none"
              />
            </div>
          </div>

          <!-- 邮箱（仅首次初始化可选） -->
          <div v-if="isSetupMode" class="space-y-1">
            <label class="block text-xs font-semibold text-apple-gray-700 tracking-wide">
              邮箱（可选）
            </label>
            <div class="relative flex items-center">
              <div class="absolute left-3.5 text-apple-gray-400 pointer-events-none">
                <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" />
                </svg>
              </div>
              <input
                v-model="email"
                type="email"
                autocomplete="email"
                placeholder="name@example.com（可留空）"
                class="w-full pl-10 pr-4 py-2.5 text-sm rounded-xl bg-black/[0.03] hover:bg-black/[0.05] focus:bg-white border border-black/[0.08] focus:border-apple-blue focus:ring-4 focus:ring-apple-blue/15 text-apple-gray-900 placeholder:text-apple-gray-400 font-medium transition-all outline-none"
              />
            </div>
          </div>

          <!-- 密码 -->
          <div class="space-y-1">
            <label class="block text-xs font-semibold text-apple-gray-700 tracking-wide">
              密码
            </label>
            <div class="relative flex items-center">
              <div class="absolute left-3.5 text-apple-gray-400 pointer-events-none">
                <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z" />
                </svg>
              </div>
              <input
                v-model="password"
                :type="showPassword ? 'text' : 'password'"
                :autocomplete="isSetupMode ? 'new-password' : 'current-password'"
                required
                :placeholder="isSetupMode ? '请设置至少 8 位强密码' : '请输入密码'"
                class="w-full pl-10 pr-11 py-2.5 text-sm rounded-xl bg-black/[0.03] hover:bg-black/[0.05] focus:bg-white border border-black/[0.08] focus:border-apple-blue focus:ring-4 focus:ring-apple-blue/15 text-apple-gray-900 placeholder:text-apple-gray-400 font-medium transition-all outline-none"
              />
              <button
                type="button"
                @click="showPassword = !showPassword"
                class="absolute right-3 p-1 text-apple-gray-400 hover:text-apple-gray-600 transition-colors cursor-pointer"
                title="切换密码明文/密文"
              >
                <svg v-if="!showPassword" class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
                </svg>
                <svg v-else class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M9.878 9.878l4.242 4.242M9.88 9.88l-3.29-3.29m7.532 7.532l3.29 3.29M3 3l18 18" />
                </svg>
              </button>
            </div>
          </div>

          <!-- 确认密码（仅首次初始化） -->
          <div v-if="isSetupMode" class="space-y-1">
            <label class="block text-xs font-semibold text-apple-gray-700 tracking-wide">
              确认密码
            </label>
            <div class="relative flex items-center">
              <div class="absolute left-3.5 text-apple-gray-400 pointer-events-none">
                <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
              </div>
              <input
                v-model="confirmPassword"
                :type="showPassword ? 'text' : 'password'"
                autocomplete="new-password"
                required
                placeholder="请再次输入密码"
                class="w-full pl-10 pr-4 py-2.5 text-sm rounded-xl bg-black/[0.03] hover:bg-black/[0.05] focus:bg-white border border-black/[0.08] focus:border-apple-blue focus:ring-4 focus:ring-apple-blue/15 text-apple-gray-900 placeholder:text-apple-gray-400 font-medium transition-all outline-none"
              />
            </div>
          </div>

          <!-- 提交按钮 -->
          <div class="pt-3">
            <button
              type="submit"
              :disabled="loading || statusLoading"
              class="w-full py-2.5 px-4 rounded-xl bg-apple-blue hover:bg-blue-600 active:scale-[0.98] text-white font-semibold text-sm shadow-md shadow-apple-blue/25 hover:shadow-lg hover:shadow-apple-blue/30 transition-all flex items-center justify-center gap-2 cursor-pointer disabled:opacity-60 disabled:pointer-events-none"
            >
              <svg
                v-if="loading"
                class="w-4 h-4 animate-spin"
                fill="none"
                viewBox="0 0 24 24"
              >
                <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
              </svg>
              <span v-if="isSetupMode">{{ loading ? '正在初始化...' : '创建唯一账号并进入' }}</span>
              <span v-else>{{ loading ? '正在验证身份...' : '登 录' }}</span>
            </button>
          </div>
        </form>

        <!-- 账号模式说明 -->
        <div class="mt-4 text-center">
          <p class="text-xs text-apple-gray-400 font-medium">
            {{ isSetupMode ? edition.setupAccountHint : edition.loginAccountHint }}
          </p>
        </div>

        <!-- 底部说明 -->
        <div class="mt-6 pt-5 border-t border-black/[0.06] flex items-center justify-between text-[11px] text-apple-gray-400">
          <span class="flex items-center gap-1">
            <svg class="w-3.5 h-3.5 text-apple-green" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
            </svg>
            {{ edition.loginFooterSecurity }}
          </span>
          <span class="font-mono">{{ edition.versionBadge }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { getEditionCopy } from '@/config/edition'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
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
  } catch (e) {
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
