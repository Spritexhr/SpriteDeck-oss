<template>
  <div class="h-full flex min-h-0 bg-surface-canvas dark:bg-dark-surface-canvas">
    <!-- 左侧克制网格主区 -->
    <section
      class="flex-1 min-w-0 h-full overflow-y-auto px-4 pt-3 sm:pt-7 pb-8 sm:px-6"
      :class="drawerVisible && hasActiveSelection ? 'lg:pl-10 lg:pr-6' : 'lg:px-10'"
    >
      <div class="w-full max-w-6xl mx-auto flex flex-col gap-5">
      <PageHeader
        title="卡带中心"
        :subtitle="edition.cartridgeSubtitle"
      >
        <template #actions>
          <button
            type="button"
            @click="guardGuestAction(() => { importModalOpen = true }, '登录后即可导入 .spritedeck 离线卡带包')"
            class="h-8 px-3 rounded-lg bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary whitespace-nowrap transition-colors"
          >
            导入离线包
          </button>
          <button
            v-if="!isSingleUserMode"
            type="button"
            @click="guardGuestAction(() => { redeemModalOpen = true }, '登录后即可通过分享口令兑换并插入卡带')"
            class="h-8 px-3 rounded-lg bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary whitespace-nowrap transition-colors"
          >
            口令兑换
          </button>
          <button
            type="button"
            @click="openCreateModal"
            class="h-8 px-3.5 rounded-lg bg-ink-primary hover:bg-btn-primary-hover dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover text-surface-canvas dark:text-dark-surface-sidebar text-xs font-medium whitespace-nowrap transition-colors"
          >
            + 制作新卡带
          </button>
        </template>
      </PageHeader>

      <!-- 行 1：紧凑分段 Tab -->
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div
          role="tablist"
          aria-label="卡带视图切换"
          class="apple-segmented-container overflow-x-auto no-scrollbar max-w-full"
        >
          <button
            v-for="(tab, idx) in mainTabs"
            :key="tab.key"
            type="button"
            role="tab"
            :aria-selected="activeTab === tab.key"
            :tabindex="activeTab === tab.key ? 0 : -1"
            @click="switchTab(tab.key)"
            @keydown.right.prevent="focusTabByOffset(idx, 1)"
            @keydown.left.prevent="focusTabByOffset(idx, -1)"
            class="apple-segmented-btn"
            :class="activeTab === tab.key ? 'apple-segmented-btn-active' : ''"
          >
            <span>{{ tab.label }}</span>
            <span
              class="apple-segmented-badge"
              :class="tab.highlight ? '!text-status-draft-text dark:!text-dark-status-draft-text font-semibold' : ''"
            >
              {{ tab.count }}
            </span>
          </button>
        </div>
      </div>

      <!-- 行 2：单行平衡即时搜索与筛选条（无蓝色提交按钮） -->
      <div class="flex flex-wrap items-center justify-between gap-2.5">
        <div class="relative flex-1 min-w-[200px] max-w-xs">
          <Search class="w-4 h-4 text-ink-muted dark:text-dark-ink-muted absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" :stroke-width="1.5" aria-hidden="true" />
          <input
            v-model="searchQuery"
            type="search"
            :aria-label="searchPlaceholder"
            :placeholder="searchPlaceholder"
            class="h-8 w-full pl-8 pr-7 rounded-lg bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong text-xs text-ink-primary dark:text-dark-ink-primary placeholder:text-ink-muted dark:placeholder:text-dark-ink-muted focus:outline-none focus:border-accent dark:focus:border-accent-dark"
          />
          <button
            v-if="searchQuery"
            type="button"
            @click="searchQuery = ''"
            aria-label="清除搜索"
            class="absolute right-2 top-1/2 -translate-y-1/2 text-ink-muted dark:text-dark-ink-muted hover:text-ink-primary dark:hover:text-dark-ink-primary"
          >
            <X class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
          </button>
        </div>

        <!-- 广场内容类型分段（仅卡带广场展示） -->
        <div
          v-if="activeTab === 'catalog'"
          class="apple-segmented-container apple-segmented-sm"
          role="group"
          aria-label="内容类型筛选"
        >
          <button
            v-for="ct in CONTENT_TYPE_OPTIONS"
            :key="ct.value"
            type="button"
            @click="catalogFilter.content_type = ct.value; loadCatalog()"
            class="apple-segmented-btn"
            :class="catalogFilter.content_type === ct.value ? 'apple-segmented-btn-active' : ''"
          >
            {{ ct.label }}
          </button>
        </div>

        <div class="flex items-center gap-2 shrink-0">
          <select
            v-if="activeTab !== 'authored'"
            v-model="subjectFilter"
            @change="activeTab === 'catalog' && loadCatalog()"
            aria-label="按学科筛选"
            class="h-8 pl-2.5 pr-7 rounded-md bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong text-xs font-medium text-ink-primary dark:text-dark-ink-primary"
          >
            <option value="">全部学科</option>
            <option v-for="tag in tagOptions" :key="tag.code" :value="tag.code">
              {{ normalizeSubjectLabel(tag.name, tag.code) }}
            </option>
          </select>

          <select
            v-else-if="!isSingleUserMode"
            v-model="authoredVisibilityFilter"
            aria-label="按可见性筛选"
            class="h-8 pl-2.5 pr-7 rounded-md bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong text-xs font-medium text-ink-primary dark:text-dark-ink-primary"
          >
            <option value="">全部可见性</option>
            <option value="PUBLIC">公开广场</option>
            <option value="UNLISTED">口令可见</option>
            <option value="PRIVATE">仅自己</option>
          </select>

          <select
            v-model="sortBy"
            aria-label="排序方式"
            class="h-8 pl-2.5 pr-7 rounded-md bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong text-xs font-medium text-ink-primary dark:text-dark-ink-primary"
          >
            <option value="recent">{{ activeTab === 'authored' ? '排序：最近更新' : '排序：最近使用' }}</option>
            <option value="questions_desc">题量从高到低</option>
            <option v-if="activeTab === 'catalog'" value="installs_desc">排序：最多插卡</option>
            <option value="title_asc">名称 A-Z</option>
          </select>
        </div>
      </div>

      <!-- 工坊顶部克制可关闭提示条（替代每张卡内冗长草稿占位简介） -->
      <div
        v-if="activeTab === 'authored' && !draftBannerDismissed"
        class="px-3.5 py-2 rounded-lg bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle flex items-center justify-between gap-2 text-xs text-ink-secondary dark:text-dark-ink-secondary"
      >
        <div class="flex items-center gap-2 min-w-0">
          <Info class="w-4 h-4 text-ink-muted dark:text-dark-ink-muted shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span class="truncate">初始草稿需「首次发布」后才会同步至我的卡带盒。</span>
        </div>
        <button
          type="button"
          @click="dismissDraftBanner"
          aria-label="关闭提示"
          class="w-7 h-7 rounded-md inline-flex items-center justify-center text-ink-muted dark:text-dark-ink-muted hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset shrink-0"
        >
          <X class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
        </button>
      </div>

      <!-- 加载骨架 -->
      <div v-if="currentLoading" class="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <div v-for="i in 4" :key="i" class="h-[132px] rounded-xl bg-surface-inset dark:bg-dark-surface-inset animate-pulse"></div>
      </div>

      <!-- Tab 1: 我的卡带盒 -->
      <template v-else-if="activeTab === 'slots'">
        <div
          v-if="cartridgesStore.scopeMode !== 'all'"
          class="px-3.5 py-2 rounded-lg bg-accent-subtle/60 dark:bg-accent-dark-subtle/40 border border-accent/20 dark:border-accent-dark/30 flex items-center justify-between gap-2 text-xs text-ink-primary dark:text-dark-ink-primary"
        >
          <span class="truncate">
            <template v-if="cartridgesStore.scopeMode === 'cartridge' && cartridgesStore.focusedSlot">
              当前聚焦卡带：<strong>{{ cartridgesStore.focusedSlot.title }}</strong>（题库/导图/笔记仅展示此卡内容）
            </template>
            <template v-else>
              当前仅显示个人私有库内容（已隐藏已挂载卡带）
            </template>
          </span>
          <button
            type="button"
            @click="handleClearScope"
            class="h-7 px-2.5 rounded-md bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary whitespace-nowrap shrink-0 transition-colors"
          >
            恢复全部视图
          </button>
        </div>

        <div
          v-if="filteredSlots.length === 0"
          class="rounded-xl bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle p-10 text-center space-y-2"
        >
          <div class="font-serif text-lg font-medium text-ink-primary dark:text-dark-ink-primary">
            {{ cartridgesStore.slots.length === 0 ? '卡带盒还是空的' : '未找到匹配的已安装卡带' }}
          </div>
          <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary">
            {{ cartridgesStore.slots.length === 0 ? edition.cartridgeEmptySlotsHint : '请调整搜索关键词或学科筛选条件。' }}
          </p>
        </div>

        <div v-else class="grid grid-cols-1 xl:grid-cols-2 gap-4 items-stretch">
          <CartridgeCard
            v-for="slot in filteredSlots"
            :key="slot.slot_id"
            :title="slot.title"
            :subject-tag="slot.subject_tag"
            :subject-name="slot.subject_name"
            :stats="slot.stats"
            :badge-text="slot.has_update ? '有更新' : (slot.is_mounted ? '已挂载' : '已拔出')"
            :badge-tone="slot.has_update ? 'draft' : (slot.is_mounted ? 'mounted' : 'unmounted')"
            :dot-tone="slot.is_mounted ? 'mounted' : 'unmounted'"
            :meta-text="`v${slot.installed_version || '0.0.0'}`"
            :selected="selectedSlot?.slot_id === slot.slot_id"
            @select="selectSlot(slot.slot_id)"
          />
        </div>
      </template>

      <!-- Tab 2: 卡带广场 -->
      <template v-else-if="activeTab === 'catalog'">
        <div
          v-if="filteredCatalog.length === 0"
          class="rounded-xl bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle p-10 text-center space-y-2"
        >
          <div class="font-serif text-lg font-medium text-ink-primary dark:text-dark-ink-primary">
            {{ hasActiveCatalogFilter ? '未找到匹配的公开卡带' : '暂无其他作者发布的公开卡带' }}
          </div>
          <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary">
            {{ hasActiveCatalogFilter ? '可调整搜索关键词或学科/类型筛选条件。' : '自己公开发布的卡带可在「卡带工坊」查看与管理。' }}
          </p>
        </div>

        <div v-else class="grid grid-cols-1 xl:grid-cols-2 gap-4 items-stretch">
          <CartridgeCard
            v-for="item in filteredCatalog"
            :key="item.id"
            :title="item.title"
            :subject-tag="item.subject_tag"
            :subject-name="item.subject_name"
            :stats="item.stats"
            :badge-text="catalogBadge(item).text"
            :badge-tone="catalogBadge(item).tone"
            :meta-text="catalogMeta(item)"
            :selected="selectedCatalogItem?.id === item.id"
            @select="selectCatalog(item.id)"
          />
        </div>
      </template>

      <!-- Tab 3: 卡带工坊 -->
      <template v-else>
        <div
          v-if="filteredAuthored.length === 0"
          class="rounded-xl bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle p-10 text-center space-y-2"
        >
          <div class="font-serif text-lg font-medium text-ink-primary dark:text-dark-ink-primary">
            {{ cartridgesStore.authored.length === 0 ? '还没有制作过卡带' : '未找到匹配的卡带' }}
          </div>
          <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary">
            点击右上角「+ 制作新卡带」，把私有试卷、笔记与导图打包发布。
          </p>
        </div>

        <div v-else class="grid grid-cols-1 xl:grid-cols-2 gap-4 items-stretch">
          <CartridgeCard
            v-for="item in filteredAuthored"
            :key="item.id"
            :title="item.title"
            :subject-tag="item.subject_tag"
            :subject-name="item.subject_name"
            :stats="item.stats"
            :badge-text="authoredBadge(item).text"
            :badge-tone="authoredBadge(item).tone"
            :summary-override="!item.latest_version ? '待首次发布 · 发布后同步至卡带盒' : undefined"
            :has-pending-changes="Boolean(item.latest_version && item.needs_publish)"
            :meta-text="authoredMeta(item)"
            :selected="selectedAuthoredItem?.id === item.id"
            @select="selectAuthored(item.id)"
          />
        </div>
      </template>
      </div>
    </section>

    <!-- 右侧 380px 停靠式详情与操作抽屉 -->
    <CartridgeInspectorDrawer
      v-if="drawerVisible"
      :mode="activeTab"
      :single-user-mode="isSingleUserMode"
      :slot-item="selectedSlot"
      :cartridge-item="activeTab === 'catalog' ? selectedCatalogItem : selectedAuthoredItem"
      :busy="actionBusy"
      :is-focused="selectedSlot ? (cartridgesStore.scopeMode === 'cartridge' && cartridgesStore.focusedCartridgeId === selectedSlot.cartridge_id) : false"
      @close="drawerVisible = false"
      @focus="focusAndStudy"
      @clear-focus="handleClearScope"
      @focus-catalog="focusCatalogItem"
      @toggle-mount="handleToggleSlot"
      @upgrade="handleUpgradeSlot"
      @uninstall="handleUninstallSlot"
      @install="handleInstallCatalog"
      @preview-full="openPreview"
      @edit="openEditModal"
      @publish="openPublishModal"
      @open-share="openShareModal"
      @open-share-by-id="openShareById"
      @update-visibility="handleQuickVisibility"
      @update-allow-fork="handleToggleAllowFork"
      @delete-cartridge="handleDeleteCartridge"
      @export-archive="openExportModal"
    />

    <!-- 口令兑换弹窗 -->
    <CartridgeRedeemModal v-if="!isSingleUserMode" v-model="redeemModalOpen" @preview="handleRedeemPreviewed" />

    <!-- 导入离线包弹窗 -->
    <CartridgeImportModal v-model="importModalOpen" @imported="handleArchiveImported" />

    <!-- 导出离线包弹窗 -->
    <CartridgeExportModal
      v-model="exportModalOpen"
      :cartridge-id="exportTarget?.id ?? null"
      :cartridge-title="exportTarget?.title || ''"
      :initial-release-id="exportTarget?.releaseId ?? null"
    />

    <!-- 创建/编辑卡带弹窗 -->
    <CartridgeBuilderModal v-model="builderOpen" :cartridge="editingCartridge" :single-user-mode="isSingleUserMode" @saved="handleBuilderSaved" />

    <!-- 分享口令管理弹窗 -->
    <CartridgeShareModal v-if="!isSingleUserMode" v-model="shareModalOpen" :cartridge="shareTarget" @changed="refreshAll" />

    <!-- 发布新版本弹窗 -->
    <CartridgePublishModal v-model="publishModalOpen" :cartridge="publishTarget" :single-user-mode="isSingleUserMode" @published="handlePublished" />

    <!-- 完整目录预览抽屉（含口令预览与单项复刻） -->
    <CartridgePreviewDrawer
      v-model="previewOpen"
      :identifier="previewIdentifier"
      :share-code="previewShareCode"
      @installed="handlePreviewInstalled"
      @export-archive="openExportModal"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Info, Search, X } from 'lucide-vue-next'
