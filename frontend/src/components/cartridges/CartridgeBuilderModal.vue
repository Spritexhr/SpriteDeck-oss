<template>
  <AppModal
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    :title="isEdit ? `编辑卡带 · ${cartridge?.title || ''}` : '制作新卡带'"
    :subtitle="edition.cartridgeBuilderSubtitle"
    max-width="2xl"
  >
    <div class="space-y-6">
      <!-- 分区一：基本信息 -->
      <section class="space-y-3.5">
        <div class="flex items-center gap-2">
          <span class="w-1 h-4 rounded-full bg-accent dark:bg-accent-dark"></span>
          <h4 class="text-sm font-semibold text-ink-primary dark:text-dark-ink-primary">1. 基本信息</h4>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
          <div class="sm:col-span-2">
            <label class="block text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary mb-1.5">
              卡带标题 <span class="text-danger-text dark:text-dark-danger-text">*</span>
            </label>
            <input
              v-model="form.title"
              type="text"
              maxlength="120"
              placeholder="例如：考研数学二 · 历年真题精校包"
              class="apple-input w-full"
            />
          </div>

          <div class="sm:col-span-2">
            <label class="block text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary mb-1.5">简介说明</label>
            <textarea
              v-model="form.summary"
              rows="2"
              placeholder="介绍这套卡带的适用范围、亮点或修订说明..."
              class="w-full rounded-lg bg-surface-card dark:bg-dark-surface-card hover:border-border-strong dark:hover:border-dark-border-strong border border-border-strong dark:border-dark-border-strong focus:border-accent dark:focus:border-accent-dark focus:ring-2 focus:ring-accent/15 dark:focus:ring-accent-dark/20 px-3.5 py-2 text-sm text-ink-primary dark:text-dark-ink-primary placeholder:text-ink-muted dark:placeholder:text-dark-ink-muted focus:outline-none transition-colors resize-none"
            ></textarea>
          </div>

          <div>
            <label class="block text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary mb-1.5">学科分类标签</label>
            <select v-model="form.subject_tag" class="apple-select w-full">
              <option value="">不限 / 通用</option>
              <option v-for="tag in tagOptions" :key="tag.code" :value="tag.code">
                {{ tag.name }}
              </option>
            </select>
          </div>

          <div>
            <label class="block text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary mb-1.5">展示学科名（可选）</label>
            <input
              v-model="form.subject_name"
              type="text"
              maxlength="80"
              placeholder="留空默认使用标签名"
              class="apple-input w-full"
            />
          </div>

          <!-- 图标选择 -->
          <div>
            <label class="block text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary mb-1.5">卡带图标</label>
            <div class="flex flex-wrap items-center gap-1.5">
              <button
                v-for="preset in ICON_PRESETS"
                :key="preset.value"
                type="button"
                @click="form.cover_icon = preset.value"
                :title="preset.label"
                :aria-label="preset.label"
                class="w-8 h-8 rounded-lg flex items-center justify-center border transition-colors"
                :class="
                  form.cover_icon === preset.value
                    ? 'bg-accent-subtle dark:bg-accent-dark-subtle border-accent dark:border-accent-dark text-accent dark:text-accent-dark'
                    : 'bg-surface-card dark:bg-dark-surface-card border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary hover:bg-surface-inset dark:hover:bg-dark-surface-inset hover:text-ink-primary dark:hover:text-dark-ink-primary'
                "
              >
                <component :is="preset.icon" class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
              </button>
            </div>
          </div>

          <!-- 主题色选择 -->
          <div>
            <label class="block text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary mb-1.5">主题色带</label>
            <div class="flex flex-wrap items-center gap-2 pt-1">
              <button
                v-for="color in COLOR_PRESETS"
                :key="color"
                type="button"
                @click="form.cover_color = color"
                class="w-6 h-6 rounded-full border-2 transition-transform"
                :style="{ backgroundColor: color }"
                :class="
                  form.cover_color === color
                    ? 'border-ink-primary dark:border-dark-ink-primary scale-110'
                    : 'border-surface-card dark:border-dark-surface-card ring-1 ring-border-subtle dark:ring-dark-border-subtle'
                "
                :title="color"
                :aria-label="`选择颜色 ${color}`"
              />
            </div>
          </div>

          <!-- 可见性 -->
          <div v-if="!singleUserMode">
            <label class="block text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary mb-1.5">可见性</label>
            <div class="grid grid-cols-3 gap-1 p-1 rounded-lg bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle">
              <button
                v-for="opt in VISIBILITY_OPTIONS"
                :key="opt.value"
                type="button"
                @click="form.visibility = opt.value"
                class="px-2 py-1.5 rounded-md text-xs font-medium transition-colors"
                :class="
                  form.visibility === opt.value
                    ? 'bg-surface-card dark:bg-dark-surface-card text-ink-primary dark:text-dark-ink-primary border border-border-subtle dark:border-dark-border-subtle font-semibold'
                    : 'text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary border border-transparent'
                "
              >
                {{ opt.label }}
              </button>
            </div>
          </div>

          <!-- 允许复刻开关 -->
          <div v-if="!singleUserMode" class="flex items-center justify-between px-3.5 py-2.5 rounded-lg bg-surface-canvas dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle">
            <div class="min-w-0 pr-2">
              <div class="text-xs font-medium text-ink-primary dark:text-dark-ink-primary">允许其他用户复刻</div>
              <div class="text-xs text-ink-muted dark:text-dark-ink-muted">开启后对方可将单篇内容复制回个人库</div>
            </div>
            <button
              type="button"
              role="switch"
              :aria-checked="form.allow_fork"
              aria-label="允许其他用户复刻"
              @click="form.allow_fork = !form.allow_fork"
              class="relative inline-flex h-5 w-9 shrink-0 items-center rounded-full transition-colors duration-200 cursor-pointer"
              :class="form.allow_fork ? 'bg-accent dark:bg-accent-dark' : 'bg-border-strong dark:bg-dark-border-strong'"
            >
              <span
                class="inline-block h-3.5 w-3.5 transform rounded-full bg-surface-card dark:bg-dark-surface-sidebar transition-transform duration-200"
                :class="form.allow_fork ? 'translate-x-4.5' : 'translate-x-1'"
              />
            </button>
          </div>
        </div>
      </section>

      <!-- 分区二：勾选个人内容配方 -->
      <section class="space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <span class="w-1 h-4 rounded-full bg-ink-primary dark:bg-dark-ink-primary"></span>
            <h4 class="text-sm font-semibold text-ink-primary dark:text-dark-ink-primary">2. 选择打包内容</h4>
            <span class="text-xs font-mono tabular-nums px-2 py-0.5 rounded-md bg-accent-subtle dark:bg-accent-dark-subtle text-accent dark:text-accent-dark font-medium">
              已选 {{ totalSelectedCount }} 项
            </span>
          </div>

          <input
            v-model="recipeSearch"
            type="text"
            placeholder="搜索试卷、笔记或导图..."
            aria-label="搜索可打包内容"
            class="apple-input w-full sm:w-52 !min-h-8 !h-8 text-xs"
          />
        </div>

        <!-- 配方分类 Tab -->
        <div class="flex items-center gap-1 p-1 rounded-lg bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle overflow-x-auto no-scrollbar">
          <button
            v-for="tab in recipeTabs"
            :key="tab.key"
            type="button"
            @click="activeRecipeTab = tab.key"
            class="px-3 py-1.5 rounded-md text-xs font-medium transition-colors whitespace-nowrap shrink-0 flex items-center gap-1.5 border"
            :class="
              activeRecipeTab === tab.key
                ? 'bg-surface-card dark:bg-dark-surface-card text-ink-primary dark:text-dark-ink-primary border-border-subtle dark:border-dark-border-subtle font-semibold'
                : 'text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary border-transparent'
            "
          >
            <span>{{ tab.label }}</span>
            <span
              class="font-mono tabular-nums text-xs px-1.5 py-0.5 rounded leading-none"
              :class="
                tab.count > 0
                  ? 'bg-accent-subtle dark:bg-accent-dark-subtle text-accent dark:text-accent-dark font-semibold'
                  : 'bg-surface-inset dark:bg-dark-surface-inset text-ink-muted dark:text-dark-ink-muted'
              "
            >
              {{ tab.count }}
            </span>
          </button>
        </div>

        <div class="rounded-xl border border-border-subtle dark:border-dark-border-subtle bg-surface-card dark:bg-dark-surface-card overflow-hidden">
          <!-- 当前标签全选操作栏 -->
          <div class="px-3.5 py-2 bg-surface-canvas dark:bg-dark-surface-inset border-b border-border-subtle dark:border-dark-border-subtle flex items-center justify-between text-xs">
            <span class="text-ink-secondary dark:text-dark-ink-secondary font-mono tabular-nums">
              共 {{ currentFilteredItems.length }} 项可选
            </span>
            <div class="flex items-center gap-2">
              <button
                type="button"
                @click="selectAllCurrent"
                class="text-accent dark:text-accent-dark hover:underline font-medium"
              >
                全选当前
              </button>
              <span class="text-border-strong dark:text-dark-border-strong">|</span>
              <button
                type="button"
                @click="clearAllCurrent"
                class="text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary font-medium"
              >
                清空当前
              </button>
            </div>
          </div>

          <div v-if="loadingSources" class="py-10 text-center text-xs text-ink-secondary dark:text-dark-ink-secondary animate-pulse">
            正在加载你的个人内容库...
          </div>

          <div v-else-if="currentFilteredItems.length === 0" class="py-10 text-center text-xs text-ink-muted dark:text-dark-ink-muted">
            没有找到匹配的个人内容
          </div>

          <div v-else class="max-h-56 overflow-y-auto divide-y divide-border-subtle dark:divide-dark-border-subtle">
            <label
              v-for="item in currentFilteredItems"
              :key="`${item.item_type}-${item.object_id}`"
              class="flex items-center gap-3 px-3.5 py-2.5 hover:bg-surface-canvas dark:hover:bg-dark-surface-inset cursor-pointer transition-colors"
            >
              <input
                type="checkbox"
                :checked="isSelected(item.item_type, item.object_id)"
                @change="toggleSelection(item.item_type, item.object_id)"
                class="w-4 h-4 rounded accent-accent dark:accent-accent-dark border-border-strong dark:border-dark-border-strong shrink-0"
              />
              <div class="min-w-0 flex-1">
                <div class="text-xs font-medium text-ink-primary dark:text-dark-ink-primary truncate">{{ item.title }}</div>
                <div v-if="item.subtitle" class="text-xs text-ink-muted dark:text-dark-ink-muted truncate">{{ item.subtitle }}</div>
              </div>
              <span v-if="item.badge" class="text-xs font-mono tabular-nums px-1.5 py-0.5 rounded bg-surface-inset dark:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary shrink-0">
                {{ item.badge }}
              </span>
            </label>
          </div>
        </div>
      </section>

      <!-- 分区三：可选立即发版（创建时展示） -->
      <section v-if="!isEdit" class="p-4 rounded-xl bg-surface-canvas dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle space-y-3">
        <label class="flex items-center justify-between gap-2 cursor-pointer">
          <div>
            <div class="text-xs font-semibold text-ink-primary dark:text-dark-ink-primary">保存后立即发布首个版本</div>
            <div class="text-xs text-ink-secondary dark:text-dark-ink-secondary mt-0.5">{{ edition.cartridgeBuilderPublishHint }}</div>
          </div>
          <input
            v-model="form.publish_immediately"
            type="checkbox"
            class="w-4 h-4 rounded accent-accent dark:accent-accent-dark border-border-strong dark:border-dark-border-strong shrink-0"
          />
        </label>

        <div v-if="form.publish_immediately" class="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-1">
          <div>
            <label class="block text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary mb-1">版本号</label>
            <input
              v-model="form.version"
              type="text"
              placeholder="1.0.0"
              class="apple-input w-full font-mono"
            />
          </div>
          <div class="sm:col-span-2">
            <label class="block text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary mb-1">更新说明</label>
            <input
              v-model="form.changelog"
              type="text"
              placeholder="例如：首次打包发布"
              class="apple-input w-full"
            />
          </div>
        </div>
      </section>
    </div>

    <template #footer>
      <button
        type="button"
        @click="$emit('update:modelValue', false)"
        class="apple-btn-secondary"
      >
        取消
      </button>
      <button
        type="button"
        :disabled="saving || !form.title.trim()"
        @click="handleSubmit"
        class="apple-btn-primary"
      >
        {{ saving ? '保存中...' : (isEdit ? '保存修改' : (form.publish_immediately ? '创建并发布' : '创建卡带')) }}
      </button>
    </template>
  </AppModal>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch, type Component } from 'vue'
