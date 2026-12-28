<template>
  <aside
    v-if="hasSelection"
    aria-label="卡带详情与操作面板"
    class="fixed inset-y-0 right-0 z-40 w-full max-w-[360px] min-h-0 bg-surface-card dark:bg-dark-surface-card border-l border-border-subtle dark:border-dark-border-subtle flex flex-col shrink-0 shadow-overlay-light dark:shadow-overlay-dark lg:static lg:z-auto lg:w-[348px] lg:self-start lg:mt-7 lg:mb-6 lg:mr-10 lg:max-h-[calc(100%-3.25rem)] lg:rounded-xl lg:border lg:shadow-none lg:overflow-hidden"
  >
    <!-- 头部 -->
    <div class="px-5 py-4 border-b border-border-subtle dark:border-dark-border-subtle flex items-start justify-between gap-3 shrink-0">
      <div class="flex items-start gap-3 min-w-0">
        <div
          class="w-9 h-9 rounded-lg flex items-center justify-center shrink-0 border border-border-subtle dark:border-dark-border-subtle bg-surface-inset dark:bg-dark-surface-inset text-accent dark:text-accent-dark"
          aria-hidden="true"
        >
          <component :is="subjectIconComponent" class="w-[18px] h-[18px]" :stroke-width="1.5" />
        </div>
        <div class="min-w-0">
          <h2 class="font-serif text-base font-medium text-ink-primary dark:text-dark-ink-primary leading-snug">
            {{ headerTitle }}
          </h2>
          <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary mt-0.5 font-mono tabular-nums truncate">
            {{ headerSubtitle }}
          </p>
          <div
            v-if="mode === 'slots' && slotItem && slotItem.origin_type === 'IMPORTED'"
            class="flex flex-wrap items-center gap-1.5 mt-1.5 text-xs"
          >
            <span class="px-1.5 py-0.5 rounded bg-accent-subtle dark:bg-accent-dark-subtle text-accent dark:text-accent-dark font-medium leading-none">
              离线导入
            </span>
            <span
              v-if="slotItem.origin_author_label"
              class="text-ink-secondary dark:text-dark-ink-secondary truncate max-w-[180px]"
            >
              {{ slotItem.origin_author_label }}
            </span>
          </div>
        </div>
      </div>

      <button
        type="button"
        @click="$emit('close')"
        class="w-8 h-8 rounded-md text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset inline-flex items-center justify-center shrink-0 transition-colors"
        aria-label="关闭详情面板"
      >
        <X class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
      </button>
    </div>

    <!-- 主内容区（可滚动） -->
    <div class="flex-1 min-h-0 overflow-y-auto divide-y divide-border-subtle dark:divide-dark-border-subtle">
      <!-- 1. 主操作区（每屏严格仅 1 个实心暖炭主按钮，紧凑并排） -->
      <section class="p-4 space-y-2.5">
        <!-- Slots 模式 -->
        <template v-if="mode === 'slots' && slotItem">
          <div v-if="slotItem.is_mounted && isFocused" class="space-y-2">
            <button
              type="button"
              :disabled="busy"
              @click="$emit('focus', slotItem)"
              class="w-full h-8 rounded-lg bg-ink-primary hover:bg-btn-primary-hover dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover text-surface-canvas dark:text-dark-surface-sidebar text-xs font-medium transition-colors disabled:opacity-50"
            >
              继续聚焦刷题
            </button>
            <button
              type="button"
              :disabled="busy"
              @click="$emit('clear-focus')"
              class="w-full h-8 rounded-lg bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary transition-colors disabled:opacity-50"
            >
              退出聚焦（恢复全部）
            </button>
          </div>
          <button
            v-else-if="slotItem.is_mounted"
            type="button"
            :disabled="busy"
            @click="$emit('focus', slotItem)"
            class="w-full h-8 rounded-lg bg-ink-primary hover:bg-btn-primary-hover dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover text-surface-canvas dark:text-dark-surface-sidebar text-xs font-medium transition-colors disabled:opacity-50"
          >
            聚焦刷题
          </button>
          <button
            v-else
            type="button"
            :disabled="busy"
            @click="$emit('toggle-mount', slotItem)"
            class="w-full h-8 rounded-lg bg-ink-primary hover:bg-btn-primary-hover dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover text-surface-canvas dark:text-dark-surface-sidebar text-xs font-medium transition-colors disabled:opacity-50"
          >
            重新插入
          </button>

          <div class="flex items-center justify-between gap-2 pt-1">
            <span class="text-xs text-ink-secondary dark:text-dark-ink-secondary">热插拔槽位状态</span>
            <div class="flex items-center gap-2.5">
              <span
                class="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border"
                :class="
                  slotItem.is_mounted
                    ? 'bg-status-mounted-bg dark:bg-dark-status-mounted-bg text-status-mounted-text dark:text-dark-status-mounted-text border-status-mounted-border dark:border-dark-status-mounted-border'
                    : 'bg-status-unmounted-bg dark:bg-dark-status-unmounted-bg text-status-unmounted-text dark:text-dark-status-unmounted-text border-status-unmounted-border dark:border-dark-status-unmounted-border'
                "
              >
                {{ slotItem.is_mounted ? '已挂载' : '已拔出' }}
              </span>
              <button
                type="button"
                role="switch"
                :aria-checked="slotItem.is_mounted"
                :aria-label="`${slotItem.is_mounted ? '拔出' : '挂载'} ${slotItem.title}`"
                :disabled="busy"
                @click="$emit('toggle-mount', slotItem)"
                class="relative inline-flex h-5 w-9 shrink-0 items-center rounded-full transition-colors duration-150 cursor-pointer disabled:opacity-50"
                :class="slotItem.is_mounted ? 'bg-accent dark:bg-accent-dark' : 'bg-border-strong dark:bg-dark-border-strong'"
              >
                <span
                  class="inline-block h-3.5 w-3.5 transform rounded-full bg-white transition-transform duration-150"
                  :class="slotItem.is_mounted ? 'translate-x-4.5' : 'translate-x-1'"
                />
              </button>
            </div>
          </div>

          <div
            v-if="slotItem.has_update && slotItem.latest_version"
            class="flex items-center justify-between gap-2 px-3 py-2 rounded-md bg-status-draft-bg dark:bg-dark-status-draft-bg border border-status-draft-border dark:border-dark-status-draft-border"
          >
            <div class="min-w-0">
              <div class="text-xs font-mono font-semibold text-status-draft-text dark:text-dark-status-draft-text">
                v{{ slotItem.installed_version }} → v{{ slotItem.latest_version }}
              </div>
              <div v-if="slotItem.latest_changelog" class="text-xs text-ink-secondary dark:text-dark-ink-secondary truncate">
                {{ slotItem.latest_changelog }}
              </div>
            </div>
            <button
              type="button"
              :disabled="busy"
              @click="$emit('upgrade', slotItem)"
              class="h-8 px-3 rounded-md bg-surface-card dark:bg-dark-surface-card border border-status-draft-border dark:border-dark-status-draft-border text-xs font-medium text-status-draft-text dark:text-dark-status-draft-text shrink-0"
            >
              升级
            </button>
          </div>
        </template>

        <!-- Catalog 模式 -->
        <template v-else-if="mode === 'catalog' && cartridgeItem">
          <div class="flex items-center gap-2">
            <button
              v-if="cartridgeItem.is_installed && cartridgeItem.is_mounted"
              type="button"
              :disabled="busy"
              @click="$emit('focus-catalog', cartridgeItem)"
              class="flex-1 h-8 rounded-lg bg-ink-primary hover:bg-btn-primary-hover dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover text-surface-canvas dark:text-dark-surface-sidebar text-xs font-medium transition-colors disabled:opacity-50"
            >
              聚焦刷题
            </button>
            <button
              v-else
              type="button"
              :disabled="busy"
              @click="$emit('install', cartridgeItem)"
              class="flex-1 h-8 rounded-lg bg-ink-primary hover:bg-btn-primary-hover dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover text-surface-canvas dark:text-dark-surface-sidebar text-xs font-medium transition-colors disabled:opacity-50"
            >
              {{ busy ? '插卡中...' : (cartridgeItem.is_installed ? '重新插入卡槽' : '一键插卡安装') }}
            </button>

            <button
              type="button"
              @click="$emit('preview-full', cartridgeItem.id)"
              class="h-8 px-3 rounded-lg shrink-0 bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary transition-colors"
            >
              预览目录
            </button>
          </div>
        </template>

        <!-- Authored 模式 -->
        <template v-else-if="mode === 'authored' && cartridgeItem">
          <div class="grid grid-cols-2 gap-2">
            <button
              type="button"
              :disabled="busy"
              @click="$emit('publish', cartridgeItem)"
              class="h-8 rounded-lg bg-ink-primary hover:bg-btn-primary-hover dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover text-surface-canvas dark:text-dark-surface-sidebar text-xs font-medium transition-colors disabled:opacity-50"
            >
              {{ cartridgeItem.latest_version ? '发布新版' : '首次发布' }}
            </button>
            <button
              type="button"
              @click="$emit('edit', cartridgeItem)"
              class="h-8 rounded-lg bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary transition-colors"
            >
              编辑配方
            </button>
          </div>
          <button
            v-if="canExportAuthored"
            type="button"
            :disabled="busy"
            @click="$emit('export-archive', { id: cartridgeItem.id, title: cartridgeItem.title })"
            class="w-full h-8 rounded-lg bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary inline-flex items-center justify-center gap-1.5 transition-colors disabled:opacity-50"
          >
            <Download class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
            <span>导出 .spritedeck</span>
          </button>
        </template>
      </section>

      <!-- 2. Authored 可见性与复刻设置 -->
      <section v-if="mode === 'authored' && cartridgeItem && !singleUserMode" class="px-5 py-4 space-y-3.5">
        <div class="space-y-2">
          <div class="text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary">可见性与复刻设置</div>
          <div
            role="radiogroup"
            aria-label="卡带可见性"
            class="grid grid-cols-3 gap-1 p-1 rounded-lg bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle"
          >
            <button
              v-for="opt in VISIBILITY_OPTIONS"
              :key="opt.value"
              type="button"
              role="radio"
              :aria-checked="cartridgeItem.visibility === opt.value"
              @click="$emit('update-visibility', cartridgeItem, opt.value)"
              class="h-8 rounded-md text-xs font-medium transition-colors"
              :class="
                cartridgeItem.visibility === opt.value
                  ? 'bg-surface-card dark:bg-dark-surface-card text-ink-primary dark:text-dark-ink-primary border border-border-subtle dark:border-dark-border-subtle font-semibold'
                  : 'text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary'
              "
            >
              {{ opt.label }}
            </button>
          </div>
        </div>

        <div class="flex items-center justify-between gap-2">
          <span class="text-xs text-ink-primary dark:text-dark-ink-primary">允许他人复刻</span>
          <button
            type="button"
            role="switch"
            :aria-checked="cartridgeItem.allow_fork"
            aria-label="允许他人复刻"
            @click="$emit('update-allow-fork', cartridgeItem, !cartridgeItem.allow_fork)"
            class="relative inline-flex h-5 w-9 shrink-0 items-center rounded-full transition-colors duration-150 cursor-pointer"
            :class="cartridgeItem.allow_fork ? 'bg-accent dark:bg-accent-dark' : 'bg-border-strong dark:bg-dark-border-strong'"
          >
            <span
              class="inline-block h-3.5 w-3.5 transform rounded-full bg-white transition-transform duration-150"
              :class="cartridgeItem.allow_fork ? 'translate-x-4.5' : 'translate-x-1'"
            />
          </button>
        </div>
      </section>

      <!-- 3. 内容概览（Flat 键值分割线，无嵌套卡片） -->
      <section v-if="mode !== 'authored'" class="px-5 py-4 space-y-2.5">
        <div class="text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary">内容概览</div>
        <dl class="divide-y divide-border-subtle dark:divide-dark-border-subtle text-xs">
          <div class="py-2 flex items-center justify-between gap-2">
            <dt class="text-ink-secondary dark:text-dark-ink-secondary">试卷数量</dt>
            <dd class="font-mono tabular-nums font-medium text-ink-primary dark:text-dark-ink-primary">
              {{ activeStats.papers_count ?? 0 }} 份
            </dd>
          </div>
          <div v-if="(activeStats.knowledge_points_count ?? 0) > 0" class="py-2 flex items-center justify-between gap-2">
            <dt class="text-ink-secondary dark:text-dark-ink-secondary">覆盖考点</dt>
            <dd class="font-mono tabular-nums font-medium text-ink-primary dark:text-dark-ink-primary">
              {{ activeStats.knowledge_points_count }} 个
            </dd>
          </div>
          <div class="py-2 flex items-center justify-between gap-2">
            <dt class="text-ink-secondary dark:text-dark-ink-secondary">题库总题量</dt>
            <dd class="font-mono tabular-nums font-medium text-ink-primary dark:text-dark-ink-primary">
              {{ activeStats.questions_count ?? 0 }} 题
            </dd>
          </div>
          <div v-if="(activeStats.notes_count ?? 0) > 0" class="py-2 flex items-center justify-between gap-2">
            <dt class="text-ink-secondary dark:text-dark-ink-secondary">学科笔记</dt>
            <dd class="font-mono tabular-nums font-medium text-ink-primary dark:text-dark-ink-primary">
              {{ activeStats.notes_count }} 篇
            </dd>
          </div>
          <div v-if="(activeStats.mindmaps_count ?? 0) > 0" class="py-2 flex items-center justify-between gap-2">
            <dt class="text-ink-secondary dark:text-dark-ink-secondary">思维导图</dt>
            <dd class="font-mono tabular-nums font-medium text-ink-primary dark:text-dark-ink-primary">
              {{ activeStats.mindmaps_count }} 张
            </dd>
          </div>
          <div v-if="mode === 'catalog' && cartridgeItem" class="py-2 flex items-center justify-between gap-2">
            <dt class="text-ink-secondary dark:text-dark-ink-secondary">当前插卡人数</dt>
            <dd class="font-mono tabular-nums font-medium text-ink-primary dark:text-dark-ink-primary">
              {{ cartridgeItem.install_count ?? 0 }} 人
            </dd>
          </div>
          <div v-else class="py-2 flex items-center justify-between gap-2">
            <dt class="text-ink-secondary dark:text-dark-ink-secondary">当前版本</dt>
            <dd class="font-mono tabular-nums font-medium text-ink-primary dark:text-dark-ink-primary">
              {{ currentVersionText }}
            </dd>
          </div>
        </dl>
      </section>

      <!-- 4. Catalog 精简目录预览 -->
      <section v-if="mode === 'catalog' && cartridgeItem" class="px-5 py-4 space-y-2.5">
        <div class="flex items-center justify-between">
          <span class="text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary">精简目录预览</span>
          <span v-if="detailLoading" class="text-xs text-ink-muted dark:text-dark-ink-muted">读取中...</span>
        </div>

        <ul v-if="previewLines.length > 0" class="divide-y divide-border-subtle dark:divide-dark-border-subtle text-xs">
          <li
            v-for="row in previewLines"
            :key="row.key"
            class="py-2 flex items-center justify-between gap-2"
          >
            <span class="text-ink-primary dark:text-dark-ink-primary truncate">{{ row.label }}</span>
            <span class="font-mono tabular-nums text-ink-secondary dark:text-dark-ink-secondary shrink-0">{{ row.meta }}</span>
          </li>
        </ul>
        <p v-else-if="!detailLoading" class="text-xs text-ink-muted dark:text-dark-ink-muted py-1">
          暂未读取到目录条目，可点击「预览完整目录」查看详情。
        </p>
      </section>

      <!-- 5. 分享口令管理与快捷动作（Slots / Authored） -->
      <section v-if="mode === 'slots' && slotItem" class="px-5 py-4 space-y-3">
        <div v-if="!singleUserMode" class="flex items-center justify-between text-xs">
          <span class="font-semibold text-ink-secondary dark:text-dark-ink-secondary">可见性与分享</span>
          <span class="text-ink-primary dark:text-dark-ink-primary font-medium">{{ visibilitySummary }}</span>
        </div>

        <div v-if="!singleUserMode && activeShareCode" class="flex items-center gap-2">
          <code class="h-8 flex-1 px-2.5 rounded-md bg-surface-canvas dark:bg-dark-surface-inset border border-border-strong dark:border-dark-border-strong font-mono tabular-nums text-xs text-ink-primary dark:text-dark-ink-primary flex items-center select-all truncate">
            {{ activeShareCode.code }}
          </code>
          <button
            type="button"
            @click="copyCode(activeShareCode.code)"
            class="h-8 px-3 rounded-md bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary shrink-0"
          >
            复制
          </button>
        </div>

        <div class="pt-0.5" :class="(singleUserMode || slotItem.origin_type === 'IMPORTED') ? 'space-y-2' : 'grid grid-cols-2 gap-2'">
          <button
            type="button"
            @click="$emit('preview-full', slotItem.cartridge_id)"
            class="h-8 w-full rounded-md bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary"
          >
            {{ slotItem.allow_fork ? '目录与复刻' : '预览目录' }}
          </button>
          <button
            v-if="!singleUserMode && slotItem.origin_type !== 'IMPORTED'"
            type="button"
            @click="$emit('open-share-by-id', slotItem.cartridge_id)"
            class="h-8 w-full rounded-md bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary"
          >
            口令管理
          </button>
        </div>

        <button
          v-if="canExportSlot"
          type="button"
          :disabled="busy"
          @click="$emit('export-archive', { id: slotItem.cartridge_id, title: slotItem.title, releaseId: slotItem.installed_release_id })"
          class="w-full h-8 rounded-md bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary inline-flex items-center justify-center gap-1.5 transition-colors disabled:opacity-50"
        >
          <Download class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
          <span>导出 .spritedeck</span>
        </button>
      </section>

      <section v-if="mode === 'authored' && cartridgeItem && !singleUserMode" class="px-5 py-4 space-y-3">
        <div class="flex items-center justify-between text-xs">
          <span class="font-semibold text-ink-secondary dark:text-dark-ink-secondary">分享口令管理</span>
          <button
            type="button"
            @click="$emit('open-share', cartridgeItem)"
            class="text-xs font-medium text-accent dark:text-accent-dark hover:underline"
          >
            更多口令
          </button>
        </div>

        <div v-if="activeShareCode" class="space-y-2">
          <code class="h-8 w-full px-2.5 rounded-md bg-surface-canvas dark:bg-dark-surface-inset border border-border-strong dark:border-dark-border-strong font-mono tabular-nums text-xs text-ink-primary dark:text-dark-ink-primary flex items-center select-all truncate">
            {{ activeShareCode.code }}
          </code>
          <div class="grid grid-cols-3 gap-2">
            <button
              type="button"
              @click="copyCode(activeShareCode.code)"
              class="h-8 rounded-md bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary"
            >
              复制
            </button>
            <button
              type="button"
              :disabled="codeBusy"
              @click="regenerateShareCode"
              class="h-8 rounded-md bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary disabled:opacity-50"
            >
              重新生成
            </button>
            <button
              type="button"
              :disabled="codeBusy"
              @click="revokeActiveShareCode"
              class="h-8 rounded-md bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong hover:text-danger-text dark:hover:text-dark-danger-text hover:bg-danger-bg dark:hover:bg-dark-danger-bg text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary transition-colors disabled:opacity-50"
            >
              撤销
            </button>
          </div>
        </div>
        <div v-else class="space-y-2">
          <p class="text-xs text-ink-muted dark:text-dark-ink-muted">
            {{ codeLoading ? '正在加载口令...' : '当前暂无有效分享口令' }}
          </p>
          <button
            type="button"
            :disabled="codeBusy || !cartridgeItem.latest_version"
            @click="regenerateShareCode"
            class="h-8 px-3 rounded-md bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary disabled:opacity-50"
          >
            {{ cartridgeItem.latest_version ? '生成分享口令' : '请先发布版本' }}
          </button>
        </div>
      </section>
    </div>

    <!-- 底部危险操作区 / 摘要底栏 -->
    <div class="px-4 py-3 border-t border-border-subtle dark:border-dark-border-subtle shrink-0">
      <button
        v-if="mode === 'slots' && slotItem"
        type="button"
        @click="$emit('uninstall', slotItem)"
        class="h-8 w-full rounded-md text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-danger-text dark:hover:text-dark-danger-text hover:bg-danger-bg dark:hover:bg-dark-danger-bg inline-flex items-center justify-center gap-1.5 transition-colors"
      >
        <Trash2 class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
        <span>卸载此卡带</span>
      </button>

      <button
        v-else-if="mode === 'authored' && cartridgeItem && !cartridgeItem.is_archived"
        type="button"
        @click="$emit('delete-cartridge', cartridgeItem)"
        class="h-8 w-full rounded-md text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-danger-text dark:hover:text-dark-danger-text hover:bg-danger-bg dark:hover:bg-dark-danger-bg inline-flex items-center justify-center gap-1.5 transition-colors"
      >
        <Trash2 class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
        <span>归档或删除卡带</span>
      </button>

      <div
        v-else-if="mode === 'catalog' && cartridgeItem"
        class="h-8 flex items-center justify-between text-xs text-ink-secondary dark:text-dark-ink-secondary"
      >
        <span>{{ cartridgeItem.allow_fork ? '公开广场 · 允许复刻' : '公开广场 · 仅限浏览安装' }}</span>
        <span class="font-mono tabular-nums">v{{ cartridgeItem.latest_version || '0.0.0' }}</span>
      </div>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  BookOpen,
  Cpu,
  Download,
  FlaskConical,
  Landmark,
  Layers,
  Sigma,
  Trash2,
  X,
} from 'lucide-vue-next'
import { api } from '@/api/client'
import { useFeedback } from '@/composables/useFeedback'
import {
  normalizeSubjectLabel,
  resolveSubjectIconKind,
} from '@/utils/cartridgeDisplay'
import type {
  CartridgeInstallSlot,
  CartridgeItem,
  CartridgePreviewDetail,
  CartridgeShareCode,
  CartridgeStats,
  CartridgeVisibility,
} from '@/types'