import PageHeader from '@/components/common/PageHeader.vue'
import CartridgeCard, { type CartridgeBadgeTone } from '@/components/cartridges/CartridgeCard.vue'
import CartridgeInspectorDrawer from '@/components/cartridges/CartridgeInspectorDrawer.vue'
import CartridgeRedeemModal from '@/components/cartridges/CartridgeRedeemModal.vue'
import CartridgeImportModal from '@/components/cartridges/CartridgeImportModal.vue'
import CartridgeExportModal from '@/components/cartridges/CartridgeExportModal.vue'
import CartridgePublishModal from '@/components/cartridges/CartridgePublishModal.vue'
import CartridgeBuilderModal from '@/components/cartridges/CartridgeBuilderModal.vue'
import CartridgeShareModal from '@/components/cartridges/CartridgeShareModal.vue'
import CartridgePreviewDrawer from '@/components/cartridges/CartridgePreviewDrawer.vue'
import { api } from '@/api/client'
import { getEditionCopy } from '@/config/edition'
import { useAuthStore } from '@/stores/auth'
import { useCartridgesStore } from '@/stores/cartridges'
import { useFeedback } from '@/composables/useFeedback'
import {
  extractShareCode,
  normalizeSubjectLabel,
  sortCartridgeItems,
  type CartridgeSortKey,
} from '@/utils/cartridgeDisplay'
import type { CartridgeImportCommitResult, CartridgeInstallSlot, CartridgeItem, CartridgeVisibility } from '@/types'

