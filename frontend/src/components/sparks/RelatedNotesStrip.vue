<template>
  <section
    v-if="!loading && notes.length > 0"
    class="pt-5 border-t border-border-subtle dark:border-dark-border-subtle space-y-2.5"
  >
    <div class="flex items-center gap-1.5 text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary">
      <BookOpen class="w-3.5 h-3.5 text-accent dark:text-accent-dark shrink-0" :stroke-width="1.5" />
      <span>关联学科笔记</span>
      <span class="font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted">{{ notes.length }}</span>
    </div>

    <div class="flex flex-wrap gap-2">
      <router-link
        v-for="note in notes"
        :key="String(note.id)"
        :to="`/sparks?spark_id=${encodeURIComponent(String(note.id))}`"
        class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-surface-canvas dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-ink-primary dark:text-dark-ink-primary hover:border-accent/50 dark:hover:border-accent-dark/50 hover:text-accent dark:hover:text-accent-dark transition-colors max-w-full"
      >
        <Lightbulb v-if="note.note_type === 'TIP'" class="w-3.5 h-3.5 text-status-draft-text dark:text-dark-status-draft-text shrink-0" :stroke-width="1.5" />
        <FileText v-else class="w-3.5 h-3.5 text-ink-muted dark:text-dark-ink-muted shrink-0" :stroke-width="1.5" />
        <span class="truncate max-w-[240px]">{{ stripLeadingEmoji(note.title) }}</span>
        <span
          v-if="note.is_readonly"
          class="text-[10px] px-1 py-0.5 rounded bg-surface-inset dark:bg-dark-surface-card text-ink-muted dark:text-dark-ink-muted shrink-0"
        >
          卡带
        </span>
      </router-link>
    </div>
  </section>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { BookOpen, FileText, Lightbulb } from 'lucide-vue-next'
import { api } from '@/api/client'
import type { SubjectSpark } from '@/types'
import { stripLeadingEmoji } from '@/utils/choiceCheck'

const props = defineProps<{
  kpId?: number | string | null
  mistakeId?: number | null
  questionId?: number | string | null
}>()

const loading = ref(false)
const notes = ref<SubjectSpark[]>([])
let requestSeq = 0

async function loadNotes() {
  const params: Record<string, string> = {}
  if (props.kpId !== undefined && props.kpId !== null && String(props.kpId).trim()) {
    params.kp_id = String(props.kpId).trim()
  } else if (props.mistakeId !== undefined && props.mistakeId !== null && Number(props.mistakeId) > 0) {
    params.mistake_id = String(props.mistakeId)
  } else if (props.questionId !== undefined && props.questionId !== null && String(props.questionId).trim()) {
    params.question_id = String(props.questionId).trim()
  } else {
    notes.value = []
    return
  }

  const seq = ++requestSeq
  loading.value = true
  try {
    const res = await api.getSparks(params)
    if (seq === requestSeq) {
      notes.value = res.results || []
    }
  } catch {
    if (seq === requestSeq) {
      notes.value = []
    }
  } finally {
    if (seq === requestSeq) {
      loading.value = false
    }
  }
}

watch(
  () => [props.kpId, props.mistakeId, props.questionId],
  () => {
    void loadNotes()
  },
  { immediate: true },
)
</script>
