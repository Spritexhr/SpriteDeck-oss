<template>
  <div class="max-w-7xl mx-auto space-y-6">
    <!-- 顶部标题与新建操作栏 (Apple Unified Page Header) -->
    <div class="flex flex-col md:flex-row md:items-center justify-between gap-4">
      <div>
        <h1 class="text-2xl font-bold text-apple-gray-900 tracking-tight font-display">
          学科笔记库
        </h1>
        <p class="text-xs sm:text-sm text-apple-gray-500 mt-1">
          随时记录考研解题奇招、避坑心法与深度顿悟，联动实战错题例证
        </p>
      </div>

      <div class="flex items-center gap-2">
        <button
          @click="startCreate"
          class="apple-btn-primary self-start md:self-auto shrink-0"
        >
          <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 4v16m8-8H4" />
          </svg>
          <span>记笔记</span>
        </button>
      </div>
    </div>

    <!-- 顶部学科横向分类与搜索栏 (Apple 毛玻璃卡片) -->
    <GlassCard padding="none" class="p-2 sm:p-2.5 flex flex-col md:flex-row md:items-center justify-between gap-3">
      <!-- 学科切换分段器 -->
      <div class="apple-segmented-container overflow-x-auto no-scrollbar select-none">
        <button
          @click="selectSubject('')"
          class="apple-segmented-btn shrink-0"
          :class="filters.subject === '' ? 'apple-segmented-btn-active' : ''"
        >
          <span>全部学科</span>
          <span class="apple-segmented-badge">{{ allSparks.length }}</span>
        </button>
        <button
          v-for="s in subjectsWithCount"
          :key="s.id"
          @click="selectSubject(String(s.id))"
          class="apple-segmented-btn shrink-0"
          :class="filters.subject === String(s.id) ? 'apple-segmented-btn-active' : ''"
        >
          <span>{{ s.name }}</span>
          <span class="apple-segmented-badge">{{ s.count }}</span>
        </button>
      </div>

      <!-- 搜索框 (Apple 胶囊输入) -->
      <div class="relative w-full md:w-72 shrink-0 pr-1">
        <input
          v-model="filters.search"
          @input="handleSearch"
          type="text"
          placeholder="搜索笔记标题、内容、公式..."
          class="apple-input apple-input-search w-full"
        />
        <svg class="w-3.5 h-3.5 text-apple-gray-400 absolute left-3 top-2.5 pointer-events-none" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
        </svg>
        <button
          v-if="filters.search"
          @click="clearSearch"
          class="absolute right-2.5 top-2 text-apple-gray-400 hover:text-apple-gray-600 p-0.5 spring-press"
          title="清空"
        >
          <svg class="w-3.5 h-3.5" viewBox="0 0 20 20" fill="currentColor">
            <path fill-rule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clip-rule="evenodd" />
          </svg>
        </button>
      </div>
    </GlassCard>

    <!-- 核心双栏阅读器工作台 -->
    <div class="grid grid-cols-1 lg:grid-cols-12 gap-5 min-h-[750px] items-start">
      <!-- 左侧：大纲目录流 (lg:col-span-4 或 5) -->
      <div
        class="lg:col-span-4 xl:col-span-4 flex flex-col space-y-3"
        :class="isMobileDetailOpen ? 'hidden lg:flex' : 'flex'"
      >
        <GlassCard padding="none" class="p-1.5 shrink-0">
          <!-- 形式切换药丸控制器 (全部 / 文章 / Tip) (Apple Segmented Control) -->
          <div class="apple-segmented-container w-full flex items-center justify-between select-none">
            <button
              @click="setNoteType('')"
              class="apple-segmented-btn flex-1 justify-center"
              :class="filters.note_type === '' ? 'apple-segmented-btn-active' : ''"
            >
              <span>全部</span>
              <span class="apple-segmented-badge">{{ filteredNotesTotal }}</span>
            </button>
            <button
              @click="setNoteType('ARTICLE')"
              class="apple-segmented-btn flex-1 justify-center"
              :class="filters.note_type === 'ARTICLE' ? 'apple-segmented-btn-active' : ''"
            >
              <span>📄 文章</span>
              <span class="apple-segmented-badge">{{ articleCount }}</span>
            </button>
            <button
              @click="setNoteType('TIP')"
              class="apple-segmented-btn flex-1 justify-center"
              :class="filters.note_type === 'TIP' ? 'apple-segmented-btn-active' : ''"
            >
              <span>💡 Tip</span>
              <span class="apple-segmented-badge">{{ tipCount }}</span>
            </button>
          </div>
        </GlassCard>

        <!-- 极简大纲列表容器 -->
        <div class="space-y-1.5 max-h-[calc(100vh-250px)] overflow-y-auto pr-1">
          <div v-if="loading" class="space-y-2">
            <div v-for="i in 5" :key="i" class="h-16 rounded-xl glass-card animate-pulse"></div>
          </div>

          <div
            v-else-if="filteredNotes.length === 0"
            class="p-10 text-center rounded-2xl glass-card flex flex-col items-center justify-center space-y-2 text-apple-gray-400"
          >
            <svg class="w-8 h-8 opacity-40" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
            </svg>
            <p class="text-xs">未找到符合条件的笔记</p>
          </div>

          <div
            v-for="note in filteredNotes"
            :key="note.id"
            @click="selectNote(note)"
            class="p-3 rounded-2xl transition-all cursor-pointer select-none group border text-left"
            :class="[
              activeNoteId === note.id && !isEditing
                ? 'bg-white border-apple-blue/40 shadow-apple-card ring-1 ring-apple-blue/20'
                : 'bg-white/60 hover:bg-white border-black/[0.04] hover:border-black/[0.08]'
            ]"
          >
            <!-- 第一行：形式图标与标题 -->
            <div class="flex items-start gap-2">
              <span class="shrink-0 text-sm mt-0.5">
                {{ note.note_type === 'TIP' ? '💡' : '📄' }}
              </span>
              <div class="min-w-0 flex-1">
                <h4
                  class="text-xs sm:text-sm font-bold tracking-tight line-clamp-2 leading-snug group-hover:text-apple-blue transition-colors"
                  :class="activeNoteId === note.id ? 'text-apple-gray-900' : 'text-apple-gray-800'"
                >
                  {{ note.title }}
                </h4>
              </div>
            </div>

            <!-- 第二行：标签、绑定错题与更新日期 -->
            <div class="flex items-center justify-between text-[11px] text-apple-gray-500 mt-2 pl-6">
              <div class="flex items-center gap-1.5">
                <span v-if="note.subject" class="font-medium text-apple-gray-600 truncate max-w-[90px]">
                  {{ note.subject.name }}
                </span>
                <span
                  v-if="note.related_mistakes?.length"
                  class="px-1.5 py-0.5 rounded-md bg-emerald-50 text-emerald-700 font-semibold text-[10px] border border-emerald-200/50 flex items-center gap-0.5"
                >
                  📌 {{ note.related_mistakes.length }} 例题
                </span>
              </div>
              <span class="font-mono text-[10px] opacity-70">{{ formatShortDate(note.updated_at || note.created_at) }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 右侧：沉浸式阅读与就地编辑主区域 (lg:col-span-8 或 7) -->
      <div class="lg:col-span-8 xl:col-span-8">
        <!-- 移动端返回列表顶栏 -->
        <div v-if="isMobileDetailOpen" class="lg:hidden flex items-center gap-2 mb-3">
          <button
            @click="isMobileDetailOpen = false"
            class="px-3 py-1.5 rounded-xl bg-black/[0.05] text-xs font-semibold text-apple-gray-700 flex items-center gap-1"
          >
            ← 返回列表
          </button>
        </div>

        <!-- 1. 编辑状态 (就地编辑 / 新建) -->
        <GlassCard v-if="isEditing" padding="lg" class="space-y-5">
          <div class="flex items-center justify-between pb-3 border-b border-black/[0.05]">
            <h3 class="text-base font-bold text-apple-gray-900 tracking-tight flex items-center gap-2">
              <span class="w-2.5 h-2.5 rounded-full" :class="editingForm.note_type === 'TIP' ? 'bg-amber-500' : 'bg-apple-blue'"></span>
              {{ editingForm.id ? '编辑学科笔记' : '记录新笔记' }}
            </h3>
            <div class="flex items-center gap-2">
              <button
                @click="cancelEdit"
                class="apple-btn-secondary apple-btn-sm"
              >
                取消
              </button>
              <button
                @click="saveNote"
                :disabled="saving"
                class="apple-btn-primary apple-btn-sm"
              >
                {{ saving ? '保存中...' : '确认保存' }}
              </button>
            </div>
          </div>

          <!-- 表单第一行：标题、学科、形式 -->
          <div class="grid grid-cols-1 sm:grid-cols-12 gap-3.5">
            <div class="sm:col-span-6">
              <label class="block text-xs font-semibold text-apple-gray-800 mb-1">笔记标题 *</label>
              <input
                v-model="editingForm.title"
                type="text"
                placeholder="如: 做选择题切忌无中生有 / 转置矩阵考研核心性质"
                class="apple-input text-xs sm:text-sm"
              />
            </div>

            <div class="sm:col-span-3">
              <label class="block text-xs font-semibold text-apple-gray-800 mb-1">所属学科 *</label>
              <select
                v-model="editingForm.subject_id"
                class="apple-select text-xs sm:text-sm w-full"
              >
                <option v-for="s in subjectsList" :key="s.id" :value="s.id">
                  {{ s.name }}
                </option>
              </select>
            </div>

            <div class="sm:col-span-3">
              <label class="block text-xs font-semibold text-apple-gray-800 mb-1">笔记形式</label>
              <div class="flex items-center gap-1 p-0.5 rounded-xl bg-black/[0.04] h-9.5">
                <button
                  type="button"
                  @click="editingForm.note_type = 'ARTICLE'"
                  class="flex-1 h-full rounded-lg text-xs font-semibold transition-all"
                  :class="editingForm.note_type === 'ARTICLE' ? 'bg-white text-apple-blue shadow-2xs' : 'text-apple-gray-600'"
                >
                  📄 专题文章
                </button>
                <button
                  type="button"
                  @click="editingForm.note_type = 'TIP'"
                  class="flex-1 h-full rounded-lg text-xs font-semibold transition-all"
                  :class="editingForm.note_type === 'TIP' ? 'bg-white text-amber-600 shadow-2xs' : 'text-apple-gray-600'"
                >
                  💡 快速Tip
                </button>
              </div>
            </div>
          </div>

          <!-- 绑定错题 ID 输入与实时预览 -->
          <div class="p-3.5 rounded-2xl bg-black/[0.02] border border-black/[0.05] space-y-2.5">
            <div class="flex items-center justify-between">
              <label class="text-xs font-bold text-apple-gray-900 flex items-center gap-1.5">
                <span>📌 关联错题例子 (输入错题 ID)</span>
                <span class="text-apple-gray-400 font-normal">支持多个，用逗号或空格隔开</span>
              </label>
              <span v-if="linkedMistakesPreview.length" class="text-xs text-emerald-600 font-medium">
                已检测到 {{ linkedMistakesPreview.length }} 道关联例题
              </span>
            </div>

            <input
              v-model="editingForm.mistake_ids_str"
              @input="onMistakeIdsInput"
              type="text"
              placeholder="例如: 12, 19, 34"
              class="w-full h-9 px-3 rounded-xl bg-white border border-black/[0.08] text-xs sm:text-sm font-mono text-apple-gray-900 placeholder:text-apple-gray-400 focus:outline-none focus:border-apple-blue transition-colors shadow-2xs"
            />

            <!-- 实时解析出的错题小卡片 -->
            <div v-if="linkedMistakesPreview.length" class="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1">
              <div
                v-for="m in linkedMistakesPreview"
                :key="m.id"
                class="p-2.5 rounded-xl bg-white border border-black/[0.06] shadow-2xs flex items-start gap-2.5"
              >
                <div class="w-10 h-10 rounded-lg bg-black/[0.04] overflow-hidden shrink-0 flex items-center justify-center">
                  <img v-if="m.image" :src="m.image" class="w-full h-full object-cover" />
                  <span v-else class="text-[10px] text-apple-gray-400 font-mono">#{{ m.id }}</span>
                </div>
                <div class="min-w-0 flex-1">
                  <div class="flex items-center justify-between">
                    <span class="text-[11px] font-bold text-apple-gray-900 font-mono">错题 #{{ m.id }}</span>
                    <span class="text-[10px] text-amber-600 font-medium">{{ m.error_reason_type_display }}</span>
                  </div>
                  <p class="text-[11px] text-apple-gray-600 truncate mt-0.5">{{ m.preview }}</p>
                </div>
              </div>
            </div>
          </div>

          <!-- 正文编辑 -->
          <div class="space-y-1.5">
            <div class="flex items-center justify-between">
              <label class="text-xs font-semibold text-apple-gray-800">
                笔记正文 (支持 Markdown / LaTeX 公式排版) *
              </label>
              <div class="flex items-center gap-2 text-xs text-apple-gray-500">
                <span>公式语法: <code class="font-mono bg-black/[0.04] px-1 rounded">$...$</code></span>
              </div>
            </div>
            <textarea
              v-model="editingForm.content"
              :rows="editingForm.note_type === 'TIP' ? 5 : 16"
              placeholder="在此输入做题笔记、避坑心法、核心定理推导..."
              class="w-full p-4 rounded-2xl bg-black/[0.02] border border-black/[0.06] text-sm font-mono text-apple-gray-900 focus:outline-none focus:bg-white focus:border-apple-blue/50 focus:ring-2 focus:ring-apple-blue/15 transition-all leading-relaxed"
            ></textarea>
          </div>
        </GlassCard>

        <!-- 2. 阅读状态 (沉浸式阅读与例题对照) -->
        <GlassCard v-else-if="currentNote" padding="lg" class="space-y-6">
          <!-- 顶部工具栏与元数据 -->
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-black/[0.06]">
            <div class="flex flex-wrap items-center gap-2">
              <span
                class="px-2.5 py-1 rounded-full text-xs font-bold flex items-center gap-1"
                :class="currentNote.note_type === 'TIP' ? 'bg-amber-100 text-amber-800 border border-amber-200' : 'bg-blue-100 text-blue-800 border border-blue-200'"
              >
                {{ currentNote.note_type === 'TIP' ? '💡 快速小贴士' : '📄 专题文章' }}
              </span>

              <span v-if="currentNote.subject" class="text-xs font-semibold text-apple-gray-800 px-2 py-0.5 rounded-md bg-black/[0.04]">
                {{ currentNote.subject.name }}
              </span>

              <span v-if="currentNote.chapter" class="text-xs text-apple-gray-500">
                / {{ currentNote.chapter.name }}
              </span>
            </div>

            <!-- 操作按钮组 -->
            <div class="flex items-center gap-2">
              <button
                @click="startEdit(currentNote)"
                class="px-3 py-1.5 rounded-full border border-black/[0.08] hover:bg-white text-apple-gray-700 text-xs font-semibold transition-all shadow-2xs spring-press flex items-center gap-1"
              >
                <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                </svg>
                <span>编辑</span>
              </button>

              <button
                @click="copyContent"
                class="px-3 py-1.5 rounded-full border border-black/[0.08] hover:bg-white text-apple-gray-700 text-xs font-semibold transition-all shadow-2xs spring-press flex items-center gap-1"
              >
                <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 5H6a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2v-1M8 5a2 2 0 002 2h2a2 2 0 002-2M8 5a2 2 0 012-2h2a2 2 0 012 2m0 0h2a2 2 0 012 2v3m2 4H10m0 0l3-3m-3 3l3 3" />
                </svg>
                <span>{{ copied ? '已复制' : '复制' }}</span>
              </button>

              <a
                :href="getAdminUrl(`/admin/sparks/subjectspark/${currentNote.id}/change/`)"
                target="_blank"
                class="px-3 py-1.5 rounded-full border border-black/[0.08] hover:bg-white text-apple-gray-600 text-xs font-medium transition-all shadow-2xs"
                title="在后台中查看"
              >
                后台 ↗
              </a>

              <button
                @click="confirmDelete(currentNote)"
                class="px-2.5 py-1.5 rounded-full text-red-500 hover:bg-red-50 text-xs transition-colors"
                title="删除笔记"
              >
                <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                </svg>
              </button>
            </div>
          </div>

          <!-- 笔记大标题与时间 -->
          <div>
            <h1 class="text-xl sm:text-2xl font-bold text-apple-gray-900 tracking-tight leading-snug font-display">
              {{ currentNote.title }}
            </h1>
            <div class="flex items-center gap-3 text-xs text-apple-gray-400 mt-2 font-medium">
              <span>更新于 {{ currentNote.updated_at || currentNote.created_at }}</span>
              <span v-if="currentNote.related_mistakes?.length" class="text-emerald-600">
                • 关联了 {{ currentNote.related_mistakes.length }} 道实战错题
              </span>
            </div>
          </div>

          <!-- 笔记正文：Tip 模式 vs 文章模式 -->
          <!-- 1. Tip 便签高亮条 -->
          <div
            v-if="currentNote.note_type === 'TIP'"
            class="p-5 sm:p-6 rounded-2xl bg-amber-500/[0.06] border border-amber-500/20 border-l-4 border-l-amber-500 space-y-3"
          >
            <div class="text-xs font-bold text-amber-800 flex items-center gap-1.5">
              <span>💡 考场避坑心法 / 核心备忘便签</span>
            </div>
            <FormulaRenderer
              v-if="currentNote.content"
              :content="currentNote.content"
              class="text-base sm:text-lg text-apple-gray-900 leading-relaxed font-medium"
            />
          </div>

          <!-- 2. 文章长文沉浸流 -->
          <div
            v-else
            class="p-5 sm:p-7 rounded-2xl bg-black/[0.015] border border-black/[0.04] text-apple-gray-900 space-y-4"
          >
            <FormulaRenderer
              v-if="currentNote.content"
              :content="currentNote.content"
              class="text-sm sm:text-base text-apple-gray-900 leading-relaxed font-normal article-content"
            />
          </div>

          <!-- 笔记配图 / 手绘草图 (若有) -->
          <div v-if="currentNote.image" class="space-y-2 pt-2">
            <h4 class="text-xs font-bold text-apple-gray-800 tracking-tight flex items-center gap-1">
              <span>🖼️ 笔记手绘图解 / 附件</span>
            </h4>
            <div class="rounded-2xl border border-black/[0.06] overflow-hidden bg-white p-2">
              <a :href="currentNote.image" target="_blank" title="在新标签页查看大图">
                <img :src="currentNote.image" class="max-h-80 mx-auto object-contain rounded-xl hover:opacity-95 transition-opacity" />
              </a>
            </div>
          </div>

          <!-- 文末：📌 绑定的实战错题例题卡片 (核心联动) -->
          <div class="pt-4 border-t border-black/[0.06] space-y-3">
            <div class="flex items-center justify-between">
              <h3 class="text-sm font-bold text-apple-gray-900 tracking-tight flex items-center gap-1.5">
                <span>📌 实战错题例证</span>
                <span class="text-xs text-apple-gray-500 font-normal">
                  ({{ currentNote.related_mistakes?.length || 0 }} 道题目)
                </span>
              </h3>
              <button
                @click="startEdit(currentNote)"
                class="text-xs text-apple-blue hover:text-apple-blue-hover font-semibold spring-press"
              >
                + 绑定更多例子
              </button>
            </div>

            <!-- 错题卡片列表 -->
            <div v-if="currentNote.related_mistakes?.length" class="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div
                v-for="m in currentNote.related_mistakes"
                :key="m.id"
                class="p-3.5 rounded-2xl bg-white border border-black/[0.06] shadow-apple-sm space-y-2 flex flex-col justify-between hover:border-apple-blue/40 transition-colors group"
              >
                <div class="space-y-1.5">
                  <div class="flex items-center justify-between">
                    <span class="text-xs font-bold text-apple-gray-900 font-mono">
                      错题 #{{ m.id }}
                    </span>
                    <span class="text-[11px] px-2 py-0.5 rounded-full bg-amber-50 text-amber-700 font-semibold border border-amber-200/60">
                      {{ m.error_reason_type_display }}
                    </span>
                  </div>

                  <p class="text-xs text-apple-gray-700 line-clamp-3 leading-relaxed">
                    {{ m.preview }}
                  </p>

                  <div v-if="m.image" class="pt-1">
                    <img :src="m.image" class="h-20 rounded-lg object-contain bg-black/[0.02] border border-black/[0.05]" />
                  </div>
                </div>

                <div class="flex items-center justify-between pt-2 border-t border-black/[0.04] text-[11px] text-apple-gray-500">
                  <span class="truncate max-w-[120px]">{{ m.source_name }}</span>
                  <router-link
                    :to="'/mistakes/' + m.id"
                    class="text-apple-blue hover:text-apple-blue-hover font-semibold flex items-center gap-0.5"
                  >
                    <span>复盘错题</span>
                    <span>→</span>
                  </router-link>
                </div>
              </div>
            </div>

            <!-- 无绑定错题时的空态 -->
            <div v-else class="p-6 text-center rounded-2xl bg-black/[0.015] border border-dashed border-black/[0.08] text-xs text-apple-gray-400">
              本篇笔记暂未绑定错题例子。点击上方“编辑”输入错题 ID 即可绑定经典错题作为实战案例！
            </div>
          </div>
        </GlassCard>

        <!-- 3. 无选中笔记的空态 -->
        <GlassCard v-else padding="lg" class="p-16 text-center space-y-3 flex flex-col items-center justify-center">
          <div class="w-12 h-12 rounded-2xl bg-black/[0.04] flex items-center justify-center text-apple-gray-400">
            <svg class="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
            </svg>
          </div>
          <h3 class="text-base font-bold text-apple-gray-900 tracking-tight">请在左侧选择一篇笔记阅读</h3>
          <p class="text-xs text-apple-gray-500">或点击上方“记笔记”创建新考点笔记</p>
          <button
            @click="startCreate"
            class="apple-btn-primary apple-btn-sm mt-2"
          >
            + 记录一条新笔记
          </button>
        </GlassCard>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, getAdminUrl } from '@/api/client'
