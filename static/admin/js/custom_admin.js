/**
 * 轻灵题库 SpriteDeck Admin - 统一前端增强引擎 (custom_admin.js)
 * 
 * 核心模块：
 * 1. MathJax 3 LaTeX 渲染引擎 (本地优先 + CDN 自动降级容灾，支持 $...$ 与 $$...$$)
 * 2. 表单字段 LaTeX / Markdown / JSON 实时排版与所见即所得双向预览系统 (Live Preview)
 * 3. 动态折叠展开 (Collapse) / 标签页 (Tab) / 内联行 (Inline) 公式防塌陷联动
 * 4. Select2 / Autocomplete 自动宽度自适应与防塌陷引擎
 * 5. 全局 Ctrl+S / Cmd+S 快速保存表单
 * 6. FilterHorizontal 多对多穿梭框交互与图标增强
 */

// =============================================================================
// 1. MathJax 3 LaTeX 公式渲染引擎配置与加载
// =============================================================================
window.MathJax = {
    tex: {
        inlineMath: [['$', '$'], ['\\(', '\\)']],
        displayMath: [['$$', '$$'], ['\\[', '\\]']],
        processEscapes: true,
        processEnvironments: true,
        tags: 'ams'
    },
    chtml: {
        fontURL: '/static/admin/js/vendor/mathjax/output/chtml/fonts/woff-v2'
    },
    options: {
        skipHtmlTags: ['script', 'noscript', 'style', 'textarea', 'pre', 'code', 'nav', 'header', 'button', 'input', 'select', 'option'],
        ignoreHtmlClass: 'tex2jax_ignore|navbar|breadcrumb|content-header|sidebar|main-sidebar|btn|badge|select2',
        processHtmlClass: 'tex2jax_process'
    },
    startup: {
        pageReady: () => {
            return MathJax.startup.defaultPageReady().then(() => {
                console.log('✅ MathJax 3 数学公式渲染引擎已就绪 (本地/CDN 智能双模)');
                if (typeof window.initAllLatexLivePreviews === 'function') {
                    window.initAllLatexLivePreviews();
                }
            }).catch((err) => {
                console.warn('⚠️ MathJax 初始排版提示:', err);
            });
        }
    }
};

// 智能加载 MathJax：优先本地，失败自动切换至公共 CDN（登录页无需公式引擎，跳过以加速首屏）
(function loadMathJax() {
    if (window.location.pathname.replace(/\/+$/, '') === '/admin/login') {
        return;
    }
    const localSrc = '/static/admin/js/vendor/mathjax/tex-mml-chtml.js';
    const cdnSrc = 'https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js';
    
    const script = document.createElement('script');
    script.id = 'MathJax-script';
    script.async = true;
    script.src = localSrc;
    
    script.onerror = function() {
        console.warn('⚠️ 本地 MathJax 资源加载失败，切换至公共 CDN 镜像:', cdnSrc);
        const fallbackScript = document.createElement('script');
        fallbackScript.id = 'MathJax-script-cdn';
        fallbackScript.async = true;
        fallbackScript.src = cdnSrc;
        document.head.appendChild(fallbackScript);
    };
    
    document.head.appendChild(script);
})();

// 全局安全的 LaTeX 局部排版调度器（Promise 排队与缓存清理，防止并发冲突）
let mathjaxPromiseChain = Promise.resolve();
window.renderLatexInElement = function(element) {
    if (!window.MathJax || !window.MathJax.typesetPromise) {
        return Promise.resolve();
    }
    // 安全守卫：未传入具体目标节点时，坚决不盲目重排整个 document.body，避免卡顿
    if (!element) {
        return Promise.resolve();
    }
    const target = [element];
    mathjaxPromiseChain = mathjaxPromiseChain.then(() => {
        if (window.MathJax.typesetClear) {
            try {
                window.MathJax.typesetClear(target);
            } catch (e) {}
        }
        return window.MathJax.typesetPromise(target);
    }).catch(err => {
        console.warn('⚠️ MathJax 局部排版异常 (已安全捕获):', err);
    });
    return mathjaxPromiseChain;
};

// =============================================================================
// 2. 表单字段 LaTeX / Markdown / JSON 实时排版与所见即所得双向预览系统
// =============================================================================
function escapeHtml(text) {
    if (!text) return '';
    return text
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;');
}

