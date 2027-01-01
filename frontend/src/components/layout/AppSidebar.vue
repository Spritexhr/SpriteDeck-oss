<template>
  <aside
    class="fixed inset-y-0 left-0 z-50 bg-surface-sidebar dark:bg-dark-surface-sidebar border-r border-border-subtle dark:border-dark-border-subtle flex flex-col min-h-0 transition-[width,transform] duration-200 ease-apple-spring sm:static sm:translate-x-0 select-none"
    :class="[
      isOpen ? 'translate-x-0 shadow-overlay-light dark:shadow-overlay-dark w-[236px] max-w-[85vw]' : '-translate-x-full',
      isCollapsed ? 'sm:w-[60px]' : 'sm:w-[236px]'
    ]"
  >
    <!-- 顶部品牌行（无底部分割线，对齐 Claude 侧栏头部） -->
    <div
      class="pt-3.5 pb-2 px-3 flex items-center shrink-0"
      :class="isCollapsed ? 'justify-center px-2 flex-col gap-2' : 'justify-between gap-2'"
    >
      <router-link
        to="/"
        @click="blurOnPointerClick"
        class="flex items-center gap-2 overflow-hidden rounded-lg px-1 py-1 hover:bg-surface-inset/70 dark:hover:bg-dark-surface-inset/70 transition-colors"
        :title="isCollapsed ? 'SpriteDeck 轻灵题库' : undefined"
      >
        <!-- 极简陶土滑卡 S 品牌徽标 -->
        <BrandMark class="w-5 h-5 text-accent dark:text-accent-dark shrink-0" />
        <span
          v-if="!isCollapsed"
          class="font-serif text-[17px] font-medium text-ink-primary dark:text-dark-ink-primary tracking-[-0.015em] leading-none truncate"
        >
          SpriteDeck
        </span>
      </router-link>

      <!-- 桌面端折叠/展开按钮 -->
      <button
        type="button"
        @click="blurOnPointerClick($event); $emit('toggle-collapse')"
        class="hidden sm:inline-flex w-7 h-7 items-center justify-center rounded-md text-ink-muted dark:text-dark-ink-muted hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors shrink-0"
        :title="isCollapsed ? '展开侧边栏 (⌘B)' : '折叠侧边栏 (⌘B)'"
        :aria-label="isCollapsed ? '展开侧边栏' : '折叠侧边栏'"
      >
        <PanelLeftOpen v-if="isCollapsed" class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
        <PanelLeftClose v-else class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
      </button>

      <!-- 移动端关闭抽屉按钮 -->
      <button
        type="button"
        @click="$emit('close')"
        class="sm:hidden w-8 h-8 inline-flex items-center justify-center text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary rounded-md hover:bg-surface-inset dark:hover:bg-dark-surface-inset shrink-0"
        aria-label="关闭菜单"
      >
        <X class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
      </button>
    </div>

    <!-- 全局搜索触发行（移入侧栏顶部，对齐 Claude Search） -->
    <div class="px-2.5 pb-1 shrink-0">
      <button
        type="button"
        @click="blurOnPointerClick($event); $emit('open-search'); $emit('close')"
        class="w-full h-9 flex items-center rounded-lg text-sm text-ink-secondary dark:text-dark-ink-secondary hover:bg-surface-inset dark:hover:bg-dark-surface-inset hover:text-ink-primary dark:hover:text-dark-ink-primary transition-colors"
        :class="isCollapsed ? 'justify-center px-0' : 'px-3 gap-2.5 justify-between'"
        :title="isCollapsed ? '全站检索 (⌘K)' : undefined"
        aria-label="全站快速检索"
      >
        <span class="flex items-center gap-2.5 min-w-0">
          <Search class="w-4 h-4 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span v-if="!isCollapsed" class="truncate font-normal">搜索</span>
        </span>
        <kbd
          v-if="!isCollapsed"
          class="font-mono text-xs text-ink-muted dark:text-dark-ink-muted shrink-0"
        >
          ⌘K
        </kbd>
      </button>
    </div>

    <!-- 主导航菜单清单（按使用频次与学习闭环分组） -->
    <nav aria-label="主导航" class="flex-1 min-h-0 px-2.5 pt-1 pb-2 overflow-y-auto overflow-x-hidden">
      <div
        v-for="(group, groupIndex) in navGroups"
        :key="group.key"
        class="space-y-0.5"
      >
        <template v-if="group.label">
          <div
            v-if="isCollapsed"
            class="my-2 mx-1.5 border-t border-border-subtle dark:border-dark-border-subtle"
            aria-hidden="true"
          ></div>
          <div
            v-else
            class="px-3 pt-4 pb-1 text-xs font-medium text-ink-muted dark:text-dark-ink-muted select-none"
          >
            {{ group.label }}
          </div>
        </template>
        <div
          v-else-if="groupIndex > 0"
          class="my-2 mx-1.5 border-t border-border-subtle dark:border-dark-border-subtle"
          aria-hidden="true"
        ></div>

        <router-link
          v-for="item in group.items"
          :key="item.path"
          :to="item.path"
          @click="handleNavClick"
          :aria-current="isActive(item.path) ? 'page' : undefined"
          class="h-9 flex items-center rounded-lg text-sm transition-colors"
          :class="[
            isCollapsed ? 'justify-center px-0' : 'px-3 gap-2.5',
            isActive(item.path)
              ? 'bg-surface-inset dark:bg-dark-surface-inset text-ink-primary dark:text-dark-ink-primary font-medium'
              : 'text-ink-secondary dark:text-dark-ink-secondary hover:bg-surface-inset/75 dark:hover:bg-dark-surface-inset/75 hover:text-ink-primary dark:hover:text-dark-ink-primary font-normal'
          ]"
          :title="isCollapsed ? item.title : undefined"
        >
          <component
            :is="item.icon"
            class="w-4 h-4 shrink-0"
            :class="isActive(item.path) ? 'text-ink-primary dark:text-dark-ink-primary' : 'text-ink-secondary dark:text-dark-ink-secondary'"
            :stroke-width="1.5"
            aria-hidden="true"
          />
          <span v-if="!isCollapsed" class="truncate">{{ item.title }}</span>

          <span
            v-if="!isCollapsed && (item.hasDot || item.badge)"
            class="ml-auto flex items-center gap-1.5 shrink-0"
          >
            <span
              v-if="item.hasDot"
              class="w-1.5 h-1.5 rounded-full bg-accent dark:bg-accent-dark shrink-0"
              title="有卡带新版本可升级"
            ></span>
            <span
              v-if="item.badge"
              class="text-xs font-mono tabular-nums px-1.5 py-0.5 rounded-md bg-surface-card/80 dark:bg-dark-surface-card/80 text-ink-secondary dark:text-dark-ink-secondary leading-none"
            >
              {{ item.badge }}
            </span>
          </span>
        </router-link>
      </div>
    </nav>

    <!-- 底部锚定区：轻盈番茄钟 + 账户与实用工具脚栏 -->
    <div class="shrink-0 border-t border-border-subtle/80 dark:border-dark-border-subtle/80 p-2.5 space-y-2">
      <PomodoroTimer :collapsed="!!isCollapsed" />

      <!-- 展开态账户与实用脚栏 -->
      <div
        v-if="!isCollapsed"
        class="flex items-center justify-between gap-1.5 px-1.5 pt-1"
      >
        <div
          v-if="authStore.user"
          class="flex items-center gap-2 min-w-0 flex-1"
          :title="authStore.user.is_superuser ? edition.superuserTooltip : edition.normalUserTooltip"
        >
          <span
            class="w-7 h-7 rounded-full bg-ink-primary dark:bg-dark-ink-primary text-surface-canvas dark:text-dark-surface-sidebar text-xs font-medium inline-flex items-center justify-center shrink-0"
            aria-hidden="true"
          >
            {{ userInitial }}
          </span>
          <span class="text-xs font-medium text-ink-primary dark:text-dark-ink-primary truncate">
            {{ authStore.user.username }}
          </span>
        </div>
        <div
          v-else-if="authStore.isGuestPreview"
          class="flex items-center gap-1.5 min-w-0 flex-1"
        >
          <router-link
            :to="buildAuthLocation('login', route.fullPath)"
            class="h-7 px-2.5 rounded-md bg-ink-primary hover:bg-btn-primary-hover dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover text-surface-canvas dark:text-dark-surface-sidebar text-xs font-medium inline-flex items-center gap-1 whitespace-nowrap transition-colors"
          >
            <LogIn class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
            <span>{{ authStore.registrationEnabled ? '登录 / 注册' : '登录' }}</span>
          </router-link>
        </div>
        <div v-else class="flex-1"></div>

        <div class="flex items-center gap-0.5 shrink-0">
          <button
            type="button"
            @click="blurOnPointerClick($event); $emit('open-mcp')"
            aria-label="AI MCP 接入"
            title="AI MCP 接入与个人令牌"
            class="w-7 h-7 rounded-md text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset inline-flex items-center justify-center transition-colors"
          >
            <Plug class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
          </button>

          <button
            type="button"
            @click="blurOnPointerClick($event); toggleTheme()"
            :aria-label="isDark ? '切换为亮色模式' : '切换为暗色模式'"
            :title="isDark ? '切换为亮色模式' : '切换为暗色模式'"
            class="w-7 h-7 rounded-md text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset inline-flex items-center justify-center transition-colors"
          >
            <Sun v-if="isDark" class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
            <Moon v-else class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
          </button>

          <a
            v-if="authStore.canAccessAdmin"
            :href="getAdminUrl('/admin/')"
            target="_blank"
            rel="noopener noreferrer"
            @click.prevent="handleOpenAdmin($event)"
            class="h-7 px-1.5 rounded-md text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset inline-flex items-center gap-0.5 transition-colors whitespace-nowrap"
            title="自动登录打开 Django Admin 管理后台维护数据"
            aria-label="打开 Django Admin 管理后台"
          >
            <span>Admin</span>
            <ArrowUpRight class="w-3 h-3 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          </a>

          <button
            v-if="authStore.user"
            type="button"
            @click="handleLogout"
            class="w-7 h-7 rounded-md text-ink-secondary dark:text-dark-ink-secondary hover:text-danger-text dark:hover:text-dark-danger-text hover:bg-danger-bg dark:hover:bg-dark-danger-bg inline-flex items-center justify-center transition-colors"
            title="退出登录"
            aria-label="退出登录"
          >
            <LogOut class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
          </button>
        </div>
      </div>

      <!-- 折叠态工具栏 -->
      <div v-else class="flex flex-col items-center gap-1 pt-1">
        <button
          type="button"
          @click="blurOnPointerClick($event); $emit('open-mcp')"
          aria-label="AI MCP 接入"
          title="AI MCP 接入与个人令牌"
          class="w-8 h-8 rounded-md text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset inline-flex items-center justify-center transition-colors"
        >
          <Plug class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
        </button>

        <button
          type="button"
          @click="blurOnPointerClick($event); toggleTheme()"
          :aria-label="isDark ? '切换为亮色模式' : '切换为暗色模式'"
          :title="isDark ? '切换为亮色模式' : '切换为暗色模式'"
          class="w-8 h-8 rounded-md text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset inline-flex items-center justify-center transition-colors"
        >
          <Sun v-if="isDark" class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
          <Moon v-else class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
        </button>

        <a
          v-if="authStore.canAccessAdmin"
          :href="getAdminUrl('/admin/')"
          target="_blank"
          rel="noopener noreferrer"
          @click.prevent="handleOpenAdmin($event)"
          class="w-8 h-8 rounded-md text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset inline-flex items-center justify-center transition-colors"
          title="自动登录打开 Django Admin 管理后台"
          aria-label="打开 Django Admin 管理后台"
        >
          <ArrowUpRight class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
        </a>

        <button
          v-if="authStore.user"
          type="button"
          @click="handleLogout"
          class="w-8 h-8 rounded-md text-ink-secondary dark:text-dark-ink-secondary hover:text-danger-text dark:hover:text-dark-danger-text hover:bg-danger-bg dark:hover:bg-dark-danger-bg inline-flex items-center justify-center transition-colors"
          title="退出登录"
          aria-label="退出登录"
        >
          <LogOut class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
        </button>

        <router-link
          v-else-if="authStore.isGuestPreview"
          :to="buildAuthLocation('login', route.fullPath)"
          class="w-8 h-8 rounded-md text-ink-primary dark:text-dark-ink-primary bg-surface-inset dark:bg-dark-surface-inset hover:bg-border-subtle dark:hover:bg-dark-border-subtle inline-flex items-center justify-center transition-colors"
          :title="authStore.registrationEnabled ? '登录 / 注册' : '登录'"
          :aria-label="authStore.registrationEnabled ? '登录或注册' : '登录'"
        >
          <LogIn class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
        </router-link>
      </div>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { computed, type Component } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowUpRight,
  BookOpen,
  Calendar,
  CheckCircle2,
  FileText,
  Layers,
  LayoutGrid,
  LogIn,
  LogOut,
  Moon,
  Network,
  Package,
  PanelLeftClose,
  PanelLeftOpen,
  Plug,
  Search,
  Sun,
  X,
} from 'lucide-vue-next'
import { getAdminUrl, openAdminPage } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { useCartridgesStore } from '@/stores/cartridges'
import { useFeedback } from '@/composables/useFeedback'
import { useTheme } from '@/composables/useTheme'
import { getEditionCopy } from '@/config/edition'
import { buildAuthLocation } from '@/utils/guestAccess'
import BrandMark from '@/components/common/BrandMark.vue'
import PomodoroTimer from '@/components/layout/PomodoroTimer.vue'