import type { SubjectSpark, NoteRelatedMistake } from '@/types'
import { useSparksStore } from '@/stores/sparks'
import GlassCard from '@/components/common/GlassCard.vue'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'
import { useFeedback } from '@/composables/useFeedback'

const route = useRoute()
const router = useRouter()
const store = useSparksStore()
const { toast, confirmDialog } = useFeedback()

const loading = ref(true)
const saving = ref(false)
const copied = ref(false)
const isEditing = ref(false)
const isMobileDetailOpen = ref(false)

const allSparks = ref<SubjectSpark[]>([])
const subjectsList = ref<Array<{ id: number; name: string }>>([])

const filters = store.filters
const activeNoteId = ref<number | null>(store.selectedNoteId)

// 编辑表单状态
const editingForm = ref({
  id: undefined as number | undefined,
  title: '',
  note_type: 'ARTICLE' as 'ARTICLE' | 'TIP',
  subject_id: undefined as number | undefined,
  content: '',
  mistake_ids_str: '',
})

const linkedMistakesPreview = ref<NoteRelatedMistake[]>([])
let searchDebounceTimer: any = null

// 计算带有笔记计数的学科列表
const subjectsWithCount = computed(() => {
  return subjectsList.value.map(s => {
    const count = allSparks.value.filter(note => note.subject?.id === s.id).length
    return { ...s, count }
  }).filter(s => s.count > 0)
})