const DRAFT_BANNER_KEY = 'spritedeck_cartridge_draft_banner_dismissed'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const cartridgesStore = useCartridgesStore()
const { toast, confirmDialog } = useFeedback()
const isSingleUserMode = computed(() => authStore.isSingleUserMode)
const isGuestPreview = computed(() => authStore.isGuestPreview)
const edition = computed(() => getEditionCopy(isSingleUserMode.value))

function guardGuestAction(action: () => void, message: string): void {
  if (isGuestPreview.value) {
    authStore.openGuestAuthPrompt(message, route.fullPath)
    return
  }
  action()
}

type MainTab = 'slots' | 'catalog' | 'authored'
const activeTab = ref<MainTab>('slots')

const loadingSlots = ref(false)
const loadingAuthored = ref(false)
const loadingCatalog = ref(false)
const actionBusy = ref(false)

const searchQuery = ref('')
const debouncedSearch = ref('')
let searchTimer: ReturnType<typeof setTimeout> | null = null
const subjectFilter = ref('')
const authoredVisibilityFilter = ref('')
const sortBy = ref<CartridgeSortKey>('recent')

const catalogItems = ref<CartridgeItem[]>([])
const catalogFilter = reactive({ content_type: '' })

const selectedSlotId = ref<number | null>(null)
const selectedCatalogId = ref<number | null>(null)
const selectedAuthoredId = ref<number | null>(null)
const drawerVisible = ref(true)
const draftBannerDismissed = ref(localStorage.getItem(DRAFT_BANNER_KEY) === '1')