defineProps<{
  isOpen: boolean
  isCollapsed?: boolean
}>()

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'toggle-collapse'): void
  (e: 'open-search'): void
  (e: 'open-mcp'): void
}>()

// 仅在真实指针点击时主动失焦，防止 SPA 无刷新切换后焦点停留在侧栏链接上并触发残留焦点框；
// 键盘回车 (detail === 0) 与 Tab 导航保留完整焦点与 :focus-visible 焦点环。
function blurOnPointerClick(e: MouseEvent) {
  if (e.detail > 0) {
    (e.currentTarget as HTMLElement | null)?.blur()
  }
}

function handleNavClick(e: MouseEvent) {
  blurOnPointerClick(e)
  emit('close')
}

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const cartridgesStore = useCartridgesStore()
const edition = computed(() => getEditionCopy(authStore.isSingleUserMode))
const { confirmDialog, toast } = useFeedback()
const { isDark, toggleTheme } = useTheme()

function handleOpenAdmin(e: MouseEvent) {
  blurOnPointerClick(e)
  void openAdminPage('/admin/', (msg) => toast.error(msg))
}

const userInitial = computed(() => {
  const name = authStore.user?.username?.trim() || 'U'
  return name.slice(0, 1).toUpperCase()
})

function isActive(path: string): boolean {
  if (path === '/') return route.path === '/'
  return route.path === path || route.path.startsWith(path + '/')
}