/**
 * 将纯文本/公式安全转换为用于预览的 HTML
 * - 完整保护多行跨行 LaTeX 公式 ($$...$$, \[...\], $...$, \(...\))，杜绝跨行截断
 * - 安全转义 HTML 实体 (&, <, >)，彻底解决不等号 (< 1, > 0) 被浏览器误当 HTML 标签吃掉的问题
 * - 支持 Markdown 标题、粗体、列表、分割线排版
 */
function formatTextForLatexPreview(text) {
    if (!text || !text.trim()) {
        return '<div class="latex-preview-empty"><i class="fas fa-edit"></i> 暂无内容，在上方文本框输入后此处将实时渲染排版</div>';
    }

    const mathBlocks = [];
    let placeholderIndex = 0;

    // A. 提取并保护块级公式 $$...$$ 与 \[...\]（支持跨行匹配）
    let processed = text.replace(/(\$\$[\s\S]*?\$\$|\\\[[\s\S]*?\\\])/g, function(match) {
        const id = `___MATH_BLOCK_${placeholderIndex++}___`;
        mathBlocks.push({ id: id, content: match, isDisplay: true });
        return id;
    });

    // B. 提取并保护行内公式 $...$ 与 \(...\) (单行匹配，排除转义 \$)
    processed = processed.replace(/(\$[^$\n]+?\$|\\\([\s\S]*?\\\))/g, function(match) {
        const id = `___MATH_INLINE_${placeholderIndex++}___`;
        mathBlocks.push({ id: id, content: match, isDisplay: false });
        return id;
    });

    // C. 对非公式文本执行 HTML 安全转义
    processed = escapeHtml(processed);

    // Markdown 粗体 **text**
    processed = processed.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');

    // 按行处理普通文本结构
    const lines = processed.split('\n');
    const resultLines = [];

    for (let i = 0; i < lines.length; i++) {
        let line = lines[i];
        let trimmed = line.trim();

        if (!trimmed) {
            resultLines.push('<div style="height: 0.5em;"></div>');
            continue;
        }

        // 分割线 ---
        if (/^---{1,}$/.test(trimmed)) {
            resultLines.push('<hr style="margin: 8px 0; border: none; border-top: 1px dashed #cbd5e1;">');
            continue;
        }

        // 标题 ####, ###, ##, #
        if (trimmed.startsWith('#### ')) {
            resultLines.push(`<div style="font-weight: 700; font-size: 0.98em; margin: 8px 0 3px; color: #1e293b;">${trimmed.substring(5)}</div>`);
            continue;
        }
        if (trimmed.startsWith('### ')) {
            resultLines.push(`<div style="font-weight: 700; font-size: 1.05em; margin: 10px 0 4px; color: #1e293b;">${trimmed.substring(4)}</div>`);
            continue;
        }
        if (trimmed.startsWith('## ')) {
            resultLines.push(`<div style="font-weight: 700; font-size: 1.15em; margin: 12px 0 6px; color: #0f172a;">${trimmed.substring(3)}</div>`);
            continue;
        }
        if (trimmed.startsWith('# ')) {
            resultLines.push(`<div style="font-weight: 700; font-size: 1.25em; margin: 14px 0 8px; color: #0f172a;">${trimmed.substring(2)}</div>`);
            continue;
        }

        // 列表 - 或 *
        if (/^[-*]\s+/.test(trimmed)) {
            line = '<span style="color: #64748b; margin-right: 4px;">•</span>' + line.replace(/^[-*]\s+/, '');
        }

        resultLines.push(`<div>${line}</div>`);
    }

    let finalHtml = resultLines.join('');

    // D. 还原数学公式（使用 split.join 彻底规避 String.replace 中 $、$$、$'、$& 触发的语法破坏与 HTML 重复膨胀）
    for (let j = 0; j < mathBlocks.length; j++) {
        const item = mathBlocks[j];
        const safeMath = escapeHtml(item.content);
        const replacement = item.isDisplay
            ? `<div class="latex-display-container" style="margin: 6px 0; text-align: center; overflow-x: auto;">${safeMath}</div>`
            : safeMath;
        finalHtml = finalHtml.split(item.id).join(replacement);
    }

    return finalHtml;
}

/**
 * 格式化选择题选项字典为优雅的 ABCD 网格卡片
 */