import {
  BookOpen,
  Bookmark,
  Cpu,
  FileText,
  FlaskConical,
  Landmark,
  Layers,
  Sigma,
} from 'lucide-vue-next'
import AppModal from '@/components/common/AppModal.vue'
import { api } from '@/api/client'
import { getEditionCopy } from '@/config/edition'
import { useCartridgesStore } from '@/stores/cartridges'
import { useFeedback } from '@/composables/useFeedback'
import type {
  CartridgeItem,
  CartridgeRecipeItemType,
  CartridgeVisibility,
  MindMapListItem,
  PaperCategoryItem,
  PaperMeta,
  SubjectSpark,
} from '@/types'

const props = defineProps<{
  modelValue: boolean
  cartridge?: CartridgeItem | null
  singleUserMode?: boolean
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  saved: [cartridge: CartridgeItem]
}>()

const cartridgesStore = useCartridgesStore()
const { toast } = useFeedback()
const edition = computed(() => getEditionCopy(Boolean(props.singleUserMode)))

const isEdit = computed(() => Boolean(props.cartridge?.id))

const ICON_PRESETS: Array<{ value: string; label: string; icon: Component }> = [
  { value: 'layers', label: '通用合集', icon: Layers },
  { value: 'sigma', label: '数学', icon: Sigma },
  { value: 'flask', label: '化工/理科', icon: FlaskConical },
  { value: 'book', label: '英语/阅读', icon: BookOpen },
  { value: 'cpu', label: '计算机', icon: Cpu },
  { value: 'landmark', label: '政治/文史', icon: Landmark },
  { value: 'file', label: '讲义/笔记', icon: FileText },
  { value: 'bookmark', label: '专题收藏', icon: Bookmark },
]
// 暖调主题色板，契合 Claude Warm Paper 语义色
const COLOR_PRESETS = ['#BD5836', '#2E6B47', '#9A5B13', '#5E5D59', '#B43B2E', '#6B5B8E', '#3B7A75', '#141413']
const VISIBILITY_OPTIONS: Array<{ value: CartridgeVisibility; label: string }> = [
  { value: 'PRIVATE', label: '仅自己' },
  { value: 'UNLISTED', label: '口令分享' },
  { value: 'PUBLIC', label: '公开广场' },
]