async function handleLogout() {
  const confirmed = await confirmDialog({
    title: '退出当前账号？',
    message: '退出后将返回登录页面。',
    confirmText: '退出登录',
    cancelText: '取消',
    danger: true,
  })
  if (confirmed) {
    await authStore.logout()
    router.replace('/login')
  }
}

interface NavItem {
  title: string
  path: string
  icon: Component
  badge?: string | number
  hasDot?: boolean
}

interface NavGroup {
  key: string
  label?: string
  items: NavItem[]
}

const navGroups = computed<NavGroup[]>(() => [
  {
    key: 'overview',
    items: [
      { title: '学习总览', path: '/', icon: LayoutGrid },
    ],
  },
  {
    key: 'practice',
    label: '练习复盘',
    items: [
      { title: '题库试卷', path: '/questions', icon: BookOpen },
      { title: '错题本', path: '/mistakes', icon: CheckCircle2 },
      { title: '学习日志', path: '/daily-log', icon: Calendar },
    ],
  },
  {
    key: 'knowledge',
    label: '知识沉淀',
    items: [
      { title: '考点目录', path: '/knowledge-tree', icon: Layers },
      { title: '思维导图', path: '/mindmap', icon: Network },
      { title: '学科笔记', path: '/sparks', icon: FileText },
    ],
  },
  {
    key: 'resources',
    label: '资源扩展',
    items: [
      {
        title: '卡带中心',
        path: '/cartridges',
        icon: Package,
        badge: cartridgesStore.mountedCount > 0 ? cartridgesStore.mountedCount : undefined,
        hasDot: cartridgesStore.pendingUpdatesCount > 0,
      },
    ],
  },
])
</script>
