<template>
  <transition name="spotlight">
    <div
      v-if="open"
      class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ink-primary/25 dark:bg-black/50 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="mcp-connect-title"
      @click.self="$emit('close')"
    >
      <div class="w-full max-w-2xl bg-surface-card dark:bg-dark-surface-card rounded-xl shadow-overlay-light dark:shadow-overlay-dark border border-border-strong dark:border-dark-border-strong overflow-hidden flex flex-col max-h-[88vh]">
        <!-- 顶部标题栏 -->
        <div class="px-5 py-4 border-b border-border-subtle dark:border-dark-border-subtle flex items-center justify-between gap-3">
          <div class="flex items-center gap-2.5 min-w-0">
            <span class="w-8 h-8 rounded-lg bg-surface-inset dark:bg-dark-surface-inset text-accent dark:text-accent-dark inline-flex items-center justify-center shrink-0">
              <Plug class="w-4 h-4" :stroke-width="1.6" aria-hidden="true" />
            </span>
            <div class="min-w-0">
              <h2 id="mcp-connect-title" class="font-serif text-lg font-medium text-ink-primary dark:text-dark-ink-primary leading-tight">
                AI MCP 接入
              </h2>
              <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary mt-0.5">
                将 ChatGPT、Gemini、Claude、Cherry Studio、Cursor、豆包等接入你的私有题库
              </p>
            </div>
          </div>
          <button
            type="button"
            class="w-8 h-8 rounded-lg text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset inline-flex items-center justify-center shrink-0 transition-colors"
            aria-label="关闭窗口"
            @click="$emit('close')"
          >
            <X class="w-4 h-4" :stroke-width="1.6" aria-hidden="true" />
          </button>
        </div>

        <!-- 内容区 -->
        <div class="flex-1 overflow-y-auto p-5 space-y-5 text-sm">
          <div v-if="loading" class="py-10 text-center text-xs text-ink-secondary dark:text-dark-ink-secondary">
            正在读取 MCP 接入状态...
          </div>

          <template v-else>
            <!-- 端点地址 -->
            <section class="space-y-2">
              <div class="text-xs font-medium text-ink-muted dark:text-dark-ink-muted">
                Streamable HTTP 端点地址
              </div>
              <div class="flex items-center gap-2 p-2.5 rounded-lg bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle">
                <code class="flex-1 min-w-0 font-mono text-xs text-ink-primary dark:text-dark-ink-primary truncate select-all">
                  {{ mcpUrl }}
                </code>
                <button
                  type="button"
                  class="h-7 px-2.5 rounded-md bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong text-xs font-medium text-ink-primary dark:text-dark-ink-primary hover:bg-surface-canvas dark:hover:bg-dark-surface-sidebar inline-flex items-center gap-1 shrink-0 transition-colors"
                  @click="copyText(mcpUrl, 'MCP 地址已复制')"
                >
                  <Check v-if="copiedKey === 'url'" class="w-3.5 h-3.5 text-status-mounted-text dark:text-dark-status-mounted-text" :stroke-width="1.8" />
                  <Copy v-else class="w-3.5 h-3.5" :stroke-width="1.6" />
                  <span>{{ copiedKey === 'url' ? '已复制' : '复制' }}</span>
                </button>
              </div>
            </section>

            <!-- OAuth 2.1 免配直连清单 -->
            <section class="space-y-2">
              <div class="flex items-center justify-between gap-2">
                <h3 class="text-xs font-medium text-ink-muted dark:text-dark-ink-muted">
                  方式一：OAuth 2.1 免配直连（直接填上方地址并用账号密码授权）
                </h3>
              </div>
              <div class="p-3.5 rounded-lg bg-surface-canvas dark:bg-dark-surface-sidebar border border-border-subtle dark:border-dark-border-subtle space-y-2 text-xs text-ink-secondary dark:text-dark-ink-secondary leading-relaxed">
                <p>
                  <strong class="text-ink-primary dark:text-dark-ink-primary font-medium">网页 / 官方 App：</strong>
                  ChatGPT、Gemini、Claude、Grok、Cursor、VS Code Web
                </p>
                <p>
                  <strong class="text-ink-primary dark:text-dark-ink-primary font-medium">桌面端 / AI IDE / CLI（本机回环或协议自动放行）：</strong>
                  Claude Code、Cherry Studio、Chatbox、Trae、Windsurf、Cline / Roo Code、Qwen Code CLI、Kimi Code CLI、腾讯 CodeBuddy
                </p>
              </div>
            </section>

            <!-- 个人专属 Bearer Token -->
            <section class="space-y-2.5">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <h3 class="text-xs font-medium text-ink-muted dark:text-dark-ink-muted">
                  方式二：个人专属 Bearer Token（国产云端 / 自定义 Header 推荐）
                </h3>
                <span
                  v-if="hasToken"
                  class="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-status-mounted-bg dark:bg-dark-status-mounted-bg text-status-mounted-text dark:text-dark-status-mounted-text text-xs font-medium"
                >
                  已启用
                </span>
                <span
                  v-else
                  class="inline-flex items-center px-2 py-0.5 rounded-md bg-surface-inset dark:bg-dark-surface-inset text-ink-muted dark:text-dark-ink-muted text-xs"
                >
                  未生成
                </span>
              </div>

              <div class="p-3.5 rounded-lg bg-surface-canvas dark:bg-dark-surface-sidebar border border-border-subtle dark:border-dark-border-subtle space-y-3">
                <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary leading-relaxed">
                  适用于<strong class="text-ink-primary dark:text-dark-ink-primary font-medium">豆包客户端 / 豆包工作、阿里百炼、腾讯元宝智能体平台、扣子 Coze</strong>等支持自定义 Header 的平台，以及手动配置 JSON。数据库仅存哈希，每人同时保留 1 把令牌，重置或撤销后秒级生效。
                </p>

                <!-- 刚生成的明文令牌（仅本次展示） -->
                <div
                  v-if="plainToken"
                  class="p-3 rounded-lg bg-surface-card dark:bg-dark-surface-card border border-accent/60 dark:border-accent-dark/60 space-y-2"
                >
                  <div class="flex items-center gap-1.5 text-xs font-medium text-accent dark:text-accent-dark">
                    <ShieldAlert class="w-3.5 h-3.5 shrink-0" :stroke-width="1.8" aria-hidden="true" />
                    <span>明文仅本次显示，关闭窗口后不可再次查看，请立即复制保存</span>
                  </div>
                  <div class="flex items-center gap-2">
                    <code class="flex-1 min-w-0 font-mono text-xs text-ink-primary dark:text-dark-ink-primary bg-surface-inset dark:bg-dark-surface-inset px-2.5 py-1.5 rounded-md break-all select-all">
                      {{ plainToken }}
                    </code>
                    <button
                      type="button"
                      class="h-8 px-2.5 rounded-md bg-ink-primary hover:bg-btn-primary-hover dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover text-surface-canvas dark:text-dark-surface-sidebar text-xs font-medium inline-flex items-center gap-1 shrink-0 transition-colors"
                      @click="copyText(plainToken, '令牌已复制', 'token')"
                    >
                      <Check v-if="copiedKey === 'token'" class="w-3.5 h-3.5" :stroke-width="1.8" />
                      <Copy v-else class="w-3.5 h-3.5" :stroke-width="1.6" />
                      <span>{{ copiedKey === 'token' ? '已复制' : '复制' }}</span>
                    </button>
                  </div>
                </div>

                <!-- 既有令牌元信息 -->
                <div
                  v-else-if="hasToken"
                  class="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-secondary dark:text-dark-ink-secondary"
                >
                  <span>当前前缀：<code class="font-mono text-ink-primary dark:text-dark-ink-primary">{{ tokenPrefix }}</code></span>
                  <span v-if="rotatedAt">最近生成：{{ formatTime(rotatedAt) }}</span>
                  <span v-if="lastUsedAt">最近使用：{{ formatTime(lastUsedAt) }}</span>
                  <span v-else>尚未调用</span>
                </div>

                <!-- 操作按钮 -->
                <div class="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    :disabled="busy"
                    class="h-8 px-3 rounded-lg bg-ink-primary hover:bg-btn-primary-hover dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover disabled:opacity-50 text-surface-canvas dark:text-dark-surface-sidebar text-xs font-medium inline-flex items-center gap-1.5 transition-colors"
                    @click="handleRotate"
                  >
                    <RefreshCw class="w-3.5 h-3.5" :class="busy ? 'animate-spin' : ''" :stroke-width="1.6" aria-hidden="true" />
                    <span>{{ hasToken ? '重置 Token' : '生成专属 Token' }}</span>
                  </button>

                  <button
                    v-if="hasToken"
                    type="button"
                    :disabled="busy"
                    class="h-8 px-3 rounded-lg border border-border-strong dark:border-dark-border-strong text-danger-text dark:text-dark-danger-text hover:bg-danger-bg dark:hover:bg-dark-danger-bg disabled:opacity-50 text-xs font-medium inline-flex items-center gap-1.5 transition-colors"
                    @click="handleRevoke"
                  >
                    <Trash2 class="w-3.5 h-3.5" :stroke-width="1.6" aria-hidden="true" />
                    <span>撤销 Token</span>
                  </button>
                </div>
              </div>
            </section>

            <!-- 快捷配置模板 -->
            <section class="space-y-2">
              <div class="flex items-center justify-between gap-2">
                <h3 class="text-xs font-medium text-ink-muted dark:text-dark-ink-muted">
                  快捷配置模板
                </h3>
                <button
                  type="button"
                  class="text-xs font-medium text-accent dark:text-accent-dark hover:underline inline-flex items-center gap-1"
                  @click="copyText(activeSnippet, '配置模板已复制', 'snippet')"
                >
                  <Check v-if="copiedKey === 'snippet'" class="w-3.5 h-3.5" :stroke-width="1.8" />
                  <Copy v-else class="w-3.5 h-3.5" :stroke-width="1.6" />
                  <span>{{ copiedKey === 'snippet' ? '已复制' : '复制模板' }}</span>
                </button>
              </div>

              <div class="flex flex-wrap gap-1.5">
                <button
                  v-for="tab in tabs"
                  :key="tab.id"
                  type="button"
                  class="h-7 px-2.5 rounded-md text-xs font-medium transition-colors"
                  :class="
                    activeTab === tab.id
                      ? 'bg-surface-inset dark:bg-dark-surface-inset text-ink-primary dark:text-dark-ink-primary'
                      : 'text-ink-secondary dark:text-dark-ink-secondary hover:bg-surface-inset/60 dark:hover:bg-dark-surface-inset/60'
                  "
                  @click="activeTab = tab.id"
                >
                  {{ tab.label }}
                </button>
              </div>

              <pre class="p-3.5 rounded-lg bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle font-mono text-xs text-ink-primary dark:text-dark-ink-primary overflow-x-auto leading-relaxed select-all">{{ activeSnippet }}</pre>

              <p class="text-xs text-ink-muted dark:text-dark-ink-muted">
                提示：使用 DeepSeek / 通义千问 / Kimi / 智谱 API 的同学，推荐使用 <strong class="font-medium text-ink-secondary dark:text-dark-ink-secondary">Cherry Studio</strong> 或 <strong class="font-medium text-ink-secondary dark:text-dark-ink-secondary">Chatbox</strong> 挂载上述远程 MCP 地址。复习讲义直接让 AI 读取题库后按需生成。
              </p>
            </section>
          </template>
        </div>
      </div>
    </div>
  </transition>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Check, Copy, Plug, RefreshCw, ShieldAlert, Trash2, X } from 'lucide-vue-next'