const redeemModalOpen = ref(false)
const importModalOpen = ref(false)
const exportModalOpen = ref(false)
const exportTarget = ref<{ id: number; title: string; releaseId?: number | null } | null>(null)
const builderOpen = ref(false)
const editingCartridge = ref<CartridgeItem | null>(null)
const shareModalOpen = ref(false)
const shareTarget = ref<CartridgeItem | null>(null)
const publishModalOpen = ref(false)
const publishTarget = ref<CartridgeItem | null>(null)
const previewOpen = ref(false)
const previewIdentifier = ref<number | string | null>(null)
const previewShareCode = ref<string | null>(null)

const CONTENT_TYPE_OPTIONS = [
  { value: '', label: '全部' },
  { value: 'paper', label: '试卷' },
  { value: 'note', label: '笔记' },
  { value: 'mindmap', label: '导图' },
]

const FALLBACK_TAGS = [
  { code: 'math1', name: '考研数学1' },
  { code: 'math2', name: '考研数学2' },
  { code: 'math3', name: '考研数学3' },
  { code: 'english1', name: '考研英语1' },
  { code: 'english2', name: '考研英语2' },
  { code: 'politics', name: '思想政治' },
  { code: 'cs408', name: '408计算机综合' },
  { code: 'chem803', name: '化工原理' },
  { code: 'custom', name: '自定义学科' },
]

