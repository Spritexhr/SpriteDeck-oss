<template>
  <div class="max-w-7xl mx-auto space-y-7">
    <!-- 考研冲刺倒计时与当前第几周核心大看板 (Apple Design) -->
    <ExamCountdownCard v-if="countdown" :countdown="countdown" />

    <!-- 顶部四项核心指标卡片：Apple 毛玻璃 + 触感弹簧浮起 + 原生系统色徽标 -->
    <div class="grid grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-5">

      <!-- 1. 真题总收录 -->
      <GlassCard hoverable padding="sm" class="flex flex-col justify-between group">
        <div class="flex items-center justify-between">
          <span class="text-apple-gray-600 text-xs sm:text-sm font-semibold tracking-tight">真题库收录</span>
          <div class="w-8 h-8 rounded-xl bg-blue-500/10 text-apple-blue flex items-center justify-center text-xs group-hover:scale-110 spring-press transition-transform">
            <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
            </svg>
          </div>
        </div>
        <div class="mt-3 flex items-baseline gap-1.5">
          <span class="text-3xl sm:text-4xl font-bold text-apple-gray-900 tracking-tight font-display">{{ stats.total_questions }}</span>
          <span class="text-xs sm:text-sm text-apple-gray-500 font-medium">道历年真题</span>
        </div>
      </GlassCard>

      <!-- 2. 本周待攻克错题 -->
      <GlassCard hoverable padding="sm" class="flex flex-col justify-between group">
        <div class="flex items-center justify-between">
          <span class="text-apple-gray-600 text-xs sm:text-sm font-semibold tracking-tight">本周待攻克错题</span>
          <div class="w-8 h-8 rounded-xl bg-amber-500/10 text-apple-orange flex items-center justify-center text-xs group-hover:scale-110 spring-press transition-transform">
            <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
            </svg>
          </div>
        </div>
        <div class="mt-3 flex items-baseline gap-1.5">
          <span class="text-3xl sm:text-4xl font-bold text-apple-gray-900 tracking-tight font-display">
            {{ stats.this_week_due ?? stats.due_mistakes }}
          </span>
          <span class="text-xs sm:text-sm text-amber-600 font-medium">周末攻坚</span>
        </div>
      </GlassCard>

      <!-- 3. 已彻底攻克 -->
      <GlassCard hoverable padding="sm" class="flex flex-col justify-between group">
        <div class="flex items-center justify-between">
          <span class="text-apple-gray-600 text-xs sm:text-sm font-semibold tracking-tight">已彻底攻克</span>
          <div class="w-8 h-8 rounded-xl bg-emerald-500/10 text-apple-green flex items-center justify-center text-xs group-hover:scale-110 spring-press transition-transform">
            <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          </div>
        </div>
        <div class="mt-3 flex items-baseline gap-1.5">
          <span class="text-3xl sm:text-4xl font-bold text-apple-gray-900 tracking-tight font-display">{{ stats.resolved_mistakes }}</span>
          <span class="text-xs sm:text-sm text-apple-gray-500 font-medium">道已归档</span>
        </div>
      </GlassCard>

      <!-- 4. 学科 Spark 灵感 -->
      <GlassCard hoverable padding="sm" class="flex flex-col justify-between group">
        <div class="flex items-center justify-between">
          <span class="text-apple-gray-600 text-xs sm:text-sm font-semibold tracking-tight">学科 Spark 灵感</span>
          <div class="w-8 h-8 rounded-xl bg-purple-500/10 text-apple-purple flex items-center justify-center text-xs group-hover:scale-110 spring-press transition-transform">
            <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M13 10V3L4 14h7v7l9-11h-7z" />
            </svg>
          </div>
        </div>
        <div class="mt-3 flex items-baseline gap-1.5">
          <span class="text-3xl sm:text-4xl font-bold text-apple-gray-900 tracking-tight font-display">{{ stats.total_sparks }}</span>
          <span class="text-xs sm:text-sm text-apple-gray-500 font-medium">条深度顿悟</span>
        </div>
      </GlassCard>
    </div>

    <!-- 主体分栏：左侧待复盘错题卡片流，右侧最新灵感与学习日记 -->
    <div class="grid grid-cols-1 lg:grid-cols-3 gap-6 lg:gap-7">
      <!-- 左侧：待复盘错题卡片流 (2 栏跨度) -->
      <div class="lg:col-span-2 space-y-4">
        <div class="flex items-center justify-between px-1">
          <div class="flex items-center gap-2.5">
            <span class="w-2 h-2 rounded-full bg-apple-orange"></span>
            <h2 class="text-sm sm:text-base font-bold text-apple-gray-900 tracking-tight">本周待复盘攻坚错题</h2>
            <span v-if="dueMistakes.length" class="text-xs px-2.5 py-0.5 rounded-full bg-amber-500/10 text-amber-700 font-bold border border-amber-500/20">
              {{ dueMistakes.length }} 题待攻克
            </span>
          </div>
          <router-link to="/mistakes" class="text-xs sm:text-sm font-semibold text-apple-blue hover:text-apple-blue-hover flex items-center gap-1 spring-press">
            <span>进入错题工坊</span>
            <span>→</span>
          </router-link>
        </div>

        <div v-if="loading" class="space-y-3">
          <div v-for="i in 3" :key="i" class="h-28 rounded-2xl glass-card animate-pulse"></div>
        </div>

        <div v-else-if="dueMistakes.length === 0" class="p-10 text-center rounded-2xl glass-card flex flex-col items-center justify-center space-y-3">
          <div class="w-12 h-12 rounded-full bg-emerald-500/10 text-apple-green flex items-center justify-center">
            <svg class="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7" />
            </svg>
          </div>
          <div class="space-y-1">
            <h3 class="font-bold text-apple-gray-900 text-sm tracking-tight">本周暂无待攻克错题</h3>
            <p class="text-xs text-apple-gray-400">当周错题已全部消化解决，轻装进入下周真题突破</p>
          </div>
          <router-link to="/questions" class="mt-2 apple-btn-primary text-xs sm:text-sm">
            前往真题大厅
          </router-link>
        </div>

        <div v-else class="space-y-3.5">
          <GlassCard
            v-for="item in dueMistakes"
            :key="item.id"
            padding="sm"
            hoverable
            class="space-y-3"
          >
            <div class="flex items-start justify-between gap-4">
              <div class="space-y-2 flex-1 min-w-0">
                <div class="flex flex-wrap items-center gap-1.5">
                  <BadgeTag variant="concept">{{ item.error_reason_type_display }}</BadgeTag>
                  <BadgeTag v-if="item.question?.subject" variant="subject">{{ item.question.subject.name }}</BadgeTag>
                  <BadgeTag v-if="paperLabel(item.question)" variant="year">{{ paperLabel(item.question) }}</BadgeTag>
                  <BadgeTag v-if="item.is_this_week" variant="warning">本周新增</BadgeTag>
                  <span v-if="item.is_starred" class="text-xs font-bold text-amber-700 bg-amber-500/15 border border-amber-500/30 px-2.5 py-0.5 rounded-md flex items-center gap-1">
                    ★ 重点
                  </span>
                </div>

                <div class="text-sm sm:text-base font-normal text-apple-gray-900 leading-relaxed tracking-tight">
                  <FormulaRenderer :content="item.question ? item.question.content : item.custom_content" />
                </div>

                <div v-if="item.takeaway_notes || item.my_mistake_detail" class="text-xs sm:text-sm text-apple-gray-700 bg-black/[0.02] border border-black/[0.04] p-3 rounded-xl leading-relaxed space-y-1">
                  <span class="font-bold text-apple-gray-900 block tracking-tight">复盘要点:</span>
                  <FormulaRenderer :content="item.takeaway_notes || item.my_mistake_detail" />
                </div>
              </div>

              <!-- 右侧快速攻克按钮 (Apple 触感胶囊) -->
              <div class="flex flex-col items-end gap-2.5 shrink-0">
                <button
                  @click="handleReview(item.id)"
                  class="apple-btn-primary px-3.5 py-1.5 text-xs sm:text-sm"
                  title="标记本周已攻克掌握"
                >
                  标记攻克
                </button>
                <router-link
                  v-if="item.question"
                  :to="`/questions/${item.question.id}`"
                  class="text-xs font-semibold text-apple-gray-500 hover:text-apple-blue flex items-center gap-1 transition-colors"
                >
                  <span>查看原题</span>
                  <span>→</span>
                </router-link>
              </div>
            </div>
          </GlassCard>
        </div>
      </div>

      <!-- 右侧：最新灵感火花与每日学习日记 -->
      <div class="space-y-6">
        <!-- 1. 学科 Spark 灵感 -->
        <!-- 1. 最新学科笔记精选 -->
        <div class="space-y-3">
          <div class="flex items-center justify-between px-1">
            <div class="flex items-center gap-2">
              <span class="w-2 h-2 rounded-full bg-apple-purple"></span>
              <h2 class="text-sm sm:text-base font-bold text-apple-gray-900 tracking-tight">最新学科笔记</h2>
            </div>
            <router-link to="/sparks" class="text-xs sm:text-sm font-semibold text-apple-blue hover:text-apple-blue-hover spring-press">
              笔记库 →
            </router-link>
          </div>

          <div v-if="recentSparks.length === 0" class="p-6 text-center rounded-2xl glass-card text-xs sm:text-sm text-apple-gray-400">
            暂无记录笔记
          </div>

          <div v-else class="space-y-3">
            <router-link
              v-for="spark in recentSparks"
              :key="spark.id"
              :to="'/sparks?spark_id=' + spark.id"
              class="block"
            >
              <GlassCard
                padding="sm"
                hoverable
                class="space-y-2 group"
              >
                <div class="flex items-center justify-between">
                  <div class="flex items-center gap-1.5">
                    <BadgeTag :variant="spark.note_type === 'TIP' ? 'warning' : 'primary'">
                      {{ spark.note_type_display || (spark.note_type === 'TIP' ? '💡 快速小贴士' : '📄 专题文章') }}
                    </BadgeTag>
                    <span v-if="spark.subject" class="text-xs text-apple-gray-500 font-medium truncate max-w-[120px]">
                      {{ spark.subject.name }}
                    </span>
                  </div>
                  <span v-if="spark.related_mistakes?.length" class="text-xs text-emerald-600 font-medium">
                    📌 {{ spark.related_mistakes.length }} 个例题
                  </span>
                </div>
                <h4 class="text-sm font-bold text-apple-gray-900 leading-snug tracking-tight group-hover:text-apple-blue transition-colors">
                  {{ spark.title }}
                </h4>
                <p class="text-xs sm:text-sm text-apple-gray-600 line-clamp-2 leading-relaxed">
                  {{ spark.content }}
                </p>
              </GlassCard>
            </router-link>
          </div>
        </div>

        <!-- 2. 每日学习日常记 -->
        <div class="space-y-3">
          <div class="flex items-center justify-between px-1">
            <div class="flex items-center gap-2">
              <span class="w-2 h-2 rounded-full bg-apple-blue"></span>
              <h2 class="text-sm sm:text-base font-bold text-apple-gray-900 tracking-tight">学习日常记</h2>
            </div>
            <router-link to="/daily-log" class="text-xs sm:text-sm font-semibold text-apple-blue hover:text-apple-blue-hover spring-press">
              写日记 →
            </router-link>
          </div>

          <GlassCard v-if="recentLogs.length > 0" padding="md" class="space-y-2.5">
            <div class="flex items-center justify-between">
              <span class="text-sm font-bold text-apple-gray-900 tracking-tight">{{ recentLogs[0].title }}</span>
              <BadgeTag variant="primary">{{ recentLogs[0].date }}</BadgeTag>
            </div>
            <div class="text-xs sm:text-sm text-apple-gray-700 flex items-center gap-2 font-medium">
              <span>学习投入: <b class="text-apple-gray-900 font-bold font-mono">{{ recentLogs[0].duration_hours }}h</b></span>
            </div>
            <p v-if="recentLogs[0].content || recentLogs[0].completed_tasks || recentLogs[0].summary_notes" class="text-xs sm:text-sm text-apple-gray-600 line-clamp-3 leading-relaxed bg-black/[0.02] p-2.5 rounded-xl border border-black/[0.04] whitespace-pre-wrap">
              {{ recentLogs[0].content || recentLogs[0].completed_tasks || recentLogs[0].summary_notes }}
            </p>
          </GlassCard>
          <div v-else class="p-6 text-center rounded-2xl glass-card text-xs sm:text-sm text-apple-gray-400">
            暂无今日日常记录
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { api } from '@/api/client'
import type { DashboardStats, ExamCountdownData, MistakeRecord, SubjectSpark, StudyDailyLog } from '@/types'
import { paperLabel } from '@/utils/paper'
import GlassCard from '@/components/common/GlassCard.vue'
import BadgeTag from '@/components/common/BadgeTag.vue'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'
import ExamCountdownCard from '@/components/common/ExamCountdownCard.vue'
import { useFeedback } from '@/composables/useFeedback'