function formatOptionsForLatexPreview(rawJson) {
    if (!rawJson || !rawJson.trim()) {
        return '<div class="latex-preview-empty"><i class="fas fa-list-ul"></i> 暂无选项内容</div>';
    }

    try {
        let opts = null;
        if (typeof rawJson === 'object') {
            opts = rawJson;
        } else {
            opts = JSON.parse(rawJson);
        }

        if (opts && typeof opts === 'object' && Object.keys(opts).length > 0) {
            let html = '<div class="options-preview-grid">';
            const keys = Object.keys(opts).sort();
            for (const k of keys) {
                const val = opts[k] !== undefined ? String(opts[k]) : '';
                const formattedVal = formatTextForLatexPreview(val);
                html += `
                    <div class="option-preview-item">
                        <span class="option-key-badge">${escapeHtml(k)}</span>
                        <div class="option-val-text">${formattedVal}</div>
                    </div>
                `;
            }
            html += '</div>';
            return html;
        }
    } catch (e) {
        // 解析失败，按普通文本展示
    }

    return formatTextForLatexPreview(rawJson);
}

/**
 * 格式化综合大题小问为结构化列表
 */
function formatSubQuestionsForLatexPreview(rawJson) {
    if (!rawJson || !rawJson.trim()) {
        return '<div class="latex-preview-empty"><i class="fas fa-tasks"></i> 暂无小问拆解</div>';
    }

    try {
        let data = typeof rawJson === 'object' ? data = rawJson : JSON.parse(rawJson);
        if (Array.isArray(data) && data.length > 0) {
            let html = '<div class="sub-questions-list">';
            data.forEach((item, idx) => {
                const text = typeof item === 'object' ? (item.content || item.question || JSON.stringify(item)) : String(item);
                const formattedText = formatTextForLatexPreview(text);
                html += `
                    <div class="sub-question-item">
                        <b style="color: #0f172a;">(${idx + 1})</b> ${formattedText}
                    </div>
                `;
            });
            html += '</div>';
            return html;
        } else if (data && typeof data === 'object') {
            let html = '<div class="sub-questions-list">';
            for (const [k, v] of Object.entries(data)) {
                const formattedText = formatTextForLatexPreview(String(v));
                html += `
                    <div class="sub-question-item">
                        <b style="color: #0f172a;">${escapeHtml(k)}.</b> ${formattedText}
                    </div>
                `;
            }
            html += '</div>';
            return html;
        }
    } catch (e) {
        // fallback
    }

    return formatTextForLatexPreview(rawJson);
}

/**
 * 为特定的 Textarea 挂载实时 LaTeX 预览面板
 */