const props = defineProps<{
  mode: 'slots' | 'catalog' | 'authored'
  slotItem?: CartridgeInstallSlot | null
  cartridgeItem?: CartridgeItem | null
  busy?: boolean
  isFocused?: boolean
  singleUserMode?: boolean
}>()

defineEmits<{
  close: []
  focus: [slot: CartridgeInstallSlot]
  'clear-focus': []
  'focus-catalog': [item: CartridgeItem]
  'toggle-mount': [slot: CartridgeInstallSlot]
  upgrade: [slot: CartridgeInstallSlot]
  uninstall: [slot: CartridgeInstallSlot]
  install: [item: CartridgeItem]
  'preview-full': [id: number]
  edit: [item: CartridgeItem]
  publish: [item: CartridgeItem]
  'open-share': [item: CartridgeItem]
  'open-share-by-id': [cartridgeId: number]
  'update-visibility': [item: CartridgeItem, visibility: CartridgeVisibility]
  'update-allow-fork': [item: CartridgeItem, allowFork: boolean]
  'delete-cartridge': [item: CartridgeItem]
  'export-archive': [payload: { id: number; title: string; releaseId?: number | null }]
}>()

const { toast } = useFeedback()

const VISIBILITY_OPTIONS: Array<{ value: CartridgeVisibility; label: string }> = [
  { value: 'PRIVATE', label: '仅自己' },
  { value: 'UNLISTED', label: '口令可见' },
  { value: 'PUBLIC', label: '公开广场' },
]