const { toast } = useFeedback()
const loading = ref(true)
const countdown = ref<ExamCountdownData | null>(null)
const stats = ref<DashboardStats>({
  total_questions: 0,
  total_mistakes: 0,
  due_mistakes: 0,
  resolved_mistakes: 0,
  starred_mistakes: 0,
  total_knowledge_points: 0,
  total_sparks: 0,
})

const dueMistakes = ref<MistakeRecord[]>([])
const recentSparks = ref<SubjectSpark[]>([])
const recentLogs = ref<StudyDailyLog[]>([])

async function fetchStats() {
  try {
    loading.value = true
    const res = await api.getDashboardStats()
    stats.value = res.stats
    if (res.countdown) {
      countdown.value = res.countdown
    } else {
      const cd = await api.getCountdown()
      countdown.value = cd
    }
    dueMistakes.value = res.recent_due_mistakes
    recentSparks.value = res.recent_sparks
    recentLogs.value = res.recent_daily_logs
  } catch (e) {
    console.error('Failed to load dashboard stats:', e)
  } finally {
    loading.value = false
  }
}


async function handleReview(id: number) {
  try {
    await api.toggleMistakeResolve(id)
    dueMistakes.value = dueMistakes.value.filter(m => m.id !== id)
    if (stats.value.this_week_due !== undefined) {
      stats.value.this_week_due = Math.max(0, stats.value.this_week_due - 1)
    }
    stats.value.due_mistakes = Math.max(0, stats.value.due_mistakes - 1)
    stats.value.resolved_mistakes += 1
    toast.success('已标记攻克')
  } catch (e) {
    toast.error('操作失败，请重试')
  }
}

onMounted(fetchStats)
</script>
