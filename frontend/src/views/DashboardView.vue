<template>
  <div class="max-w-6xl mx-auto space-y-5">
    <!-- 左对齐衬线页头：通用个人应试备考定位 -->
    <PageHeader title="学习总览" :subtitle="subtitleText" />

    <!-- 条件式卡带升级提醒条 -->
    <div
      v-if="cartridgesStore.pendingUpdatesCount > 0"
      role="status"
      class="bg-status-draft-bg dark:bg-dark-status-draft-bg border border-status-draft-border dark:border-dark-status-draft-border text-status-draft-text dark:text-dark-status-draft-text rounded-xl px-4 py-2.5 flex flex-wrap items-center justify-between gap-3 text-xs"
    >
      <div class="flex items-center gap-2 min-w-0">
        <ArrowUpCircle class="w-4 h-4 shrink-0" :stroke-width="1.5" aria-hidden="true" />
        <span class="font-medium">
          有 {{ cartridgesStore.pendingUpdatesCount }} 张已插卡带存在新版本，更新后可获取最新题目与解析。
        </span>
      </div>

      <router-link
        to="/cartridges"
        class="inline-flex items-center gap-1 font-semibold hover:underline shrink-0"
      >
        <span>前往更新</span>
        <ArrowRight class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
      </router-link>
    </div>

    <!-- 主体 8:4 桌面双栏布局 -->
    <div class="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
      <!-- 左主栏：进度主卡 + 双 Tab 近期记录 -->
      <div class="lg:col-span-8 space-y-5 min-w-0">
        <ExamCountdownCard
          :countdown="countdown"
          :stats="stats"
          :loading="loading"
        />

        <DashboardRecentList
          :mistakes="recentMistakes"
          :notes="recentNotes"
          :due-total="dueTotal"
          :notes-total="notesTotal"
          :loading="loading"
        />
      </div>

      <!-- 右窄栏：本周节奏 + 卡带与今日专注 -->
      <div class="lg:col-span-4 space-y-5 min-w-0">
        <DashboardWeekCard
          :countdown="countdown"
          :loading="loading"
        />

        <DashboardStatusCard
          :mounted-slots="cartridgesStore.slots"
          :mounted-count="mountedCount"
          :pending-updates-count="pendingUpdatesCount"
          :focus-minutes-today="pomodoroStore.minutesToday"
          :focus-rounds-today="pomodoroStore.doneToday"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ArrowRight, ArrowUpCircle } from 'lucide-vue-next'
import { api } from '@/api/client'
import { useCartridgesStore } from '@/stores/cartridges'
import { usePomodoroStore } from '@/stores/pomodoro'
import type {
  DashboardStats,
  ExamCountdownData,
  MistakeRecord,
  SubjectSpark,
} from '@/types'
import PageHeader from '@/components/common/PageHeader.vue'
import ExamCountdownCard from '@/components/common/ExamCountdownCard.vue'
import DashboardWeekCard from '@/components/dashboard/DashboardWeekCard.vue'
import DashboardStatusCard from '@/components/dashboard/DashboardStatusCard.vue'
import DashboardRecentList from '@/components/dashboard/DashboardRecentList.vue'

const cartridgesStore = useCartridgesStore()
const pomodoroStore = usePomodoroStore()

const loading = ref(true)
const countdown = ref<ExamCountdownData | null>(null)
const stats = ref<DashboardStats | null>(null)
const recentMistakes = ref<MistakeRecord[]>([])
const recentNotes = ref<SubjectSpark[]>([])

const subtitleText = computed(() => countdown.value?.title?.trim() || '个人备考工作台')

const dueTotal = computed(() => stats.value?.due_mistakes ?? recentMistakes.value.length)
const notesTotal = computed(
  () => stats.value?.total_notes ?? stats.value?.total_sparks ?? recentNotes.value.length
)

const mountedCount = computed(() =>
  cartridgesStore.slots.length > 0
    ? cartridgesStore.mountedCount
    : (stats.value?.mounted_cartridges_count ?? 0)
)

const pendingUpdatesCount = computed(() =>
  cartridgesStore.slots.length > 0
    ? cartridgesStore.pendingUpdatesCount
    : (stats.value?.pending_updates_count ?? 0)
)

async function loadDashboard() {
  loading.value = true
  try {
    const data = await api.getDashboardStats()
    stats.value = data.stats ?? null
    countdown.value = data.countdown ?? null
    recentMistakes.value = Array.isArray(data.recent_due_mistakes)
      ? data.recent_due_mistakes
      : []
    recentNotes.value = Array.isArray(data.recent_sparks) ? data.recent_sparks : []

    if (!countdown.value) {
      try {
        countdown.value = await api.getCountdown()
      } catch (err) {
        console.error('Failed to load fallback countdown:', err)
      }
    }
  } catch (e) {
    console.error('Failed to load dashboard stats:', e)
    try {
      countdown.value = await api.getCountdown()
    } catch (err) {
      console.error('Failed to load countdown:', err)
    }
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void loadDashboard()
  void cartridgesStore.loadSlots()
})
</script>