// 根据学科、类型与关键词过滤后的笔记列表
const filteredNotes = computed(() => {
  return allSparks.value.filter(note => {
    if (filters.subject && String(note.subject?.id) !== filters.subject) {
      return false
    }
    if (filters.note_type && note.note_type !== filters.note_type) {
      return false
    }
    if (filters.search && filters.search.trim()) {
      const q = filters.search.trim().toLowerCase()
      const titleMatch = (note.title || '').toLowerCase().includes(q)
      const contentMatch = (note.content || '').toLowerCase().includes(q)
      if (!titleMatch && !contentMatch) return false
    }
    return true
  })
})

const filteredNotesTotal = computed(() => {
  return allSparks.value.filter(note => {
    if (filters.subject && String(note.subject?.id) !== filters.subject) return false
    if (filters.search && filters.search.trim()) {
      const q = filters.search.trim().toLowerCase()
      return (note.title || '').toLowerCase().includes(q) || (note.content || '').toLowerCase().includes(q)
    }
    return true
  }).length
})

const articleCount = computed(() => {
  return allSparks.value.filter(note => {
    if (filters.subject && String(note.subject?.id) !== filters.subject) return false
    return note.note_type === 'ARTICLE'
  }).length
})

const tipCount = computed(() => {
  return allSparks.value.filter(note => {
    if (filters.subject && String(note.subject?.id) !== filters.subject) return false
    return note.note_type === 'TIP'
  }).length
})

