<template>
  <!-- 第 3 栏：编辑部暖纸研读工作台 -->
  <section
    aria-label="考点研读区"
    class="flex-1 min-w-0 min-h-0 flex flex-col bg-surface-canvas dark:bg-dark-surface-canvas overflow-hidden relative"
    :class="visibleOnMobile ? 'flex' : 'hidden lg:flex'"
  >
    <!-- 顶部极简导航条 -->
    <div
      v-if="(activeMode === 'kp' && activeKpDetail) || (activeMode === 'questions' && selectedChapter)"
      class="h-[52px] px-4 sm:px-6 border-b border-border-subtle dark:border-dark-border-subtle bg-surface-canvas dark:bg-dark-surface-canvas flex items-center justify-between gap-3 shrink-0"
    >
      <!-- 考点模式面包屑与翻页 -->
      <template v-if="activeMode === 'kp' && activeKpDetail">
        <div class="flex items-center gap-1.5 text-xs text-ink-muted dark:text-dark-ink-muted truncate min-w-0">
          <span class="truncate">{{ stripLeadingEmoji(activeKpDetail.subject) }}</span>
          <span class="opacity-50 shrink-0">/</span>
          <span class="truncate">{{ stripLeadingEmoji(activeKpDetail.chapter) }}</span>
        </div>

        <div v-if="currentChapterKpsCount > 0" class="flex items-center gap-1 shrink-0">
          <button
            type="button"
            class="h-7 w-7 rounded-md flex items-center justify-center border transition-colors"
            :class="currentKpIndex > 0
              ? 'bg-surface-card dark:bg-dark-surface-card border-border-subtle dark:border-dark-border-subtle text-ink-primary dark:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset'
              : 'border-transparent text-ink-muted/40 dark:text-dark-ink-muted/40 cursor-not-allowed'"
            :disabled="currentKpIndex <= 0"
            title="上一个考点 (↑)"
            @click="emit('navigate-kp', -1)"
          >
            <ChevronLeft class="w-4 h-4" :stroke-width="1.5" />
          </button>
          <span class="text-xs font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted px-1.5">
            {{ currentKpIndex >= 0 ? currentKpIndex + 1 : '-' }} / {{ currentChapterKpsCount }}
          </span>
          <button
            type="button"
            class="h-7 w-7 rounded-md flex items-center justify-center border transition-colors"
            :class="currentKpIndex >= 0 && currentKpIndex < currentChapterKpsCount - 1
              ? 'bg-surface-card dark:bg-dark-surface-card border-border-subtle dark:border-dark-border-subtle text-ink-primary dark:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset'
              : 'border-transparent text-ink-muted/40 dark:text-dark-ink-muted/40 cursor-not-allowed'"
            :disabled="currentKpIndex < 0 || currentKpIndex >= currentChapterKpsCount - 1"
            title="下一个考点 (↓)"
            @click="emit('navigate-kp', 1)"
          >
            <ChevronRight class="w-4 h-4" :stroke-width="1.5" />
          </button>
        </div>
      </template>

      <!-- 本节考题模式顶栏 -->
      <template v-else-if="activeMode === 'questions' && selectedChapter">
        <div class="flex items-center gap-2.5 min-w-0">
          <AppButton variant="ghost" size="xs" @click="emit('back-to-kp')">
            <ArrowLeft class="w-3.5 h-3.5" :stroke-width="1.5" />
            <span>返回考点研读</span>
          </AppButton>
          <span class="h-3.5 w-px bg-border-subtle dark:bg-dark-border-subtle shrink-0" aria-hidden="true"></span>
          <span class="text-xs font-medium text-ink-primary dark:text-dark-ink-primary truncate">
            {{ stripLeadingEmoji(selectedChapter.name) }}
          </span>
        </div>
        <span class="text-xs font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted shrink-0">
          共 {{ chapterQuestions.length }} 题
        </span>
      </template>
    </div>

    <!-- 主滚动阅读区 -->
    <div ref="scrollContainerRef" class="flex-1 min-h-0 overflow-y-auto p-4 sm:p-5 lg:p-6 pb-20">
      <!-- 加载态 -->
      <div v-if="detailLoading" class="py-24 flex flex-col items-center justify-center gap-2.5 text-xs text-ink-muted dark:text-dark-ink-muted">
        <div class="w-5 h-5 rounded-full border-2 border-accent dark:border-accent-dark border-t-transparent animate-spin"></div>
        <span>正在加载考点详情...</span>
      </div>

      <!-- 模式 A：开放式编辑部考点研读纸张（无嵌套盒子） -->
      <article
        v-else-if="activeMode === 'kp' && activeKpDetail"
        class="kt-reading-prose max-w-3xl xl:max-w-4xl mx-auto w-full min-w-0 bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl px-5 py-6 sm:px-6 xl:px-7 sm:py-8 space-y-8"
      >
        <!-- 卡带只读提示条 -->
        <div
          v-if="isActiveKpReadonly"
          class="px-3.5 py-2 rounded-lg bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle flex items-center gap-2 text-xs text-ink-secondary dark:text-dark-ink-secondary"
        >
          <Disc3 class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span class="truncate">
            来自卡带「<strong class="font-medium text-ink-primary dark:text-dark-ink-primary">{{ activeKpSourceMeta?.cartridge_title || stripLeadingEmoji(activeKpDetail.subject) }}</strong>」
            <template v-if="activeKpSourceMeta?.version"> v{{ activeKpSourceMeta.version }}</template>
            · 只读快照
          </span>
        </div>

        <!-- 标题与核心元数据 -->
        <header class="space-y-3">
          <h1 class="font-serif text-[24px] sm:text-[26px] font-medium leading-snug tracking-tight text-ink-primary dark:text-dark-ink-primary">
            {{ stripLeadingEmoji(activeKpDetail.name) }}
          </h1>
          <div class="flex items-center gap-4 flex-wrap text-xs text-ink-secondary dark:text-dark-ink-secondary pt-0.5">
            <span class="inline-flex items-center gap-1 tabular-nums">
              <Star class="w-3.5 h-3.5 text-status-draft-text dark:text-dark-status-draft-text" :stroke-width="1.5" aria-hidden="true" />
              <span>重要度 {{ activeKpDetail.importance }}</span>
            </span>
            <span class="inline-flex items-center gap-1 tabular-nums">
              <Activity class="w-3.5 h-3.5 text-ink-muted dark:text-dark-ink-muted" :stroke-width="1.5" aria-hidden="true" />
              <span>{{ activeKpDetail.frequency }} 次考查</span>
            </span>
          </div>
        </header>

        <!-- 核心公式与定理 -->
        <section
          v-if="activeKpDetail.core_formulas"
          class="border-t border-border-subtle dark:border-dark-border-subtle pt-7 space-y-3"
        >
          <div class="flex items-center justify-between gap-2">
            <h2 class="flex items-center gap-2 text-sm font-semibold text-ink-primary dark:text-dark-ink-primary">
              <Sigma class="w-4 h-4 text-accent dark:text-accent-dark" :stroke-width="1.5" aria-hidden="true" />
              <span>核心公式与定理</span>
            </h2>
            <button
              type="button"
              class="inline-flex items-center gap-1.5 text-xs text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary px-2 py-1 rounded-md hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
              @click="copyFormulas(activeKpDetail.core_formulas)"
            >
              <Check v-if="copiedFormula" class="w-3.5 h-3.5 text-status-mounted-text dark:text-dark-status-mounted-text" :stroke-width="1.75" />
              <Copy v-else class="w-3.5 h-3.5" :stroke-width="1.5" />
              <span>{{ copiedFormula ? '已复制' : '复制 LaTeX' }}</span>
            </button>
          </div>
          <div class="p-4 sm:p-5 rounded-lg bg-surface-canvas dark:bg-dark-surface-canvas border border-border-subtle dark:border-dark-border-subtle overflow-x-auto text-sm leading-relaxed text-ink-primary dark:text-dark-ink-primary select-text">
            <FormulaRenderer :content="activeKpDetail.core_formulas" />
          </div>
        </section>

        <!-- 命题风格与避坑（编辑部陶土左竖线引文风格） -->
        <section
          v-if="activeKpDetail.examiner_style"
          class="border-t border-border-subtle dark:border-dark-border-subtle pt-7"
        >
          <div class="pl-4 border-l-2 border-accent dark:border-accent-dark space-y-2">
            <h2 class="flex items-center gap-1.5 text-sm font-semibold text-ink-primary dark:text-dark-ink-primary">
              <AlertTriangle class="w-4 h-4 text-accent dark:text-accent-dark" :stroke-width="1.5" aria-hidden="true" />
              <span>命题风格与避坑要诀</span>
            </h2>
            <FormulaRenderer
              :content="activeKpDetail.examiner_style"
              class="text-sm leading-relaxed text-ink-secondary dark:text-dark-ink-secondary select-text"
            />
          </div>
        </section>

        <!-- 深度剖析与破题通法 -->
        <section
          v-if="activeKpDetail.summary_notes"
          class="border-t border-border-subtle dark:border-dark-border-subtle pt-7 space-y-3"
        >
          <h2 class="flex items-center gap-2 text-sm font-semibold text-ink-primary dark:text-dark-ink-primary">
            <BookOpen class="w-4 h-4 text-ink-secondary dark:text-dark-ink-secondary" :stroke-width="1.5" aria-hidden="true" />
            <span>深度剖析与破题通法</span>
          </h2>
          <FormulaRenderer
            :content="activeKpDetail.summary_notes"
            class="text-sm leading-relaxed text-ink-primary dark:text-dark-ink-primary select-text"
          />
        </section>

        <!-- 关联考题（纯横线分隔，无盒子套盒子） -->
        <section class="border-t border-border-subtle dark:border-dark-border-subtle pt-7 space-y-3">
          <div class="flex items-center justify-between gap-2">
            <h2 class="flex items-center gap-2 text-sm font-semibold text-ink-primary dark:text-dark-ink-primary">
              <FileText class="w-4 h-4 text-ink-secondary dark:text-dark-ink-secondary" :stroke-width="1.5" aria-hidden="true" />
              <span>关联考题</span>
              <span class="font-mono tabular-nums font-normal text-xs text-ink-muted dark:text-dark-ink-muted">
                ({{ activeKpDetail.related_questions?.length || 0 }})
              </span>
            </h2>
            <router-link
              v-if="selectedChapter"
              :to="`/questions?subject=${selectedSubjectKey || ''}&chapter=${selectedChapter.id}&kp=${activeKpDetail.id}`"
              class="text-xs font-medium text-accent dark:text-accent-dark hover:underline shrink-0"
            >
              前往题库练习 →
            </router-link>
          </div>

          <div
            v-if="!activeKpDetail.related_questions?.length"
            class="py-8 text-center text-xs text-ink-muted dark:text-dark-ink-muted border border-dashed border-border-subtle dark:border-dark-border-subtle rounded-lg"
          >
            该考点暂无直属关联考题
          </div>

          <div v-else class="divide-y divide-border-subtle dark:divide-dark-border-subtle">
            <div
              v-for="rq in activeKpDetail.related_questions"
              :key="String(getQuestionRefId(rq))"
              class="py-5 first:pt-2 last:pb-0 space-y-3"
            >
              <!-- 题号元数据与操作 -->
              <div class="flex items-center justify-between gap-3">
                <div class="flex items-center gap-2 min-w-0 flex-nowrap text-xs">
                  <span class="px-2 py-0.5 rounded-md bg-surface-inset dark:bg-dark-surface-inset text-ink-primary dark:text-dark-ink-primary font-mono tabular-nums font-medium shrink-0">
                    {{ paperLabel(rq) || '未分卷' }} #{{ rq.question_number || rq.id }}
                  </span>
                  <span
                    v-if="(rq as any).is_readonly"
                    class="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary text-xs shrink-0"
                  >
                    <Disc3 class="w-3 h-3" :stroke-width="1.5" aria-hidden="true" />
                    <span>卡带</span>
                  </span>
                  <span
                    v-if="rq.question_type_display"
                    class="text-ink-muted dark:text-dark-ink-muted truncate"
                    :title="stripLeadingEmoji(rq.question_type_display)"
                  >
                    {{ stripLeadingEmoji(rq.question_type_display) }}
                  </span>
                  <span v-if="rq.score" class="text-ink-muted dark:text-dark-ink-muted font-mono tabular-nums shrink-0 whitespace-nowrap">
                    {{ rq.score }} 分
                  </span>
                </div>

                <div class="flex items-center gap-2.5 shrink-0 whitespace-nowrap text-xs">
                  <button
                    type="button"
                    class="text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary inline-flex items-center gap-1 transition-colors"
                    @click="emit('toggle-question-expand', getQuestionRefId(rq))"
                  >
                    <span>{{ expandedQuestionIds.has(String(getQuestionRefId(rq))) ? '收起解析' : '查看解析' }}</span>
                    <ChevronUp v-if="expandedQuestionIds.has(String(getQuestionRefId(rq)))" class="w-3.5 h-3.5" :stroke-width="1.5" />
                    <ChevronDown v-else class="w-3.5 h-3.5" :stroke-width="1.5" />
                  </button>
                  <router-link
                    :to="getQuestionRoute(rq)"
                    class="text-accent dark:text-accent-dark hover:underline font-medium inline-flex items-center gap-0.5"
                  >
                    <span>打开详解</span>
                    <ArrowUpRight class="w-3.5 h-3.5" :stroke-width="1.5" />
                  </router-link>
                </div>
              </div>

              <!-- 题干 -->
              <FormulaRenderer
                :content="rq.content"
                class="text-sm text-ink-primary dark:text-dark-ink-primary leading-relaxed select-text"
              />

              <ImagePreviewCard
                v-if="getQuestionDiagram(rq)"
                :src="getQuestionDiagram(rq)!"
                label="题干示意图 / 流程图"
                :caption="`${rq.question_number || `#${rq.id}`} 题干示意图`"
                variant="diagram"
                compact
                @preview="(url, title) => lightbox.open(url, title)"
              />

              <!-- 内联展开解析 -->
              <div
                v-if="expandedQuestionIds.has(String(getQuestionRefId(rq)))"
                class="pl-3.5 border-l-2 border-border-strong dark:border-dark-border-strong space-y-3 pt-1 text-sm select-text min-w-0 overflow-x-auto"
              >
                <div
                  v-if="loadingQuestionDetail === String(getQuestionRefId(rq))"
                  class="py-2 text-xs text-ink-muted dark:text-dark-ink-muted"
                >
                  正在加载标准答案与解析...
                </div>
                <template v-else>
                  <div
                    v-if="getQuestionAnswer(rq)"
                    class="p-3 rounded-lg bg-status-mounted-bg dark:bg-dark-status-mounted-bg border border-status-mounted-border dark:border-dark-status-mounted-border space-y-1 min-w-0 overflow-x-auto"
                  >
                    <span class="text-xs font-semibold text-status-mounted-text dark:text-dark-status-mounted-text block">参考答案</span>
                    <FormulaRenderer :content="getQuestionAnswer(rq)" class="text-sm text-ink-primary dark:text-dark-ink-primary leading-relaxed" />
                  </div>

                  <div v-if="getQuestionAnalysis(rq)" class="space-y-1 min-w-0 overflow-x-auto">
                    <span class="text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary block">解题突破与推导</span>
                    <FormulaRenderer :content="getQuestionAnalysis(rq)" class="text-sm text-ink-primary dark:text-dark-ink-primary leading-relaxed" />
                  </div>

                  <ImagePreviewCard
                    v-if="getQuestionAnswerImage(rq)"
                    :src="getQuestionAnswerImage(rq)!"
                    label="参考答案与解析配图"
                    :caption="`${rq.question_number || `#${rq.id}`} 参考答案与解析配图`"
                    variant="answer"
                    compact
                    @preview="(url, title) => lightbox.open(url, title)"
                  />

                  <div
                    v-if="getQuestionTrap(rq)"
                    class="pl-3 border-l-2 border-accent dark:border-accent-dark space-y-1 min-w-0 overflow-x-auto"
                  >
                    <span class="text-xs font-semibold text-status-draft-text dark:text-dark-status-draft-text block">命题陷阱分析</span>
                    <FormulaRenderer :content="getQuestionTrap(rq)" class="text-sm text-ink-secondary dark:text-dark-ink-secondary leading-relaxed" />
                  </div>

                  <p
                    v-if="!getQuestionAnswer(rq) && !getQuestionAnalysis(rq) && !getQuestionAnswerImage(rq) && !getQuestionTrap(rq)"
                    class="text-xs text-ink-muted dark:text-dark-ink-muted"
                  >
                    本题暂未录入参考答案与解析
                  </p>
                </template>
              </div>
            </div>
          </div>
        </section>

        <RelatedNotesStrip :kp-id="activeKpDetail.id" />
      </article>

      <!-- 模式 B：本节关联考题专区 -->
      <article
        v-else-if="activeMode === 'questions' && selectedChapter"
        class="kt-reading-prose max-w-3xl xl:max-w-4xl mx-auto w-full min-w-0 bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl px-5 py-6 sm:px-6 xl:px-7 sm:py-8 space-y-6"
      >
        <header class="space-y-1.5 border-b border-border-subtle dark:border-dark-border-subtle pb-5">
          <div class="text-xs text-ink-muted dark:text-dark-ink-muted">本节关联考题专区</div>
          <div class="flex items-baseline justify-between gap-3 flex-wrap">
            <h1 class="font-serif text-[24px] sm:text-[28px] font-medium leading-tight tracking-tight text-ink-primary dark:text-dark-ink-primary">
              {{ stripLeadingEmoji(selectedChapter.name) }}
            </h1>
            <router-link
              :to="`/questions?subject=${selectedSubjectKey || ''}&chapter=${selectedChapter.id}`"
              class="text-xs font-medium text-accent dark:text-accent-dark hover:underline shrink-0"
            >
              前往题库集中刷题 →
            </router-link>
          </div>
        </header>

        <div class="divide-y divide-border-subtle dark:divide-dark-border-subtle">
          <div
            v-for="q in chapterQuestions"
            :key="String(getQuestionRefId(q))"
            class="py-5 first:pt-1 last:pb-0 space-y-3"
          >
            <div class="flex items-center justify-between gap-3">
              <div class="flex items-center gap-2 min-w-0 flex-nowrap text-xs">
                <span class="px-2 py-0.5 rounded-md bg-surface-inset dark:bg-dark-surface-inset text-ink-primary dark:text-dark-ink-primary font-mono tabular-nums font-medium shrink-0">
                  {{ paperLabel(q) || '未分卷' }} #{{ q.question_number || q.id }}
                </span>
                <span
                  v-if="(q as any).is_readonly"
                  class="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary text-xs shrink-0"
                >
                  <Disc3 class="w-3 h-3" :stroke-width="1.5" aria-hidden="true" />
                  <span>卡带</span>
                </span>
                <span
                  v-if="q.question_type_display"
                  class="text-ink-muted dark:text-dark-ink-muted truncate"
                  :title="stripLeadingEmoji(q.question_type_display)"
                >
                  {{ stripLeadingEmoji(q.question_type_display) }}
                </span>
                <span v-if="q.score" class="text-ink-muted dark:text-dark-ink-muted font-mono tabular-nums shrink-0 whitespace-nowrap">
                  {{ q.score }} 分
                </span>
              </div>

              <div class="flex items-center gap-2.5 shrink-0 whitespace-nowrap text-xs">
                <button
                  type="button"
                  class="text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary inline-flex items-center gap-1 transition-colors"
                  @click="emit('toggle-question-expand', getQuestionRefId(q))"
                >
                  <span>{{ expandedQuestionIds.has(String(getQuestionRefId(q))) ? '收起解析' : '查看解析' }}</span>
                  <ChevronUp v-if="expandedQuestionIds.has(String(getQuestionRefId(q)))" class="w-3.5 h-3.5" :stroke-width="1.5" />
                  <ChevronDown v-else class="w-3.5 h-3.5" :stroke-width="1.5" />
                </button>
                <router-link
                  :to="getQuestionRoute(q)"
                  class="text-accent dark:text-accent-dark hover:underline font-medium inline-flex items-center gap-0.5"
                >
                  <span>打开详解</span>
                  <ArrowUpRight class="w-3.5 h-3.5" :stroke-width="1.5" />
                </router-link>
              </div>
            </div>

            <FormulaRenderer
              :content="q.content"
              class="text-sm text-ink-primary dark:text-dark-ink-primary leading-relaxed select-text"
            />

            <ImagePreviewCard
              v-if="getQuestionDiagram(q)"
              :src="getQuestionDiagram(q)!"
              label="题干示意图 / 流程图"
              :caption="`${q.question_number || `#${q.id}`} 题干示意图`"
              variant="diagram"
              compact
              @preview="(url, title) => lightbox.open(url, title)"
            />

            <div
              v-if="expandedQuestionIds.has(String(getQuestionRefId(q)))"
              class="pl-3.5 border-l-2 border-border-strong dark:border-dark-border-strong space-y-3 pt-1 text-sm select-text min-w-0 overflow-x-auto"
            >
              <div
                v-if="loadingQuestionDetail === String(getQuestionRefId(q))"
                class="py-2 text-xs text-ink-muted dark:text-dark-ink-muted"
              >
                正在加载标准答案与解析...
              </div>
              <template v-else>
                <div
                  v-if="getQuestionAnswer(q)"
                  class="p-3 rounded-lg bg-status-mounted-bg dark:bg-dark-status-mounted-bg border border-status-mounted-border dark:border-dark-status-mounted-border space-y-1 min-w-0 overflow-x-auto"
                >
                  <span class="text-xs font-semibold text-status-mounted-text dark:text-dark-status-mounted-text block">参考答案</span>
                  <FormulaRenderer :content="getQuestionAnswer(q)" class="text-sm text-ink-primary dark:text-dark-ink-primary leading-relaxed" />
                </div>

                <div v-if="getQuestionAnalysis(q)" class="space-y-1 min-w-0 overflow-x-auto">
                  <span class="text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary block">解题突破与推导</span>
                  <FormulaRenderer :content="getQuestionAnalysis(q)" class="text-sm text-ink-primary dark:text-dark-ink-primary leading-relaxed" />
                </div>

                <ImagePreviewCard
                  v-if="getQuestionAnswerImage(q)"
                  :src="getQuestionAnswerImage(q)!"
                  label="参考答案与解析配图"
                  :caption="`${q.question_number || `#${q.id}`} 参考答案与解析配图`"
                  variant="answer"
                  compact
                  @preview="(url, title) => lightbox.open(url, title)"
                />

                <div
                  v-if="getQuestionTrap(q)"
                  class="pl-3 border-l-2 border-accent dark:border-accent-dark space-y-1 min-w-0 overflow-x-auto"
                >
                  <span class="text-xs font-semibold text-status-draft-text dark:text-dark-status-draft-text block">命题陷阱分析</span>
                  <FormulaRenderer :content="getQuestionTrap(q)" class="text-sm text-ink-secondary dark:text-dark-ink-secondary leading-relaxed" />
                </div>

                <p
                  v-if="!getQuestionAnswer(q) && !getQuestionAnalysis(q) && !getQuestionAnswerImage(q) && !getQuestionTrap(q)"
                  class="text-xs text-ink-muted dark:text-dark-ink-muted"
                >
                  本题暂未录入参考答案与解析
                </p>
              </template>
            </div>
          </div>
        </div>
      </article>

      <!-- 未选中占位 -->
      <div v-else class="h-full min-h-[320px] flex flex-col items-center justify-center text-center space-y-2">
        <BookOpen class="w-8 h-8 text-ink-muted/60 dark:text-dark-ink-muted/60" :stroke-width="1.5" aria-hidden="true" />
        <p class="font-serif text-lg font-medium text-ink-primary dark:text-dark-ink-primary">选择一个考点开始研读</p>
        <p class="text-xs text-ink-muted dark:text-dark-ink-muted">在左侧选择章节，于中栏点选考点即可展开公式与关联考题</p>
      </div>
    </div>

    <ImageLightbox :lightbox="lightbox" />
  </section>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  ArrowUpRight,
  BookOpen,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  Copy,
  Disc3,
  FileText,
  Sigma,
  Star,
} from 'lucide-vue-next'
import type { KnowledgePoint, Question } from '@/types'
import { paperLabel } from '@/utils/paper'
import { stripLeadingEmoji } from '@/utils/choiceCheck'
import { useFeedback } from '@/composables/useFeedback'
import { useImageLightbox } from '@/composables/useImageLightbox'
import AppButton from '@/components/common/AppButton.vue'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'
import ImageLightbox from '@/components/common/ImageLightbox.vue'
import ImagePreviewCard from '@/components/common/ImagePreviewCard.vue'
import RelatedNotesStrip from '@/components/sparks/RelatedNotesStrip.vue'