const FALLBACK_TAGS = [
  { code: 'math1', name: '考研数学一', icon: '' },
  { code: 'math2', name: '考研数学二', icon: '' },
  { code: 'math3', name: '考研数学三', icon: '' },
  { code: 'english1', name: '考研英语一', icon: '' },
  { code: 'english2', name: '考研英语二', icon: '' },
  { code: 'politics', name: '思想政治', icon: '' },
  { code: 'cs408', name: '408计算机综合', icon: '' },
  { code: 'chem803', name: '化工原理', icon: '' },
  { code: 'custom', name: '自定义学科', icon: '' },
]

const tagOptions = computed(() =>
  cartridgesStore.standardTags.length > 0 ? cartridgesStore.standardTags : FALLBACK_TAGS
)

const form = reactive({
  title: '',
  summary: '',
  subject_tag: '',
  subject_name: '',
  cover_icon: 'layers',
  cover_color: '#BD5836',
  visibility: 'PRIVATE' as CartridgeVisibility,
  allow_fork: true,
  publish_immediately: true,
  version: '1.0.0',
  changelog: '首次发布',
})

const selectedKeys = ref<Set<string>>(new Set())
const activeRecipeTab = ref<CartridgeRecipeItemType>('PAPER_CATEGORY')
const recipeSearch = ref('')
const loadingSources = ref(false)
const saving = ref(false)

