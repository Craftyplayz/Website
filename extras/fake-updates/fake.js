// Fake update screens: a percentage that keeps climbing but stops at 99, and click for full screen.
// [data-pct] shows the number, [data-left] shows "minutes remaining", --pct is set on <html>,
// and a "pct" event fires on document for screens that draw their own bar.
(() => {
    const root = document.documentElement;
    let p = Math.floor(Math.random() * 25);
    const show = () => {
        document.querySelectorAll('[data-pct]').forEach(e => { e.textContent = p; });
        document.querySelectorAll('[data-left]').forEach(e => { e.textContent = Math.max(1, Math.round((100 - p) / 3)); });
        root.style.setProperty('--pct', p);
        document.dispatchEvent(new CustomEvent('pct', { detail: p }));
    };
    const tick = () => {
        p++;
        show();
        // Each step waits longer the closer it gets; at 99 it stays there for good.
        if (p < 99) setTimeout(tick, (400 + Math.random() * 3500) * (1 + p / 12) * (Math.random() < .1 ? 6 : 1));
    };
    show();
    setTimeout(tick, 1500);
    document.addEventListener('click', () => {
        root.style.cursor = 'none';
        if (!document.fullscreenElement && root.requestFullscreen) root.requestFullscreen().catch(() => {});
    });
})();