const detail = ref<CartridgePreviewDetail | null>(null)
const detailLoading = ref(false)
const shareCodes = ref<CartridgeShareCode[]>([])
const codeLoading = ref(false)
const codeBusy = ref(false)
let fetchSeq = 0

const hasSelection = computed(() => {
  if (props.mode === 'slots') return !!props.slotItem
  return !!props.cartridgeItem
})

const activeId = computed<number | null>(() => {
  if (props.mode === 'slots') return props.slotItem?.cartridge_id ?? null
  return props.cartridgeItem?.id ?? null
})

const headerTitle = computed(() => {
  if (props.mode === 'slots') return props.slotItem?.title || ''
  return props.cartridgeItem?.title || ''
})

const headerSubtitle = computed(() => {
  if (props.mode === 'slots' && props.slotItem) {
    const subj = normalizeSubjectLabel(props.slotItem.subject_name, props.slotItem.subject_tag)
    return `v${props.slotItem.installed_version || '0.0.0'}${subj ? ` · ${subj}` : ''}`
  }
  if (props.mode === 'catalog' && props.cartridgeItem) {
    const subj = normalizeSubjectLabel(props.cartridgeItem.subject_name, props.cartridgeItem.subject_tag)
    const parts = [
      `v${props.cartridgeItem.latest_version || '0.0.0'}`,
      props.cartridgeItem.author_username ? `作者 ${props.cartridgeItem.author_username}` : '',
      subj,
    ].filter(Boolean)
    return parts.join(' · ')
  }
  if (props.mode === 'authored' && props.cartridgeItem) {
    if (!props.cartridgeItem.latest_version) return '未发版 · 草稿'
    return props.cartridgeItem.needs_publish
      ? `v${props.cartridgeItem.latest_version} · 有未发布改动`
      : `v${props.cartridgeItem.latest_version}`
  }
  return ''
})