const tagOptions = computed(() =>
  cartridgesStore.standardTags.length > 0 ? cartridgesStore.standardTags : FALLBACK_TAGS
)

const mainTabs = computed(() => {
  const tabs: Array<{ key: MainTab; label: string; count: number | string; highlight: boolean }> = [
    {
      key: 'slots',
      label: '我的卡带盒',
      count: cartridgesStore.pendingUpdatesCount > 0 ? `${cartridgesStore.pendingUpdatesCount} 更新` : cartridgesStore.slots.length,
      highlight: cartridgesStore.pendingUpdatesCount > 0,
    },
  ]
  if (!isSingleUserMode.value) {
    tabs.push({ key: 'catalog', label: '卡带广场', count: catalogItems.value.length, highlight: false })
  }
  if (!isGuestPreview.value) {
    tabs.push({ key: 'authored', label: '卡带工坊', count: cartridgesStore.authored.length, highlight: false })
  }
  return tabs
})

watch([isSingleUserMode, isGuestPreview], ([single, guest]) => {
  if (single) {
    authoredVisibilityFilter.value = ''
    if (activeTab.value === 'catalog') {
      activeTab.value = 'slots'
    }
  }
  if (guest && activeTab.value === 'authored') {
    activeTab.value = 'slots'
  }
})

const searchPlaceholder = computed(() => {
  if (activeTab.value === 'catalog') return '搜索标题、简介或作者...'
  if (activeTab.value === 'authored') return '搜索我制作的卡带...'
  return '搜索卡带名称或学科...'
})

const currentLoading = computed(() => {
  if (activeTab.value === 'slots') return loadingSlots.value
  if (activeTab.value === 'catalog') return loadingCatalog.value
  return loadingAuthored.value
})