// 当前选中的笔记对象
const currentNote = computed(() => {
  if (!activeNoteId.value) return null
  return allSparks.value.find(n => n.id === activeNoteId.value) || null
})

function formatShortDate(dateStr?: string): string {
  if (!dateStr) return ''
  const parts = dateStr.split(' ')[0].split('-')
  if (parts.length >= 3) {
    return `${parts[1]}-${parts[2]}`
  }
  return dateStr
}

function selectSubject(subjectId: string) {
  filters.subject = subjectId
  syncUrl()
  // 若当前选中的笔记不在该学科中，自动选中该学科下的第一篇
  const matched = filteredNotes.value
  if (matched.length > 0 && (!currentNote.value || (subjectId && String(currentNote.value.subject?.id) !== subjectId))) {
    activeNoteId.value = matched[0].id
    store.setSelectedNoteId(matched[0].id)
  }
}

function setNoteType(type: string) {
  filters.note_type = type
  syncUrl()
  const matched = filteredNotes.value
  if (matched.length > 0 && (!currentNote.value || (type && currentNote.value.note_type !== type))) {
    activeNoteId.value = matched[0].id
    store.setSelectedNoteId(matched[0].id)
  }
}

function handleSearch() {
  syncUrl()
}

function clearSearch() {
  filters.search = ''
  syncUrl()
}