const subjectIconComponent = computed(() => {
  const tag = props.mode === 'slots' ? props.slotItem?.subject_tag : props.cartridgeItem?.subject_tag
  const name = props.mode === 'slots' ? props.slotItem?.subject_name : props.cartridgeItem?.subject_name
  const kind = resolveSubjectIconKind(tag, name, headerTitle.value)
  switch (kind) {
    case 'math': return Sigma
    case 'chem': return FlaskConical
    case 'english': return BookOpen
    case 'cs': return Cpu
    case 'politics': return Landmark
    default: return Layers
  }
})

const activeStats = computed<CartridgeStats>(() => {
  if (detail.value?.stats && Object.keys(detail.value.stats).length > 0) return detail.value.stats
  if (props.mode === 'slots') return props.slotItem?.stats || {}
  return props.cartridgeItem?.stats || {}
})

const currentVersionText = computed(() => {
  if (props.mode === 'slots') return `v${props.slotItem?.installed_version || '0.0.0'}`
  return props.cartridgeItem?.latest_version ? `v${props.cartridgeItem.latest_version}` : '未发版'
})

const visibilitySummary = computed(() => {
  const item = props.mode === 'slots' ? props.slotItem : props.cartridgeItem
  if (!item) return ''
  const vis = item.visibility === 'PUBLIC' ? '公开广场' : item.visibility === 'UNLISTED' ? '口令可见' : '仅自己'
  return `${vis} · ${item.allow_fork ? '允许复刻' : '不可复刻'}`
})