const props = defineProps<{
  activeMode: 'kp' | 'questions'
  activeKpDetail: KnowledgePoint | null
  detailLoading: boolean
  selectedChapter: any | null
  selectedSubjectKey: string
  currentChapterKpsCount: number
  currentKpIndex: number
  chapterQuestions: Question[]
  expandedQuestionIds: Set<string>
  loadingQuestionDetail: string | null
  visibleOnMobile: boolean
  getQuestionRoute: (q: any) => any
  getQuestionAnswer: (q: Question) => string
  getQuestionAnalysis: (q: Question) => string
  getQuestionTrap: (q: Question) => string
  getQuestionDiagram: (q: Question) => string | null
  getQuestionAnswerImage: (q: Question) => string | null
}>()

const emit = defineEmits<{
  'navigate-kp': [step: number]
  'toggle-question-expand': [refId: string]
  'back-to-kp': []
}>()

const { toast } = useFeedback()
const lightbox = useImageLightbox()
const copiedFormula = ref(false)
const scrollContainerRef = ref<HTMLElement | null>(null)

const activeKpSourceMeta = computed<any>(() => (props.activeKpDetail as any)?.source_meta || null)
const isActiveKpReadonly = computed(() =>
  Boolean(
    (props.activeKpDetail as any)?.is_readonly ||
    activeKpSourceMeta.value?.kind === 'cartridge' ||
    String(props.activeKpDetail?.id || '').startsWith('crk-'),
  ),
)

function getQuestionRefId(q: any): string {
  return String(q?.ref_id ?? q?.id ?? '')
}

function copyFormulas(text?: string) {
  if (!text) return
  navigator.clipboard
    .writeText(text)
    .then(() => {
      copiedFormula.value = true
      toast.success('公式 LaTeX 已复制')
      setTimeout(() => {
        copiedFormula.value = false
      }, 2000)
    })
    .catch(() => {
      toast.error('复制失败，请手动选中复制')
    })
}

function scrollToTop() {
  if (scrollContainerRef.value) {
    scrollContainerRef.value.scrollTop = 0
  }
}

defineExpose({ scrollToTop })
</script>

<style scoped>
.kt-reading-prose :deep(.katex-display-wrapper) {
  max-width: 100%;
  overflow-x: auto;
  overflow-y: hidden;
  padding-bottom: 2px;
}
.kt-reading-prose :deep(.katex-display .katex) {
  font-size: 0.96em !important;
}
</style>