const sourceCategories = ref<PaperCategoryItem[]>([])
const sourcePapers = ref<Array<PaperMeta & { subject_name?: string }>>([])
const sourceNotes = ref<SubjectSpark[]>([])
const sourceMindmaps = ref<MindMapListItem[]>([])

interface SelectableItem {
  item_type: CartridgeRecipeItemType
  object_id: number
  title: string
  subtitle?: string
  badge?: string
}

const allItemsByType = computed<Record<CartridgeRecipeItemType, SelectableItem[]>>(() => ({
  PAPER_CATEGORY: sourceCategories.value.map(c => ({
    item_type: 'PAPER_CATEGORY',
    object_id: c.id,
    title: c.name,
    subtitle: `${c.subject_name || '未分类学科'} · ${c.paper_count} 份试卷`,
    badge: `${c.question_count} 题`,
  })),
  PAPER: sourcePapers.value.map(p => ({
    item_type: 'PAPER',
    object_id: p.id,
    title: `${p.category_name} / ${p.sequence}`,
    subtitle: p.subject_name || '',
    badge: `${p.question_count} 题`,
  })),
  NOTE: sourceNotes.value
    .filter(n => !n.is_readonly && /^\d+$/.test(String(n.id)))
    .map(n => ({
      item_type: 'NOTE',
      object_id: Number(n.id),
      title: n.title,
      subtitle: n.subject?.name || '通用笔记',
      badge: n.note_type === 'TIP' ? '小贴士' : '长文',
    })),
  MINDMAP: sourceMindmaps.value
    .filter(m => !m.is_system && !m.read_only && /^\d+$/.test(String(m.id)))
    .map(m => ({
      item_type: 'MINDMAP',
      object_id: Number(m.id),
      title: m.title,
      subtitle: m.subject_name || m.description || '自定义导图',
    })),
}))