function selectNote(note: SubjectSpark) {
  activeNoteId.value = note.id
  store.setSelectedNoteId(note.id)
  isEditing.value = false
  isMobileDetailOpen.value = true
  syncUrl()
}

function syncUrl() {
  const query: Record<string, string> = {}
  if (filters.subject) query.subject = filters.subject
  if (filters.note_type) query.note_type = filters.note_type
  if (filters.search) query.search = filters.search
  if (activeNoteId.value) query.spark_id = String(activeNoteId.value)
  router.replace({ query }).catch(() => {})
}

function startCreate() {
  editingForm.value = {
    id: undefined,
    title: '',
    note_type: (filters.note_type === 'TIP' ? 'TIP' : 'ARTICLE') as 'ARTICLE' | 'TIP',
    subject_id: filters.subject ? Number(filters.subject) : (subjectsList.value[0]?.id || undefined),
    content: '',
    mistake_ids_str: '',
  }
  linkedMistakesPreview.value = []
  isEditing.value = true
  isMobileDetailOpen.value = true
}

function startEdit(note: SubjectSpark) {
  editingForm.value = {
    id: note.id,
    title: note.title,
    note_type: note.note_type || 'ARTICLE',
    subject_id: note.subject?.id,
    content: note.content || '',
    mistake_ids_str: Array.isArray(note.mistake_ids) ? note.mistake_ids.join(', ') : (note.mistake_ids || ''),
  }
  linkedMistakesPreview.value = (note.related_mistakes as any) || []
  isEditing.value = true
  isMobileDetailOpen.value = true
}

