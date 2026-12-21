<template>
  <div class="relative overflow-hidden rounded-3xl border border-white/80 bg-white/70 backdrop-blur-xl shadow-apple-card transition-all duration-300 hover:shadow-apple-card-hover group">
    <!-- 背景多维环境光晕 (Apple Ambient Glow) -->
    <div class="absolute -right-20 -top-20 w-80 h-80 bg-gradient-to-br from-amber-400/15 via-blue-500/10 to-indigo-500/15 rounded-full blur-3xl pointer-events-none group-hover:scale-105 transition-transform duration-700"></div>
    <div class="absolute -left-20 -bottom-20 w-72 h-72 bg-gradient-to-tr from-purple-400/10 via-pink-400/8 to-blue-400/10 rounded-full blur-3xl pointer-events-none"></div>

    <div class="relative p-5 sm:p-6 lg:p-7 space-y-6 z-10">
      <!-- 顶部 Header: 考试信息、状态微章与全景周历入口 -->
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-black/[0.05] pb-4">
        <div class="space-y-1">
          <div class="flex flex-wrap items-center gap-2">
            <span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold tracking-wide uppercase bg-blue-500/10 text-apple-blue border border-blue-500/20">
              <span class="w-1.5 h-1.5 rounded-full bg-apple-blue animate-ping"></span>
              {{ countdown.title }}
            </span>
            <span class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-500/10 text-amber-700 border border-amber-500/20">
              <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                <path stroke-linecap="round" stroke-linejoin="round" d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
              </svg>
              初试 {{ countdown.exam_date_start.slice(5) }} ~ {{ countdown.exam_date_end.slice(5) }}
            </span>
            <span v-if="countdown.target_score" class="inline-flex items-center px-2 py-0.5 rounded-md text-xs font-mono font-bold bg-emerald-500/10 text-emerald-700 border border-emerald-500/20">
              🎯 {{ countdown.target_score }}
            </span>
          </div>
          <p v-if="countdown.slogan" class="text-xs sm:text-sm text-apple-gray-500 font-medium italic pt-0.5">
            “{{ countdown.slogan }}”
          </p>
        </div>

        <!-- 查看 14 周全景备考周历按钮 -->
        <button
          @click="showRoadmapModal = true"
          class="apple-btn-secondary apple-btn-sm inline-flex items-center gap-1.5 self-start sm:self-auto shrink-0"
        >
          <svg class="w-3.5 h-3.5 text-apple-blue" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4" />
          </svg>
          <span>查看 14 周全景路线图</span>
          <span class="text-apple-gray-400">→</span>
        </button>
      </div>

      <!-- 核心数字区：剩余天数 & 当前周数突出展示 -->
      <div class="grid grid-cols-1 md:grid-cols-12 gap-5 items-center">
        <!-- 左侧 7 栏：大倒计时时钟 -->
        <div class="md:col-span-7 flex flex-wrap items-baseline gap-4 sm:gap-6">
          <!-- 剩余天数大牌 -->
          <div class="flex items-baseline gap-1.5">
            <span class="text-5xl sm:text-6xl lg:text-7xl font-black text-apple-gray-900 tracking-tight font-display bg-clip-text text-transparent bg-gradient-to-r from-apple-gray-900 via-apple-gray-800 to-amber-600">
              {{ countdown.days_remaining }}
            </span>
            <div class="flex flex-col">
              <span class="text-sm sm:text-base font-bold text-apple-gray-600">天</span>
              <span class="text-xs text-apple-gray-500 font-mono tracking-wider uppercase">DAYS LEFT</span>
            </div>
          </div>

          <!-- 精确时分秒脉动时钟 -->
          <div class="flex items-center gap-1.5 py-1 px-3 rounded-2xl bg-black/[0.03] border border-black/[0.04]">
            <div class="text-center">
              <span class="text-base sm:text-xl font-bold font-mono text-apple-gray-800">{{ pad(timeHours) }}</span>
              <span class="block text-[10px] text-apple-gray-500 font-mono">时</span>
            </div>
            <span class="text-apple-gray-400 font-bold">:</span>
            <div class="text-center">
              <span class="text-base sm:text-xl font-bold font-mono text-apple-gray-800">{{ pad(timeMinutes) }}</span>
              <span class="block text-[10px] text-apple-gray-500 font-mono">分</span>
            </div>
            <span class="text-apple-gray-400 font-bold">:</span>
            <div class="text-center">
              <span class="text-base sm:text-xl font-bold font-mono text-apple-blue">{{ pad(timeSeconds) }}</span>
              <span class="block text-[10px] text-apple-gray-500 font-mono">秒</span>
            </div>
          </div>
        </div>

        <!-- 右侧 5 栏：当前第几周状态专属看板 (周数核心呈现) -->
        <div class="md:col-span-5 flex flex-col justify-center rounded-2xl bg-gradient-to-br from-white/90 to-white/40 p-4 border border-white/90 shadow-xs space-y-2.5">
          <!-- 状态标识 -->
          <div class="flex items-center justify-between">
            <span class="text-xs font-semibold text-apple-gray-500 tracking-wider uppercase">当前冲刺周历</span>
            <span 
              class="px-2 py-0.5 rounded-md text-xs font-bold font-mono"
              :class="statusBadgeClass"
            >
              {{ statusShortLabel }}
            </span>
          </div>

          <!-- 第几周核心大字展示 -->
          <div class="flex items-baseline gap-2">
            <template v-if="countdown.status === 'upcoming'">
              <span class="text-2xl sm:text-3xl font-black text-amber-600 tracking-tight font-display">
                冲刺预备期
              </span>
              <span class="text-xs sm:text-sm font-semibold text-apple-gray-600">
                (倒计 {{ countdown.days_until_first_week }} 天)
              </span>
            </template>
            <template v-else-if="countdown.status === 'in_progress'">
              <span class="text-xs sm:text-sm font-bold text-apple-gray-600">第</span>
              <span class="text-3xl sm:text-4xl font-black text-apple-blue tracking-tight font-display">
                {{ countdown.current_week }}
              </span>
              <span class="text-xs sm:text-sm font-bold text-apple-gray-600">
                / {{ countdown.total_weeks }} 周
              </span>
            </template>
            <template v-else-if="countdown.status === 'exam_day'">
              <span class="text-2xl sm:text-3xl font-black text-red-600 tracking-tight font-display">
                初试决战日！
              </span>
            </template>
            <template v-else>
              <span class="text-2xl sm:text-3xl font-black text-emerald-600 tracking-tight font-display">
                初试已凯旋
              </span>
            </template>
          </div>

          <!-- 说明与日期范围 -->
          <div class="text-xs text-apple-gray-600 flex items-center justify-between pt-1 border-t border-black/[0.04]">
            <span class="flex items-center gap-1">
              <span class="w-1.5 h-1.5 rounded-full bg-emerald-500"></span>
              <span v-if="countdown.status === 'upcoming'">第一周起点: {{ countdown.first_week_start.slice(5) }} (周一)</span>
              <span v-else>本周区间: {{ countdown.current_week_range }}</span>
            </span>
            <span class="font-bold text-apple-gray-800">
              今日 {{ countdown.current_week_day_name }}
            </span>
          </div>
        </div>
      </div>

      <!-- 14 周全周期阶段性进度条与里程碑刻度 -->
      <div class="space-y-2 pt-1">
        <div class="flex items-center justify-between text-xs text-apple-gray-500 font-semibold">
          <div class="flex items-center gap-2">
            <span>备考周期总进度</span>
            <span class="font-mono text-apple-blue font-bold">{{ countdown.progress_percentage }}%</span>
          </div>
          <div class="flex items-center gap-3">
            <span>起点: {{ countdown.first_week_start.slice(5) }} (第1周)</span>
            <span>•</span>
            <span class="text-amber-700 font-semibold">终点: {{ countdown.exam_date_start.slice(5) }} (第{{ countdown.total_weeks }}周)</span>
          </div>
        </div>

        <!-- Apple 物理光感圆滑进度条 -->
        <div class="relative h-2.5 w-full rounded-full bg-black/[0.06] overflow-hidden p-0.5">
          <div 
            class="h-full rounded-full bg-gradient-to-r from-blue-500 via-indigo-500 to-amber-500 transition-all duration-1000 ease-out shadow-xs"
            :style="{ width: `${Math.max(2, countdown.progress_percentage)}%` }"
          ></div>
        </div>

        <!-- 里程碑分界点 (4 个关键阶段) -->
        <div class="grid grid-cols-4 text-[11px] text-apple-gray-500 pt-1">
          <div class="text-left">
            <span class="block font-bold text-apple-gray-700">第 1 周 (09.14)</span>
            <span class="text-[10px] text-apple-gray-500">全面启动·基础攻坚</span>
          </div>
          <div class="text-center">
            <span class="block font-bold text-apple-gray-700">第 5 周 (10月中)</span>
            <span class="text-[10px] text-apple-gray-500">专项深耕·难点突破</span>
          </div>
          <div class="text-center">
            <span class="block font-bold text-apple-gray-700">第 10 周 (11月中)</span>
            <span class="text-[10px] text-apple-gray-500">历年真题·全真模考</span>
          </div>
          <div class="text-right">
            <span class="block font-bold text-amber-700">第 14 周 (12.19)</span>
            <span class="text-[10px] text-amber-600 font-semibold">考研初试·终极决战</span>
          </div>
        </div>
      </div>

      <!-- 本周 7 天节奏点阵 (Monday ~ Sunday) -->
      <div class="flex items-center justify-between bg-black/[0.02] border border-black/[0.04] p-3 rounded-2xl">
        <span class="text-xs font-semibold text-apple-gray-600 hidden sm:inline">本周日程推进：</span>
        <div class="flex-1 sm:max-w-md flex items-center justify-between gap-1.5 sm:gap-2">
          <div
            v-for="(dayName, idx) in ['周一', '周二', '周三', '周四', '周五', '周六', '周日']"
            :key="dayName"
            class="flex-1 py-1.5 px-1 rounded-xl text-center text-xs transition-all flex flex-col items-center gap-0.5"
            :class="[
              idx + 1 === countdown.current_week_day
                ? 'bg-apple-blue text-white font-bold shadow-apple-sm scale-105'
                : idx + 1 < countdown.current_week_day
                  ? 'bg-black/[0.04] text-apple-gray-500'
                  : 'bg-white/60 text-apple-gray-400 border border-black/[0.04]'
            ]"
          >
            <span class="text-[10px] font-mono leading-none">{{ dayName }}</span>
            <span v-if="idx + 1 === countdown.current_week_day" class="text-[9px] leading-none opacity-90">今日</span>
            <span v-else-if="idx + 1 < countdown.current_week_day" class="text-[9px] leading-none text-emerald-600">✓</span>
            <span v-else class="text-[9px] leading-none opacity-40">○</span>
          </div>
        </div>
      </div>
    </div>

    <!-- 14 周全景备考周历路线图模态窗 (Modal) -->
    <transition name="spotlight">
      <div 
        v-if="showRoadmapModal" 
        class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-md"
        @click.self="showRoadmapModal = false"
      >
        <div class="w-full max-w-2xl max-h-[85vh] rounded-3xl bg-white/95 backdrop-blur-2xl border border-white/80 shadow-apple-modal overflow-hidden flex flex-col">
          <!-- 模态框头 -->
          <div class="p-5 border-b border-black/[0.06] flex items-center justify-between bg-white/80 shrink-0">
            <div>
              <h3 class="text-base sm:text-lg font-bold text-apple-gray-900 tracking-tight flex items-center gap-2">
                <span>🗓️ 考研 14 周全景周历对照表</span>
                <span class="text-xs px-2 py-0.5 rounded-full bg-blue-500/10 text-apple-blue font-mono font-bold">
                  {{ countdown.first_week_start.slice(5) }} ~ {{ countdown.exam_date_end.slice(5) }}
                </span>
              </h3>
              <p class="text-xs text-apple-gray-500 pt-0.5">
                以 9 月 14 日为第 1 周起点，至 12 月 19-20 日初试共 14 周周度规划路线
              </p>
            </div>
            <button 
              @click="showRoadmapModal = false"
              class="w-8 h-8 rounded-full bg-black/[0.05] hover:bg-black/[0.1] text-apple-gray-600 flex items-center justify-center spring-press transition-all"
            >
              ✕
            </button>
          </div>

          <!-- 模态框列表内容 -->
          <div class="flex-1 overflow-y-auto p-4 sm:p-5 space-y-2.5">
            <div 
              v-for="item in countdown.weeks_roadmap" 
              :key="item.week"
              @click="goToWeekMistakes(item.week)"
              :title="`点击前往第 ${item.week} 周错题复盘练习`"
              class="p-3.5 rounded-2xl border transition-all flex items-center justify-between gap-3 cursor-pointer hover:border-apple-blue/40 hover:shadow-apple-sm spring-press"
              :class="[
                item.is_current
                  ? 'bg-blue-500/10 border-blue-500/30 shadow-apple-sm'
                  : item.is_past
                    ? 'bg-black/[0.02] border-black/[0.04]'
                    : 'bg-white/80 border-black/[0.05]'
              ]"
            >
              <div class="flex items-center gap-3 min-w-0">
                <div 
                  class="w-10 h-10 rounded-xl flex flex-col items-center justify-center font-mono font-bold text-xs shrink-0"
                  :class="[
                    item.is_current 
                      ? 'bg-apple-blue text-white shadow-xs' 
                      : item.is_past 
                        ? 'bg-black/[0.06] text-apple-gray-500' 
                        : 'bg-amber-500/10 text-amber-700'
                  ]"
                >
                  <span class="text-[9px] uppercase leading-none opacity-80">WK</span>
                  <span class="text-sm leading-none">{{ item.week }}</span>
                </div>
                <div class="space-y-0.5 truncate">
                  <div class="font-bold text-sm text-apple-gray-900 truncate flex items-center gap-2">
                    <span>{{ item.label }}</span>
                    <span v-if="item.is_current" class="text-[10px] px-2 py-0.5 rounded-full bg-blue-600 text-white font-bold">
                      当前所属周
                    </span>
                    <span v-else-if="item.week === 14" class="text-[10px] px-2 py-0.5 rounded-full bg-red-500/15 text-red-700 font-bold">
                      考研初试
                    </span>
                  </div>
                  <div class="text-xs text-apple-gray-500 font-mono">
                    {{ item.range_display }} ({{ item.start_date }} 至 {{ item.end_date }})
                  </div>
                </div>
              </div>

              <div class="shrink-0 text-right">
                <span 
                  v-if="item.is_current"
                  class="text-xs font-bold text-apple-blue"
                >
                  攻坚进行中 →
                </span>
                <span 
                  v-else-if="item.is_past"
                  class="text-xs text-apple-gray-400"
                >
                  已结转 ✓
                </span>
                <span 
                  v-else
                  class="text-xs text-apple-gray-500"
                >
                  未开启
                </span>
              </div>
            </div>
          </div>

          <!-- 模态框底 -->
          <div class="p-4 bg-black/[0.02] border-t border-black/[0.06] flex items-center justify-between text-xs text-apple-gray-500">
            <span>💡 建议以每周为单位总结错题、复盘薄弱章节并打卡学习日记</span>
            <button 
              @click="showRoadmapModal = false"
              class="apple-btn-primary apple-btn-sm"
            >
              我知道了
            </button>
          </div>
        </div>
      </div>
    </transition>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import type { ExamCountdownData } from '@/types'