const recipeTabs = computed(() => {
  const counts: Record<CartridgeRecipeItemType, number> = {
    PAPER_CATEGORY: 0,
    PAPER: 0,
    NOTE: 0,
    MINDMAP: 0,
  }
  for (const key of selectedKeys.value) {
    const type = key.split(':')[0] as CartridgeRecipeItemType
    if (type in counts) counts[type] += 1
  }
  return [
    { key: 'PAPER_CATEGORY' as const, label: '试卷类别', count: counts.PAPER_CATEGORY },
    { key: 'PAPER' as const, label: '单份试卷', count: counts.PAPER },
    { key: 'NOTE' as const, label: '学科笔记', count: counts.NOTE },
    { key: 'MINDMAP' as const, label: '思维导图', count: counts.MINDMAP },
  ]
})

const totalSelectedCount = computed(() => selectedKeys.value.size)

const currentFilteredItems = computed(() => {
  const list = allItemsByType.value[activeRecipeTab.value] || []
  const kw = recipeSearch.value.trim().toLowerCase()
  if (!kw) return list
  return list.filter(item =>
    item.title.toLowerCase().includes(kw) || (item.subtitle || '').toLowerCase().includes(kw)
  )
})

function keyOf(type: CartridgeRecipeItemType, id: number): string {
  return `${type}:${id}`
}

function isSelected(type: CartridgeRecipeItemType, id: number): boolean {
  return selectedKeys.value.has(keyOf(type, id))
}

function toggleSelection(type: CartridgeRecipeItemType, id: number) {
  const next = new Set(selectedKeys.value)
  const k = keyOf(type, id)
  if (next.has(k)) {
    next.delete(k)
  } else {
    next.add(k)
  }
  selectedKeys.value = next
}

function selectAllCurrent() {
  const next = new Set(selectedKeys.value)
  for (const item of currentFilteredItems.value) {
    next.add(keyOf(item.item_type, item.object_id))
  }
  selectedKeys.value = next
}

function clearAllCurrent() {
  const next = new Set(selectedKeys.value)
  for (const item of currentFilteredItems.value) {
    next.delete(keyOf(item.item_type, item.object_id))
  }
  selectedKeys.value = next
}

function resetForm() {
  const c = props.cartridge
  if (c) {
    form.title = c.title || ''
    form.summary = c.summary || ''
    form.subject_tag = c.subject_tag || ''
    form.subject_name = c.subject_name || ''
    form.cover_icon = c.cover_icon || 'layers'
    form.cover_color = c.cover_color || '#BD5836'
    form.visibility = c.visibility || 'PRIVATE'
    form.allow_fork = c.allow_fork !== false
    form.publish_immediately = false
    const next = new Set<string>()
    for (const item of c.recipe_items || []) {
      next.add(keyOf(item.item_type, item.object_id))
    }
    selectedKeys.value = next
  } else {
    form.title = ''
    form.summary = ''
    form.subject_tag = ''
    form.subject_name = ''
    form.cover_icon = 'layers'
    form.cover_color = '#BD5836'
    form.visibility = 'PRIVATE'
    form.allow_fork = true
    form.publish_immediately = true
    form.version = '1.0.0'
    form.changelog = '首次发布'
    selectedKeys.value = new Set()
  }
  recipeSearch.value = ''
  activeRecipeTab.value = 'PAPER_CATEGORY'
}