function mountLatexLivePreview(textarea) {
    if (!textarea || textarea.getAttribute('data-latex-preview-mounted') === 'true') {
        return;
    }
    textarea.setAttribute('data-latex-preview-mounted', 'true');

    const fieldId = textarea.id || '';
    const fieldName = textarea.name || '';
    
    const previewType = textarea.getAttribute('data-latex-preview') || '';
    
    // 判定是否是特定字段类型（支持声明式 data-latex-preview 与字段名后备推断）
    const isOptionsField = previewType === 'options' || fieldId.includes('options') || fieldName.includes('options');
    const isSubQuestionsField = previewType === 'sub_questions' || fieldId.includes('sub_questions') || fieldName.includes('sub_questions');

    // 确定预览面板标题与图标
    let titleText = 'LaTeX / 格式化实时排版预览';
    let iconClass = 'fas fa-square-root-alt';
    if (isOptionsField) {
        titleText = '选项 ABCD 卡片排版实时预览';
        iconClass = 'fas fa-list-check';
    } else if (isSubQuestionsField) {
        titleText = '小问拆解实时排版预览';
        iconClass = 'fas fa-layer-group';
    } else if (fieldId.includes('answer') || fieldName.includes('answer')) {
        titleText = '答案 LaTeX 实时预览';
        iconClass = 'fas fa-check-double';
    } else if (fieldId.includes('analysis') || fieldName.includes('analysis')) {
        titleText = '解析推导 LaTeX 实时预览';
        iconClass = 'fas fa-brain';
    }

    // 创建预览卡片 DOM
    const cardEl = document.createElement('div');
    cardEl.className = 'latex-live-preview-card';
    cardEl.innerHTML = `
        <div class="latex-preview-header">
            <span class="latex-preview-title">
                <i class="${iconClass} text-primary"></i> ${titleText}
            </span>
            <div class="latex-preview-actions">
                <span class="latex-render-status"><i class="fas fa-check-circle"></i> 实时同步中</span>
                <button type="button" class="toggle-preview-btn" title="收起/展开预览">
                    <i class="fas fa-chevron-up"></i>
                </button>
            </div>
        </div>
        <div class="latex-preview-body tex2jax_process"></div>
    `;

    // 插入位置：插在 textarea 所在容器的紧后方
    if (textarea.nextSibling) {
        textarea.parentNode.insertBefore(cardEl, textarea.nextSibling);
    } else {
        textarea.parentNode.appendChild(cardEl);
    }

    const previewBody = cardEl.querySelector('.latex-preview-body');
    const statusBadge = cardEl.querySelector('.latex-render-status');
    const toggleBtn = cardEl.querySelector('.toggle-preview-btn');

    // 展开/收起切换
    let isCollapsed = false;
    toggleBtn.addEventListener('click', function(e) {
        e.preventDefault();
        isCollapsed = !isCollapsed;
        if (isCollapsed) {
            previewBody.classList.add('collapsed');
            toggleBtn.innerHTML = '<i class="fas fa-chevron-down"></i>';
            toggleBtn.title = '展开预览';
        } else {
            previewBody.classList.remove('collapsed');
            toggleBtn.innerHTML = '<i class="fas fa-chevron-up"></i>';
            toggleBtn.title = '收起预览';
            window.renderLatexInElement(previewBody);
        }
    });

    // 渲染更新逻辑（防抖 350ms，且避免频繁重复排版）
    let debounceTimer = null;
    function updatePreview() {
        if (isCollapsed) return;

        const val = textarea.value || '';
        if (!val.trim()) {
            if (isOptionsField) {
                previewBody.innerHTML = '<div class="latex-preview-empty"><i class="fas fa-list-ul"></i> 暂无选项内容</div>';
            } else if (isSubQuestionsField) {
                previewBody.innerHTML = '<div class="latex-preview-empty"><i class="fas fa-tasks"></i> 暂无小问拆解</div>';
            } else {
                previewBody.innerHTML = '<div class="latex-preview-empty"><i class="fas fa-edit"></i> 暂无内容，在上方文本框输入后此处将实时渲染排版</div>';
            }
            statusBadge.classList.remove('rendering');
            statusBadge.innerHTML = '<i class="fas fa-check-circle"></i> 实时同步';
            return;
        }

        statusBadge.classList.add('rendering');
        statusBadge.innerHTML = '<i class="fas fa-sync-alt fa-spin"></i> 排版中...';

        if (isOptionsField) {
            previewBody.innerHTML = formatOptionsForLatexPreview(val);
        } else if (isSubQuestionsField) {
            previewBody.innerHTML = formatSubQuestionsForLatexPreview(val);
        } else {
            previewBody.innerHTML = formatTextForLatexPreview(val);
        }

        // 调用 MathJax 进行局部排版
        window.renderLatexInElement(previewBody).then(() => {
            statusBadge.classList.remove('rendering');
            statusBadge.innerHTML = '<i class="fas fa-check-circle"></i> 实时同步';
        });
    }

    // 初次自动渲染（空值直接占位，非空才排版，避免空字段抢占 MathJax 资源）
    updatePreview();

    // 监听实时输入
    textarea.addEventListener('input', function() {
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(updatePreview, 350);
    });
    textarea.addEventListener('change', updatePreview);
}

/**
 * 扫描页面所有公式相关的文本域并挂载实时预览
 */
window.initAllLatexLivePreviews = function() {
    const targetSelectors = [
        'textarea[data-latex-preview]',
        'textarea.latex-auto-preview',
        'textarea#id_content',
        'textarea#id_options',
        'textarea#id_sub_questions',
        'textarea#id_answer',
        'textarea#id_analysis',
        'textarea#id_trap_analysis',
        'textarea#id_core_formulas',
        'textarea#id_summary_notes',
        'textarea#id_examiner_style',
        'textarea#id_custom_content',
        'textarea#id_custom_answer',
        'textarea#id_my_mistake_detail',
        'textarea#id_takeaway_notes',
        'textarea#id_blockers_and_questions',
        'textarea#id_tomorrow_plan',
        // 内联表单 (Inline) 匹配规则
        'textarea[name$="-content"]',
        'textarea[name$="-options"]',
        'textarea[name$="-sub_questions"]',
        'textarea[name$="-my_mistake_detail"]'
    ];

    const elements = document.querySelectorAll(targetSelectors.join(', '));
    elements.forEach(el => mountLatexLivePreview(el));
};