function cancelEdit() {
  isEditing.value = false
}

// 输入错题 ID 时实时防抖拉取预览
function onMistakeIdsInput() {
  clearTimeout(searchDebounceTimer)
  searchDebounceTimer = setTimeout(async () => {
    const raw = editingForm.value.mistake_ids_str.trim()
    if (!raw) {
      linkedMistakesPreview.value = []
      return
    }
    try {
      const res = await api.getMistakeBrief(raw)
      linkedMistakesPreview.value = (res.results as any) || []
    } catch (e) {
      // 忽略
    }
  }, 400)
}

async function saveNote() {
  if (!editingForm.value.title.trim()) {
    toast.warning('请输入笔记标题')
    return
  }
  if (!editingForm.value.subject_id) {
    toast.warning('请选择所属学科')
    return
  }
  if (!editingForm.value.content.trim()) {
    toast.warning('请输入笔记内容')
    return
  }

  try {
    saving.value = true
    const payload = {
      id: editingForm.value.id,
      title: editingForm.value.title.trim(),
      note_type: editingForm.value.note_type,
      subject_id: editingForm.value.subject_id,
      content: editingForm.value.content,
      mistake_ids: editingForm.value.mistake_ids_str,
    }

    const res = await api.saveSpark(payload)
    if (res.success && res.spark) {
      await fetchNotes(false)
      activeNoteId.value = res.spark.id
      store.setSelectedNoteId(res.spark.id)
      isEditing.value = false
      syncUrl()
      toast.success('笔记已保存')
    }
  } catch (e: any) {
    toast.error('保存失败: ' + (e.response?.data?.error || e.message || '请重试'))
  } finally {
    saving.value = false
  }
}