async function loadPersonalSources() {
  loadingSources.value = true
  try {
    await cartridgesStore.loadStandardTags().catch(() => {})
    const [catRes, paperRes, sparkRes, mmRes] = await Promise.all([
      api.listPaperCategories().catch(() => ({ results: [] })),
      api.listPapers().catch(() => ({ results: [] })),
      api.getSparks({ scope: 'personal' }).catch(() => ({ results: [] })),
      api.getMindMapList({ scope: 'personal' }).catch(() => ({ system_maps: [], user_maps: [], total_user_maps: 0 })),
    ])
    sourceCategories.value = catRes.results || []
    sourcePapers.value = paperRes.results || []
    sourceNotes.value = sparkRes.results || []
    sourceMindmaps.value = mmRes.user_maps || []
  } finally {
    loadingSources.value = false
  }
}

watch(
  () => [props.modelValue, props.cartridge?.id] as const,
  ([open]) => {
    if (open) {
      resetForm()
      loadPersonalSources()
    }
  },
  { immediate: true }
)

async function handleSubmit() {
  if (!form.title.trim()) {
    toast.warning('请填写卡带标题')
    return
  }

  const recipeItems: Array<{ item_type: CartridgeRecipeItemType; object_id: number; sort_order: number }> = []
  let idx = 0
  for (const key of selectedKeys.value) {
    const [typeStr, idStr] = key.split(':')
    const objId = Number(idStr)
    if (objId > 0) {
      recipeItems.push({
        item_type: typeStr as CartridgeRecipeItemType,
        object_id: objId,
        sort_order: idx++,
      })
    }
  }

  // 自动补齐默认学科名
  const matchedTag = tagOptions.value.find(t => t.code === form.subject_tag)
  const effectiveSubjectName = form.subject_name.trim() || (matchedTag?.name ?? '')

  saving.value = true
  try {
    if (isEdit.value && props.cartridge) {
      const res = await api.updateCartridge(props.cartridge.id, {
        title: form.title.trim(),
        summary: form.summary.trim(),
        subject_tag: form.subject_tag,
        subject_name: effectiveSubjectName,
        cover_icon: form.cover_icon.trim() || 'layers',
        cover_color: form.cover_color,
        visibility: form.visibility,
        allow_fork: form.allow_fork,
        recipe_items: recipeItems,
      })
      toast.success(`已保存卡带「${res.cartridge.title}」`)
      emit('saved', res.cartridge)
    } else {
      const res = await api.createCartridge({
        title: form.title.trim(),
        summary: form.summary.trim(),
        subject_tag: form.subject_tag,
        subject_name: effectiveSubjectName,
        cover_icon: form.cover_icon.trim() || 'layers',
        cover_color: form.cover_color,
        visibility: form.visibility,
        allow_fork: form.allow_fork,
        recipe_items: recipeItems,
        publish_immediately: form.publish_immediately && recipeItems.length > 0,
        version: form.publish_immediately ? (form.version.trim() || '1.0.0') : undefined,
        changelog: form.changelog.trim() || '首次发布',
      })
      if (form.publish_immediately && recipeItems.length === 0) {
        toast.info('已创建草稿卡带（勾选内容后即可发版）')
      } else {
        toast.success(
          res.published_release
            ? `已创建并发布「${res.cartridge.title}」v${res.published_release.version}`
            : `已创建卡带「${res.cartridge.title}」`
        )
      }
      emit('saved', res.cartridge)
    }
    cartridgesStore.bumpRevision()
    emit('update:modelValue', false)
  } catch (err: any) {
    toast.error(err?.response?.data?.error || '保存卡带失败，请稍后重试')
  } finally {
    saving.value = false
  }
}
</script>