const filteredSlots = computed(() => {
  const q = debouncedSearch.value.trim().toLowerCase()
  const base = cartridgesStore.slots.filter(s => {
    if (subjectFilter.value && (s.subject_tag || '').toLowerCase() !== subjectFilter.value.toLowerCase()) return false
    if (!q) return true
    return `${s.title} ${s.subject_name} ${s.author_username}`.toLowerCase().includes(q)
  })
  const sorted = sortCartridgeItems(base, sortBy.value)
  if (sortBy.value === 'recent') {
    return sorted.sort((a, b) => Number(b.is_mounted) - Number(a.is_mounted))
  }
  return sorted
})

const filteredCatalog = computed(() => sortCartridgeItems(catalogItems.value, sortBy.value))
const hasActiveCatalogFilter = computed(() =>
  Boolean(debouncedSearch.value.trim() || subjectFilter.value || catalogFilter.content_type)
)

const filteredAuthored = computed(() => {
  const q = debouncedSearch.value.trim().toLowerCase()
  const base = cartridgesStore.authored.filter(c => {
    if (authoredVisibilityFilter.value && c.visibility !== authoredVisibilityFilter.value) return false
    if (!q) return true
    return `${c.title} ${c.subject_name} ${c.summary}`.toLowerCase().includes(q)
  })
  return sortCartridgeItems(base, sortBy.value)
})

const selectedSlot = computed(() =>
  filteredSlots.value.find(s => s.slot_id === selectedSlotId.value) || filteredSlots.value[0] || null
)
const selectedCatalogItem = computed(() =>
  filteredCatalog.value.find(c => c.id === selectedCatalogId.value) || filteredCatalog.value[0] || null
)
const selectedAuthoredItem = computed(() =>
  filteredAuthored.value.find(c => c.id === selectedAuthoredId.value) || filteredAuthored.value[0] || null
)
const hasActiveSelection = computed(() => {
  if (activeTab.value === 'slots') return !!selectedSlot.value
  if (activeTab.value === 'catalog') return !!selectedCatalogItem.value
  return !!selectedAuthoredItem.value
})

watch(searchQuery, (val) => {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    debouncedSearch.value = val
    if (activeTab.value === 'catalog') void loadCatalog()
  }, 250)
})

function switchTab(tab: MainTab) {
  activeTab.value = tab
  drawerVisible.value = true
  if (tab === 'catalog') {
    sortBy.value = 'installs_desc'
    if (catalogItems.value.length === 0) void loadCatalog()
  } else if (sortBy.value === 'installs_desc') {
    sortBy.value = 'recent'
  }
}

function focusTabByOffset(currentIdx: number, offset: number) {
  const next = mainTabs.value[(currentIdx + offset + mainTabs.value.length) % mainTabs.value.length]
  if (next) switchTab(next.key)
}

function selectSlot(id: number) { selectedSlotId.value = id; drawerVisible.value = true }
function selectCatalog(id: number) { selectedCatalogId.value = id; drawerVisible.value = true }
function selectAuthored(id: number) { selectedAuthoredId.value = id; drawerVisible.value = true }

function dismissDraftBanner() {
  draftBannerDismissed.value = true
  try { localStorage.setItem(DRAFT_BANNER_KEY, '1') } catch {}
}

function catalogBadge(item: CartridgeItem): { text: string; tone: CartridgeBadgeTone } {
  if (item.is_installed && item.is_mounted) return { text: '已插卡', tone: 'mounted' }
  if (item.is_installed) return { text: '已拔出', tone: 'unmounted' }
  return { text: '未安装', tone: 'unmounted' }
}

function catalogMeta(item: CartridgeItem): string {
  const parts = [`v${item.latest_version || '0.0.0'}`]
  if (!item.is_installed && item.author_username) parts.push(`作者 ${item.author_username}`)
  parts.push(`${item.install_count ?? 0} 人插卡`)
  return parts.join(' · ')
}

function authoredBadge(item: CartridgeItem): { text: string; tone: CartridgeBadgeTone } {
  if (!item.latest_version) return { text: '未发版', tone: 'draft' }
  if (isSingleUserMode.value) return { text: '已发布', tone: 'mounted' }
  if (item.visibility === 'PUBLIC') return { text: '公开广场', tone: 'mounted' }
  if (item.visibility === 'UNLISTED') return { text: '口令可见', tone: 'unmounted' }
  return { text: '仅自己', tone: 'unmounted' }
}

function authoredMeta(item: CartridgeItem): string {
  if (!item.latest_version) return isSingleUserMode.value ? '草稿' : '仅自己'
  return item.needs_publish ? `v${item.latest_version} · 有未发布改动` : `v${item.latest_version}`
}