const props = defineProps<{
  countdown: ExamCountdownData
}>()

const router = useRouter()
const showRoadmapModal = ref(false)

function goToWeekMistakes(week: number) {
  showRoadmapModal.value = false
  router.push({ path: '/mistakes', query: { week: String(week), tab: 'all' } })
}

// 实时秒级倒计时刻度 (时分秒)
const timeHours = ref(0)
const timeMinutes = ref(0)
const timeSeconds = ref(0)
let timer: any = null

function updateClock() {
  const now = new Date()
  // 目标时间设定为 exam_date_start 零点
  const target = new Date(`${props.countdown.exam_date_start}T00:00:00`)
  const diffMs = target.getTime() - now.getTime()

  if (diffMs > 0) {
    const totalSecs = Math.floor(diffMs / 1000)
    timeHours.value = Math.floor((totalSecs % 86400) / 3600)
    timeMinutes.value = Math.floor((totalSecs % 3600) / 60)
    timeSeconds.value = totalSecs % 60
  } else {
    timeHours.value = 0
    timeMinutes.value = 0
    timeSeconds.value = 0
  }
}

function pad(num: number): string {
  return num < 10 ? `0${num}` : `${num}`
}

const statusBadgeClass = computed(() => {
  switch (props.countdown.status) {
    case 'upcoming':
      return 'bg-amber-500/15 text-amber-700 border border-amber-500/30'
    case 'in_progress':
      return 'bg-blue-500/15 text-apple-blue border border-blue-500/30'
    case 'exam_day':
      return 'bg-red-500/15 text-red-700 border border-red-500/30 animate-pulse'
    case 'completed':
      return 'bg-emerald-500/15 text-emerald-700 border border-emerald-500/30'
    default:
      return 'bg-black/[0.05] text-apple-gray-600'
  }
})

const statusShortLabel = computed(() => {
  switch (props.countdown.status) {
    case 'upcoming':
      return '冲刺蓄力期'
    case 'in_progress':
      return '高能冲刺中'
    case 'exam_day':
      return '考研决战中'
    case 'completed':
      return '初试已完成'
    default:
      return '备战考研'
  }
})

onMounted(() => {
  updateClock()
  timer = setInterval(updateClock, 1000)
})

onUnmounted(() => {
  if (timer) clearInterval(timer)
})
</script>