const canExportSlot = computed(() => {
  if (props.mode !== 'slots' || !props.slotItem) return false
  return Boolean(props.slotItem.can_export || detail.value?.can_export)
})

const canExportAuthored = computed(() => {
  if (props.mode !== 'authored' || !props.cartridgeItem) return false
  return Boolean(props.cartridgeItem.can_export || props.cartridgeItem.latest_version)
})

const activeShareCode = computed<CartridgeShareCode | null>(() => {
  return shareCodes.value.find(c => c.is_active) || null
})

const previewLines = computed(() => {
  const prev = detail.value?.preview
  if (!prev) return []
  const lines: Array<{ key: string; label: string; meta: string }> = []
  for (const p of (prev.papers || []).slice(0, 5)) {
    lines.push({
      key: `p-${p.id}`,
      label: `${p.category_name} ${p.sequence}`.trim(),
      meta: `${p.question_count} 题`,
    })
  }
  if (lines.length < 5) {
    for (const n of (prev.notes || []).slice(0, 5 - lines.length)) {
      lines.push({ key: `n-${n.id}`, label: n.title, meta: '笔记' })
    }
  }
  if (lines.length < 5) {
    for (const m of (prev.mindmaps || []).slice(0, 5 - lines.length)) {
      lines.push({ key: `m-${m.id}`, label: m.title, meta: '导图' })
    }
  }
  return lines
})