// =============================================================================
// 3. 表单与现代交互系统优化
// =============================================================================
document.addEventListener('DOMContentLoaded', function () {
    // -------------------------------------------------------------------------
    // 0. 登录页防重复提交 & bfcache 令牌过期自动刷新（避免移动端双击触发 CSRF 403）
    // -------------------------------------------------------------------------
    if (window.location.pathname.replace(/\/+$/, '') === '/admin/login') {
        const loginForm = document.querySelector('form[action*="/admin/login"]') || document.querySelector('form[method="post"]');
        if (loginForm) {
            loginForm.addEventListener('submit', function (e) {
                if (loginForm.dataset.submitting === 'true') {
                    e.preventDefault();
                    return;
                }
                loginForm.dataset.submitting = 'true';
                const submitBtn = loginForm.querySelector('button[type="submit"], input[type="submit"]');
                if (submitBtn) {
                    submitBtn.disabled = true;
                    if (submitBtn.tagName === 'BUTTON') {
                        submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin mr-1"></i> 登录中...';
                    } else {
                        submitBtn.value = '登录中...';
                    }
                }
            });
        }
        window.addEventListener('pageshow', function (event) {
            if (event.persisted) {
                window.location.reload();
            }
        });
        return;
    }

    // 挂载所有实时预览
    window.initAllLatexLivePreviews();
    setTimeout(window.initAllLatexLivePreviews, 400);

    // -------------------------------------------------------------------------
    // A. Select2 / Autocomplete 宽度纠偏与防塌陷引擎
    // -------------------------------------------------------------------------
    function fixSelect2Widths() {
        const select2Containers = document.querySelectorAll('.select2-container');
        select2Containers.forEach(function (container) {
            container.style.width = '100%';
            const selection = container.querySelector('.select2-selection');
            if (selection) {
                selection.style.width = '100%';
            }
        });

        if (window.jQuery && window.jQuery.fn && window.jQuery.fn.select2) {
            window.jQuery('.admin-autocomplete, select.select2-hidden-accessible').each(function () {
                const $this = window.jQuery(this);
                const nextContainer = $this.next('.select2-container');
                if (nextContainer.length) {
                    nextContainer.css({ 'width': '100%', 'max-width': '100%' });
                }
            });
        }
    }

    fixSelect2Widths();
    setTimeout(fixSelect2Widths, 150);
    setTimeout(fixSelect2Widths, 500);

    let resizeTimer = null;
    window.addEventListener('resize', function () {
        clearTimeout(resizeTimer);
        resizeTimer = setTimeout(fixSelect2Widths, 150);
    });

    // 折叠展开联动：折叠卡片展开时重新校准 Select2，仅局部排版展开内容，绝不全局重排
    document.querySelectorAll('.card-header, [data-card-widget="collapse"], .nav-tabs a').forEach(function (el) {
        el.addEventListener('click', function () {
            setTimeout(fixSelect2Widths, 200);
            const card = el.closest('.card') || el.closest('.tab-pane');
            if (card) {
                setTimeout(() => {
                    const previews = card.querySelectorAll('.latex-preview-body:not(.collapsed)');
                    previews.forEach(p => window.renderLatexInElement(p));
                }, 250);
            }
        });
    });

    // -------------------------------------------------------------------------
    // B. Django Inline 动态添加行联动
    // -------------------------------------------------------------------------
    if (window.django && window.django.jQuery) {
        window.django.jQuery(document).on('formset:added', function (event, $row, formsetName) {
            setTimeout(() => {
                window.initAllLatexLivePreviews();
                fixSelect2Widths();
                if ($row && $row.length) {
                    const inlinePreviews = $row[0].querySelectorAll('.latex-preview-body:not(.collapsed)');
                    inlinePreviews.forEach(p => window.renderLatexInElement(p));
                }
            }, 100);
        });
    }

    // -------------------------------------------------------------------------
    // C. 全局快捷键 Ctrl+S / Cmd+S 快速保存表单
    // -------------------------------------------------------------------------
    document.addEventListener('keydown', function (e) {
        if ((e.ctrlKey || e.metaKey) && (e.key === 's' || e.key === 'S')) {
            const changeForm = document.querySelector('#change-form') || document.querySelector('form[method="post"]');
            if (changeForm) {
                e.preventDefault();
                const saveAndContinueBtn = changeForm.querySelector('input[name="_continue"]');
                const defaultSaveBtn = changeForm.querySelector('input[name="_save"]') || changeForm.querySelector('button[type="submit"]');

                if (saveAndContinueBtn) {
                    saveAndContinueBtn.click();
                } else if (defaultSaveBtn) {
                    defaultSaveBtn.click();
                } else {
                    changeForm.submit();
                }
            }
        }
    });

    // -------------------------------------------------------------------------
    // D. 多对多穿梭框 (FilterHorizontal) 交互增强
    // -------------------------------------------------------------------------
    function enhanceFilterHorizontal() {
        const selectors = document.querySelectorAll('.selector');
        selectors.forEach(function (selector) {
            const addBtn = selector.querySelector('.selector-add');
            const removeBtn = selector.querySelector('.selector-remove');
            
            if (addBtn && !addBtn.getAttribute('data-icon-added')) {
                addBtn.setAttribute('data-icon-added', 'true');
                addBtn.innerHTML = '<i class="fas fa-chevron-right"></i>';
                addBtn.title = '添加选中项 (或双击条目)';
            }
            if (removeBtn && !removeBtn.getAttribute('data-icon-added')) {
                removeBtn.setAttribute('data-icon-added', 'true');
                removeBtn.innerHTML = '<i class="fas fa-chevron-left"></i>';
                removeBtn.title = '移除选中项 (或双击条目)';
            }
        });
    }

    setTimeout(enhanceFilterHorizontal, 200);

    // -------------------------------------------------------------------------
    // E. Django Admin 顶部导航栏考研倒计时与当前第几周微挂件
    // -------------------------------------------------------------------------
    function injectAdminCountdown() {
        const navbarRight = document.querySelector('.main-header .navbar-nav.ml-auto') || document.querySelector('.navbar-nav.navbar-no-expand');
        if (!navbarRight || document.getElementById('admin-exam-countdown-pill')) return;

        fetch('/api/v1/countdown/')
            .then(res => {
                if (!res.ok) return null;
                return res.json();
            })
            .then(data => {
                if (!data || (!data.days_remaining && data.days_remaining !== 0)) return;
                if (document.getElementById('admin-exam-countdown-pill')) return;

                const li = document.createElement('li');
                li.id = 'admin-exam-countdown-pill';
                li.className = 'nav-item d-none d-sm-inline-flex align-items-center mr-2';

                let weekText = '';
                if (data.status === 'upcoming') {
                    weekText = `蓄力期 (9.14 第1周)`;
                } else if (data.status === 'in_progress') {
                    weekText = `第 ${data.current_week}/${data.total_weeks} 周 (${data.current_week_day_name})`;
                } else if (data.status === 'exam_day') {
                    weekText = '🔥 初试决战日';
                } else {
                    weekText = '初试已凯旋';
                }

                li.innerHTML = `
                    <a href="/admin/study_logs/examcountdownconfig/" class="btn btn-sm btn-outline-warning text-nowrap font-weight-bold" style="border-radius: 20px; font-size: 11.5px; padding: 3px 12px; background: rgba(254, 243, 199, 0.4); border-color: rgba(245, 158, 11, 0.5); color: #b45309;" title="考研目标：${data.title} (${data.exam_date_start} ~ ${data.exam_date_end}) · 点击管理配置">
                        <i class="fas fa-fire mr-1 text-danger"></i>
                        <span>距考研 <b>${data.days_remaining}</b> 天</span>
                        <span class="mx-1 text-muted">•</span>
                        <span class="text-primary font-weight-bold">${weekText}</span>
                    </a>
                `;

                navbarRight.insertBefore(li, navbarRight.firstChild);
            })
            .catch(() => {});
    }

    setTimeout(injectAdminCountdown, 300);
});