async function confirmDelete(note: SubjectSpark) {
  const confirmed = await confirmDialog({
    title: `删除笔记《${note.title}》？`,
    message: '删除后该笔记将无法在当前列表中恢复，请确认操作。',
    confirmText: '确认删除',
    cancelText: '取消',
    danger: true,
  })
  if (!confirmed) {
    return
  }
  try {
    await api.deleteSpark(note.id)
    await fetchNotes(false)
    if (filteredNotes.value.length > 0) {
      activeNoteId.value = filteredNotes.value[0].id
      store.setSelectedNoteId(filteredNotes.value[0].id)
    } else {
      activeNoteId.value = null
      store.setSelectedNoteId(null)
    }
    syncUrl()
    toast.success('已删除笔记')
  } catch (e) {
    toast.error('删除失败，请重试')
  }
}

async function copyContent() {
  if (!currentNote.value?.content) return
  try {
    await navigator.clipboard.writeText(currentNote.value.content)
    copied.value = true
    setTimeout(() => { copied.value = false }, 2000)
  } catch (e) {
    // 忽略
  }
}

async function fetchNotes(setInitialSelect = true) {
  try {
    loading.value = true
    const res = await api.getSparks()
    allSparks.value = res.results || []
    store.setSparksData(allSparks.value)

    if (setInitialSelect && allSparks.value.length > 0) {
      // 检查 URL 中是否有指定 spark_id
      const targetId = route.query.spark_id ? Number(route.query.spark_id) : null
      if (targetId && allSparks.value.some(n => n.id === targetId)) {
        activeNoteId.value = targetId
        store.setSelectedNoteId(targetId)
        isMobileDetailOpen.value = true
      } else if (!activeNoteId.value || !allSparks.value.some(n => n.id === activeNoteId.value)) {
        activeNoteId.value = allSparks.value[0].id
        store.setSelectedNoteId(allSparks.value[0].id)
      }
    }
  } catch (e) {
    console.error('Failed to load notes:', e)
  } finally {
    loading.value = false
  }
}