async function loadDrawerData(id: number | null, mode: 'slots' | 'catalog' | 'authored') {
  const seq = ++fetchSeq
  detail.value = null
  shareCodes.value = []
  if (!id) return

  detailLoading.value = true
  try {
    const res = await api.getCartridgeDetail(id)
    if (seq !== fetchSeq) return
    detail.value = res.cartridge
  } catch {
    // 忽略详情降级失败，仍保留基础元数据展示
  } finally {
    if (seq === fetchSeq) detailLoading.value = false
  }

  const isImported =
    props.slotItem?.origin_type === 'IMPORTED' || detail.value?.origin_type === 'IMPORTED'
  const canLoadCodes =
    !props.singleUserMode &&
    (mode === 'authored' || (mode === 'slots' && detail.value?.is_owner && !isImported))
  if (canLoadCodes) {
    codeLoading.value = true
    try {
      const codeRes = await api.getShareCodes(id)
      if (seq !== fetchSeq) return
      shareCodes.value = codeRes.share_codes || []
    } catch {
      if (seq === fetchSeq) shareCodes.value = []
    } finally {
      if (seq === fetchSeq) codeLoading.value = false
    }
  }
}

watch(
  () => [activeId.value, props.mode] as const,
  ([id, mode]) => {
    void loadDrawerData(id, mode)
  },
  { immediate: true }
)

async function copyCode(code: string) {
  try {
    await navigator.clipboard.writeText(code)
    toast.success(`已复制口令 ${code}`)
  } catch {
    toast.error('复制失败，请手动选中复制')
  }
}

async function regenerateShareCode() {
  if (!activeId.value) return
  codeBusy.value = true
  try {
    const res = await api.createShareCode(activeId.value, { label: '抽屉快捷生成' })
    shareCodes.value = [res.share_code, ...shareCodes.value]
    toast.success(`已生成口令 ${res.share_code.code}`)
  } catch (err: any) {
    toast.error(err?.response?.data?.error || '生成口令失败')
  } finally {
    codeBusy.value = false
  }
}

async function revokeActiveShareCode() {
  const target = activeShareCode.value
  if (!target) return
  codeBusy.value = true
  try {
    await api.revokeShareCode(target.id)
    shareCodes.value = shareCodes.value.map(c =>
      c.id === target.id ? { ...c, is_revoked: true, is_active: false } : c
    )
    toast.success('已撤销该口令')
  } catch (err: any) {
    toast.error(err?.response?.data?.error || '撤销失败')
  } finally {
    codeBusy.value = false
  }
}
</script>
