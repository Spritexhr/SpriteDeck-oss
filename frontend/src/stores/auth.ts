import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { api } from '@/api/client'
import type { AuthUser } from '@/types'

export const useAuthStore = defineStore('auth', () => {
  const tokenKey = 'knowledge_auth_token'
  const userKey = 'knowledge_auth_user'

  const sessionToken = ref<string>(localStorage.getItem(tokenKey) || '')
  
  let initialUser: AuthUser | null = null
  try {
    const saved = localStorage.getItem(userKey)
    if (saved) {
      initialUser = JSON.parse(saved)
    }
  } catch (e) {
    initialUser = null
  }
  const user = ref<AuthUser | null>(initialUser)
  const loading = ref<boolean>(false)

  const isAuthenticated = computed(() => !!sessionToken.value && !!user.value)

  function setAuth(token: string, userData: AuthUser) {
    sessionToken.value = token
    user.value = userData
    localStorage.setItem(tokenKey, token)
    localStorage.setItem(userKey, JSON.stringify(userData))
  }

  function clearAuth() {
    sessionToken.value = ''
    user.value = null
    localStorage.removeItem(tokenKey)
    localStorage.removeItem(userKey)
  }

  async function fetchAuthStatus() {
    return api.getAuthStatus()
  }

  async function setupOwner(payload: { username: string; password: string; confirm_password?: string; email?: string }) {
    loading.value = true
    try {
      const res = await api.setupOwner(payload)
      if (res.success && res.user && res.session_id) {
        setAuth(res.session_id, res.user)
        return { success: true, message: res.message || '初始化成功' }
      }
      return { success: false, message: res.message || '初始化失败' }
    } catch (err: any) {
      const msg = err.response?.data?.message || err.message || '初始化失败，请检查输入或服务状态'
      return { success: false, message: msg }
    } finally {
      loading.value = false
    }
  }

  async function login(username: string, password: string) {
    loading.value = true
    try {
      const res = await api.login(username, password)
      if (res.success && res.user && res.session_id) {
        setAuth(res.session_id, res.user)
        return { success: true, message: res.message || '登录成功' }
      } else {
        return { success: false, message: res.message || '用户名或密码错误' }
      }
    } catch (err: any) {
      const msg = err.response?.data?.message || err.message || '登录失败，请检查网络或服务状态'
      return { success: false, message: msg }
    } finally {
      loading.value = false
    }
  }

  async function register(payload: { username: string; password: string; confirm_password?: string; email?: string }) {
    loading.value = true
    try {
      const res = await api.register(payload)
      if (res.success && res.user && res.session_id) {
        setAuth(res.session_id, res.user)
        return { success: true, message: res.message || '注册成功' }
      } else {
        return { success: false, message: res.message || '注册失败' }
      }
    } catch (err: any) {
      const msg = err.response?.data?.message || err.message || '注册失败，请稍后重试'
      return { success: false, message: msg }
    } finally {
      loading.value = false
    }
  }

  async function logout() {
    try {
      await api.logout()
    } catch (e) {
      // 忽略登出失败，前端强制清除
    } finally {
      clearAuth()
    }
  }

  async function checkAuth(): Promise<boolean> {
    if (!sessionToken.value) {
      clearAuth()
      return false
    }
    try {
      const res = await api.getMe()
      if (res.authenticated && res.user) {
        user.value = res.user
        localStorage.setItem(userKey, JSON.stringify(res.user))
        return true
      } else {
        clearAuth()
        return false
      }
    } catch (e) {
      clearAuth()
      return false
    }
  }

  return {
    user,
    sessionToken,
    isAuthenticated,
    loading,
    setAuth,
    clearAuth,
    fetchAuthStatus,
    setupOwner,
    login,
    register,
    logout,
    checkAuth,
  }
})