async function loadSlotsData() {
  loadingSlots.value = true
  try { await cartridgesStore.loadSlots() } catch (err: any) { toast.error(err?.response?.data?.error || '加载卡带盒失败') } finally { loadingSlots.value = false }
}
async function loadAuthoredData() {
  if (isGuestPreview.value) return
  loadingAuthored.value = true
  try { await cartridgesStore.loadAuthored() } catch (err: any) { toast.error(err?.response?.data?.error || '加载我制作的卡带失败') } finally { loadingAuthored.value = false }
}
async function loadCatalog() {
  loadingCatalog.value = true
  try {
    const res = await api.getCartridgeCatalog({
      subject_tag: subjectFilter.value || undefined,
      content_type: catalogFilter.content_type || undefined,
      search: debouncedSearch.value.trim() || undefined,
    })
    catalogItems.value = res.cartridges || []
  } catch (err: any) {
    toast.error(err?.response?.data?.error || '加载卡带广场失败')
  } finally {
    loadingCatalog.value = false
  }
}
async function refreshAll() {
  if (isSingleUserMode.value) {
    await Promise.all([loadSlotsData(), loadAuthoredData()])
    return
  }
  await Promise.all([loadSlotsData(), loadAuthoredData(), loadCatalog()])
}

function handleRedeemPreviewed(payload: { cartridgeId: number; shareCode: string }) {
  previewIdentifier.value = payload.cartridgeId
  previewShareCode.value = payload.shareCode
  previewOpen.value = true
}
function openPreview(id: number | string, code?: string | null) {
  previewIdentifier.value = id
  previewShareCode.value = code || null
  previewOpen.value = true
}
function openCreateModal() {
  guardGuestAction(() => {
    editingCartridge.value = null
    builderOpen.value = true
  }, '登录后即可制作并发布自己的知识卡带')
}
function openEditModal(item: CartridgeItem) {
  guardGuestAction(() => {
    editingCartridge.value = item
    builderOpen.value = true
  }, '登录后即可编辑自己的卡带配方')
}
function openShareModal(item: CartridgeItem) {
  guardGuestAction(() => {
    shareTarget.value = item
    shareModalOpen.value = true
  }, '登录后即可管理卡带分享口令')
}
function openShareById(cartridgeId: number) {
  guardGuestAction(() => {
    const found = cartridgesStore.authored.find(c => c.id === cartridgeId)
    if (found) { openShareModal(found); return }
    openPreview(cartridgeId)
  }, '登录后即可查看分享口令')
}
function openPublishModal(item: CartridgeItem) {
  guardGuestAction(() => {
    publishTarget.value = item
    publishModalOpen.value = true
  }, '登录后即可发布卡带新版本')
}
function openExportModal(payload: { id: number; title: string; releaseId?: number | null }) {
  guardGuestAction(() => {
    exportTarget.value = payload
    exportModalOpen.value = true
  }, '登录后即可导出 .spritedeck 离线卡带包')
}
async function handleArchiveImported(result: CartridgeImportCommitResult) {
  await refreshAll()
  if (result.mode === 'mount_cartridge') activeTab.value = 'slots'
}
async function handlePublished() {
  cartridgesStore.bumpRevision()
  await refreshAll()
}
async function handleBuilderSaved() { activeTab.value = 'authored'; await refreshAll() }
async function handlePreviewInstalled() { await refreshAll(); activeTab.value = 'slots' }