import { api } from '@/api/client'
import { useFeedback } from '@/composables/useFeedback'

const props = defineProps<{
  open: boolean
}>()

defineEmits<{
  (e: 'close'): void
}>()

const { confirmDialog, toast } = useFeedback()

const loading = ref(false)
const busy = ref(false)
const mcpUrl = ref('http://127.0.0.1:48084/mcp')
const hasToken = ref(false)
const tokenPrefix = ref('')
const rotatedAt = ref<string | null>(null)
const lastUsedAt = ref<string | null>(null)
const plainToken = ref('')
const copiedKey = ref('')
const activeTab = ref<'cherry' | 'cursor' | 'claude' | 'header'>('cherry')

const tabs = [
  { id: 'cherry' as const, label: 'Cherry Studio / 通用 HTTP' },
  { id: 'cursor' as const, label: 'Cursor' },
  { id: 'claude' as const, label: 'Claude Code' },
  { id: 'header' as const, label: '豆包 / 阿里百炼 Header' },
]

const tokenPlaceholder = computed(() => plainToken.value || '<YOUR_MCP_TOKEN>')

const activeSnippet = computed(() => {
  const url = mcpUrl.value
  const tok = tokenPlaceholder.value
  if (activeTab.value === 'cherry') {
    return JSON.stringify(
      {
        mcpServers: {
          spritedeck: {
            type: 'streamableHttp',
            url,
            headers: {
              Authorization: `Bearer ${tok}`,
            },
          },
        },
      },
      null,
      2,
    )
  }
  if (activeTab.value === 'cursor') {
    return JSON.stringify(
      {
        mcpServers: {
          spritedeck: {
            url,
            headers: {
              Authorization: `Bearer ${tok}`,
            },
          },
        },
      },
      null,
      2,
    )
  }
  if (activeTab.value === 'claude') {
    return `claude mcp add --transport http spritedeck "${url}" \\\n  --header "Authorization: Bearer ${tok}"`
  }
  return `传输方式: Streamable HTTP\n服务地址: ${url}\n请求头名: Authorization\n请求头值: Bearer ${tok}`
})

