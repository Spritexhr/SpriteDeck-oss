import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '@/api/client'
import type {
  CartridgeInstallSlot,
  CartridgeItem,
  ScopeMode,
  SubjectTagOption,
} from '@/types'

const SCOPE_MODE_KEY = 'spritedeck_cartridge_scope_mode'
const FOCUSED_ID_KEY = 'spritedeck_focused_cartridge_id'

function readPersistedScope(): ScopeMode {
  try {
    const raw = localStorage.getItem(SCOPE_MODE_KEY)
    if (raw === 'all' || raw === 'personal' || raw === 'cartridge') {
      return raw
    }
  } catch {
    // 忽略隐私模式下 localStorage 读取异常
  }
  return 'all'
}

function readPersistedFocusedId(): number | null {
  try {
    const raw = localStorage.getItem(FOCUSED_ID_KEY)
    if (raw && /^\d+$/.test(raw)) {
      const parsed = Number(raw)
      return parsed > 0 ? parsed : null
    }
  } catch {
    // 忽略隐私模式下 localStorage 读取异常
  }
  return null
}

export const useCartridgesStore = defineStore('cartridges', () => {
  const slots = ref<CartridgeInstallSlot[]>([])
  const authored = ref<CartridgeItem[]>([])
  const standardTags = ref<SubjectTagOption[]>([])

  const scopeMode = ref<ScopeMode>(readPersistedScope())
  const focusedCartridgeId = ref<number | null>(readPersistedFocusedId())

  // 若持久化数据不一致，安全回退至融合视图
  if (scopeMode.value === 'cartridge' && !focusedCartridgeId.value) {
    scopeMode.value = 'all'
  }

  // 每次插拔、升级、创建、删除或切换作用域后递增，供业务视图 watch 自动刷新
  const revision = ref<number>(0)
  const loading = ref<boolean>(false)

  const mountedSlots = computed(() => slots.value.filter(s => s.is_mounted))
  const mountedCount = computed(() => mountedSlots.value.length)
  const pendingUpdatesCount = computed(() => slots.value.filter(s => s.has_update).length)

  const focusedSlot = computed<CartridgeInstallSlot | null>(() => {
    if (scopeMode.value !== 'cartridge' || !focusedCartridgeId.value) return null
    return slots.value.find(s => s.cartridge_id === focusedCartridgeId.value) || null
  })

  const scopeQueryParams = computed<{ scope: ScopeMode; cartridge_id?: number }>(() => {
    if (scopeMode.value === 'cartridge' && focusedCartridgeId.value) {
      return { scope: 'cartridge', cartridge_id: focusedCartridgeId.value }
    }
    return { scope: scopeMode.value }
  })

  function persistScope() {
    try {
      localStorage.setItem(SCOPE_MODE_KEY, scopeMode.value)
      if (focusedCartridgeId.value) {
        localStorage.setItem(FOCUSED_ID_KEY, String(focusedCartridgeId.value))
      } else {
        localStorage.removeItem(FOCUSED_ID_KEY)
      }
    } catch {
      // 忽略存储异常
    }
  }

  function bumpRevision() {
    revision.value += 1
  }

  function setScope(mode: ScopeMode, cartridgeId?: number | null) {
    if (mode === 'cartridge' && cartridgeId && cartridgeId > 0) {
      scopeMode.value = 'cartridge'
      focusedCartridgeId.value = cartridgeId
    } else if (mode === 'personal') {
      scopeMode.value = 'personal'
      focusedCartridgeId.value = null
    } else {
      scopeMode.value = 'all'
      focusedCartridgeId.value = null
    }
    persistScope()
    bumpRevision()
  }

  function reconcileFocusedSlot() {
    if (scopeMode.value !== 'cartridge') return
    const target = slots.value.find(s => s.cartridge_id === focusedCartridgeId.value)
    if (!target || !target.is_mounted) {
      scopeMode.value = 'all'
      focusedCartridgeId.value = null
      persistScope()
    }
  }

  async function loadSlots() {
    loading.value = true
    try {
      const res = await api.getMyCartridgeSlots()
      slots.value = res.slots || []
      reconcileFocusedSlot()
      return slots.value
    } finally {
      loading.value = false
    }
  }

  async function loadAuthored() {
    const res = await api.getAuthoredCartridges()
    authored.value = res.cartridges || []
    return authored.value
  }

  async function loadStandardTags() {
    if (standardTags.value.length > 0) return standardTags.value
    const res = await api.getCartridgeStandardTags()
    standardTags.value = res.tags || []
    return standardTags.value
  }

  async function toggleSlot(slotId: number, isMounted: boolean) {
    const res = await api.toggleCartridgeSlot(slotId, isMounted)
    const idx = slots.value.findIndex(s => s.slot_id === slotId)
    if (idx !== -1) {
      slots.value[idx] = res.slot
    } else {
      slots.value.unshift(res.slot)
    }
    reconcileFocusedSlot()
    bumpRevision()
    return res.slot
  }

  async function upgradeSlot(slotId: number) {
    const res = await api.upgradeCartridgeSlot(slotId)
    const idx = slots.value.findIndex(s => s.slot_id === slotId)
    if (idx !== -1) {
      slots.value[idx] = res.slot
    }
    bumpRevision()
    return res.slot
  }

  async function uninstallSlot(slotId: number) {
    const res = await api.deleteCartridgeSlot(slotId)
    slots.value = slots.value.filter(s => s.slot_id !== slotId)
    reconcileFocusedSlot()
    bumpRevision()
    return res
  }

  async function redeemCode(code: string, previewOnly = false) {
    const res = await api.redeemShareCode(code, previewOnly)
    if (!previewOnly && res.slot) {
      const idx = slots.value.findIndex(s => s.slot_id === res.slot!.slot_id)
      if (idx !== -1) {
        slots.value[idx] = res.slot
      } else {
        slots.value.unshift(res.slot)
      }
      bumpRevision()
    }
    return res
  }

  async function install(cartridgeId: number) {
    const res = await api.installCartridge(cartridgeId)
    const idx = slots.value.findIndex(s => s.slot_id === res.slot.slot_id)
    if (idx !== -1) {
      slots.value[idx] = res.slot
    } else {
      slots.value.unshift(res.slot)
    }
    bumpRevision()
    return res
  }

  async function forkItem(itemType: 'note' | 'mindmap' | 'paper', itemId: number) {
    const res = await api.forkCartridgeItem(itemType, itemId)
    bumpRevision()
    return res
  }

  function reset() {
    slots.value = []
    authored.value = []
    scopeMode.value = 'all'
    focusedCartridgeId.value = null
  }

  return {
    slots,
    authored,
    standardTags,
    scopeMode,
    focusedCartridgeId,
    focusedSlot,
    revision,
    loading,
    mountedSlots,
    mountedCount,
    pendingUpdatesCount,
    scopeQueryParams,
    loadSlots,
    loadAuthored,
    loadStandardTags,
    setScope,
    toggleSlot,
    upgradeSlot,
    uninstallSlot,
    redeemCode,
    install,
    forkItem,
    bumpRevision,
    reset,
  }
})