async function fetchMeta() {
  try {
    const meta = await api.getMeta()
    subjectsList.value = meta.subjects || []
  } catch (e) {
    console.error('Failed to load metadata:', e)
  }
}

onMounted(async () => {
  // 从 URL 还原筛选条件
  if (route.query.subject) filters.subject = String(route.query.subject)
  if (route.query.note_type) filters.note_type = String(route.query.note_type)
  if (route.query.search) filters.search = String(route.query.search)

  await Promise.all([fetchMeta(), fetchNotes()])
  syncUrl()
})

watch(() => route.query.spark_id, (newId) => {
  if (newId) {
    const idNum = Number(newId)
    if (allSparks.value.some(n => n.id === idNum)) {
      activeNoteId.value = idNum
      store.setSelectedNoteId(idNum)
      isEditing.value = false
      isMobileDetailOpen.value = true
    }
  }
})
</script>

<style scoped>
.no-scrollbar::-webkit-scrollbar {
  display: none;
}
.no-scrollbar {
  -ms-overflow-style: none;
  scrollbar-width: none;
}
.article-content :deep(h1),
.article-content :deep(h2),
.article-content :deep(h3) {
  font-weight: 700;
  margin-top: 1.25em;
  margin-bottom: 0.5em;
  color: #111827;
  letter-spacing: -0.02em;
}
.article-content :deep(p) {
  margin-bottom: 0.85em;
  line-height: 1.75;
}
.article-content :deep(ul),
.article-content :deep(ol) {
  margin-left: 1.25em;
  margin-bottom: 0.85em;
}
.article-content :deep(li) {
  margin-bottom: 0.25em;
}
</style>