function formatTime(iso: string): string {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}

async function copyText(text: string, message: string, key = 'url') {
  try {
    await navigator.clipboard.writeText(text)
    copiedKey.value = key
    toast.success(message)
    window.setTimeout(() => {
      if (copiedKey.value === key) copiedKey.value = ''
    }, 1800)
  } catch {
    toast.error('复制失败，请手动选中复制')
  }
}

async function loadStatus() {
  loading.value = true
  plainToken.value = ''
  try {
    const res = await api.getMcpTokenStatus()
    mcpUrl.value = res.mcp_url
    hasToken.value = res.has_token
    tokenPrefix.value = res.token_prefix || ''
    rotatedAt.value = res.rotated_at
    lastUsedAt.value = res.last_used_at
  } catch (err: any) {
    toast.error(err?.response?.data?.detail || '读取 MCP 接入状态失败')
  } finally {
    loading.value = false
  }
}

async function handleRotate() {
  if (hasToken.value) {
    const ok = await confirmDialog({
      title: '重置个人 MCP Token？',
      message: '重置后旧令牌会立刻失效，已填写旧令牌的客户端（如豆包 / Cherry Studio / Cursor）需要更新为新令牌。',
      confirmText: '确认重置',
      cancelText: '取消',
      danger: true,
    })
    if (!ok) return
  }
  busy.value = true
  try {
    const res = await api.rotateMcpToken()
    mcpUrl.value = res.mcp_url
    hasToken.value = res.has_token
    tokenPrefix.value = res.token_prefix || ''
    rotatedAt.value = res.rotated_at
    lastUsedAt.value = res.last_used_at
    plainToken.value = res.token
    toast.success('已生成新令牌，请立即复制保存')
  } catch (err: any) {
    toast.error(err?.response?.data?.detail || '生成 MCP Token 失败')
  } finally {
    busy.value = false
  }
}

async function handleRevoke() {
  const ok = await confirmDialog({
    title: '撤销个人 MCP Token？',
    message: '撤销后使用该令牌的所有客户端将立刻无法连接，OAuth 授权不受影响。',
    confirmText: '确认撤销',
    cancelText: '取消',
    danger: true,
  })
  if (!ok) return
  busy.value = true
  try {
    const res = await api.revokeMcpToken()
    hasToken.value = res.has_token
    tokenPrefix.value = res.token_prefix || ''
    rotatedAt.value = res.rotated_at
    lastUsedAt.value = res.last_used_at
    plainToken.value = ''
    toast.success('已撤销个人 MCP Token')
  } catch (err: any) {
    toast.error(err?.response?.data?.detail || '撤销 MCP Token 失败')
  } finally {
    busy.value = false
  }
}

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      void loadStatus()
    } else {
      plainToken.value = ''
    }
  },
)
</script>