async function handleToggleSlot(slot: CartridgeInstallSlot) {
  if (isGuestPreview.value) {
    authStore.openGuestAuthPrompt('登录后即可热插拔并保存自己的卡带盒状态', route.fullPath)
    return
  }
  actionBusy.value = true
  const nextState = !slot.is_mounted
  try {
    await cartridgesStore.toggleSlot(slot.slot_id, nextState)
    toast.success(nextState ? `已插入「${slot.title}」` : `已拔出「${slot.title}」（内容已暂隐）`)
    if (!isSingleUserMode.value) await loadCatalog()
  } catch (err: any) { toast.error(err?.response?.data?.error || '插拔切换失败') } finally { actionBusy.value = false }
}
async function handleUpgradeSlot(slot: CartridgeInstallSlot) {
  if (isGuestPreview.value) {
    authStore.openGuestAuthPrompt('登录后即可升级卡带版本', route.fullPath)
    return
  }
  const ok = await confirmDialog({
    title: `升级「${slot.title}」？`,
    message: `将从 v${slot.installed_version} 升级至 v${slot.latest_version}。已收入错题本的题目快照不受影响。`,
    confirmText: '立即升级',
  })
  if (!ok) return
  actionBusy.value = true
  try { await cartridgesStore.upgradeSlot(slot.slot_id); toast.success(`已升级至 v${slot.latest_version}`) } catch (err: any) { toast.error(err?.response?.data?.error || '升级失败') } finally { actionBusy.value = false }
}
async function handleUninstallSlot(slot: CartridgeInstallSlot) {
  if (isGuestPreview.value) {
    authStore.openGuestAuthPrompt('登录后即可管理与卸载已安装卡带', route.fullPath)
    return
  }
  const ok = await confirmDialog({
    title: `卸载「${slot.title}」？`,
    message: '卸载后该卡带内容将不再出现在工作台中，已收入错题本的题目快照永久保留。',
    confirmText: '确认卸载',
    danger: true,
  })
  if (!ok) return
  actionBusy.value = true
  try { await cartridgesStore.uninstallSlot(slot.slot_id); toast.success(`已卸载「${slot.title}」`); await refreshAll() } catch (err: any) { toast.error(err?.response?.data?.error || '卸载失败') } finally { actionBusy.value = false }
}
function focusAndStudy(slot: CartridgeInstallSlot) {
  cartridgesStore.setScope('cartridge', slot.cartridge_id)
  toast.info(`已聚焦「${slot.title}」`, 1800)
  router.push('/questions')
}
function handleClearScope() {
  cartridgesStore.setScope('all')
  toast.info('已恢复全部视图', 1800)
}
function focusCatalogItem(item: CartridgeItem) {
  cartridgesStore.setScope('cartridge', item.id)
  router.push('/questions')
}
async function handleInstallCatalog(item: CartridgeItem) {
  if (isGuestPreview.value) {
    authStore.openGuestAuthPrompt('登录后即可一键安装公开卡带到自己的卡带盒', route.fullPath)
    return
  }
  actionBusy.value = true
  try {
    if (item.is_installed && item.installed_slot_id && !item.is_mounted) await cartridgesStore.toggleSlot(item.installed_slot_id, true)
    else await cartridgesStore.install(item.id)
    toast.success(`已插入「${item.title}」`)
    await refreshAll()
  } catch (err: any) { toast.error(err?.response?.data?.error || '插卡失败') } finally { actionBusy.value = false }
}
async function handleQuickVisibility(item: CartridgeItem, visibility: CartridgeVisibility) {
  try { await api.updateCartridge(item.id, { visibility }); toast.success('可见性已更新'); await refreshAll() } catch (err: any) { toast.error(err?.response?.data?.error || '更新可见性失败') }
}
async function handleToggleAllowFork(item: CartridgeItem, allowFork: boolean) {
  try { await api.updateCartridge(item.id, { allow_fork: allowFork }); toast.success(allowFork ? '已允许他人复刻' : '已关闭他人复刻'); await refreshAll() } catch (err: any) { toast.error(err?.response?.data?.error || '更新复刻设置失败') }
}
async function handleDeleteCartridge(item: CartridgeItem) {
  const ok = await confirmDialog({
    title: `删除卡带「${item.title}」？`,
    message: '若已有用户安装了此卡带，系统会自动安全归档并下架，以保护已产生的历史快照。',
    confirmText: '确认删除 / 归档',
    danger: true,
  })
  if (!ok) return
  try { const res = await api.deleteCartridge(item.id); toast.success(res.message || '操作已完成'); cartridgesStore.bumpRevision(); await refreshAll() } catch (err: any) { toast.error(err?.response?.data?.error || '删除失败') }
}

function checkRouteShareCode() {
  const rawCode = route.params.code
  if (typeof rawCode === 'string' && rawCode.trim()) {
    const cleanCode = extractShareCode(rawCode)
    if (cleanCode) { previewIdentifier.value = null; previewShareCode.value = cleanCode; previewOpen.value = true }
  }
}

watch(() => route.params.code, checkRouteShareCode)
onMounted(async () => {
  await cartridgesStore.loadStandardTags().catch(() => {})
  await refreshAll()
  checkRouteShareCode()
})
</script>
