// Switch at the deadline even if the page is cached or the tab stays open.
(() => {
    let timer;
    function refresh() {
        clearTimeout(timer);
        const now = Date.now();
        let next = Infinity;
        for (const block of document.querySelectorAll('[data-expires-at]')) {
            const end = Date.parse(block.dataset.expiresAt);
            if (end > now) {
                next = Math.min(next, end);
            } else if (end <= now) {
                const closed = block.querySelector(':scope > template[data-after-expiry]');
                if (closed) block.replaceWith(closed.content);
            }
        }
        if (Number.isFinite(next)) {
            timer = setTimeout(refresh, Math.min(next - now, 2147483647));
        }
    }

    refresh();
    window.addEventListener('pageshow', refresh);
    document.addEventListener('visibilitychange', () => {
        if (!document.hidden) refresh();
    });
})();
