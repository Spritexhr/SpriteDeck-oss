/**
 * 轻灵题库 SpriteDeck Admin - MathJax LaTeX 实时公式渲染引擎
 * 自动识别后台页面中的行内公式 $...$ 与块级公式 9536...9536 并进行专业数学排版
 */
window.MathJax = {
    tex: {
        inlineMath: [['$', '$'], ['\\(', '\\)']],
        displayMath: [['$$', '$$'], ['\\[', '\\]']],
        processEscapes: true,
        processEnvironments: true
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
                console.log('✅ MathJax 数学公式渲染引擎已就绪');
            });
        }
    }
};

(function() {
    const script = document.createElement('script');
    script.src = 'https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js';
    script.async = true;
    script.id = 'MathJax-script';
    document.head.appendChild(script);
})();
