const test = require('node:test');
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { runInNewContext } = require('node:vm');

const source = readFileSync(require.resolve('../js/current-action.js'), 'utf8');
const fallback = { headline: 'Closed', image: { src: '/images/closed.webp' } };
const until = '2026-12-17T13:00:00-08:00';

function campaign({ mode, expiry, page = false, search = '', action } = {}) {
    let now = Date.parse(until) - 1000;
    const events = {};
    const timers = new Map();
    const headline = { textContent: 'Open' };
    const image = {
        src: '/images/open.webp', sizes: '100vw', srcset: '/images/mobile.webp 480w',
        getAttribute(name) { return this[name]; },
        removeAttribute(name) { delete this[name]; },
        setAttribute(name, value) { this[name] = value; },
    };
    const elements = page ? {
        '[data-current-action-page]': {}, '[data-action-page-headline]': headline,
    } : {
        '[data-current-action-home]': {}, '[data-action-headline]': headline, '[data-action-image]': image,
    };
    const addEventListener = (name, listener) => { events[name] = listener; };
    const document = {
        addEventListener, dispatchEvent() {}, currentScript: { dataset: { campaign: mode } },
        querySelector: selector => elements[selector], querySelectorAll: () => [],
        getElementById: id => id === 'homepage-action-expiry' && expiry && { textContent: JSON.stringify(expiry) },
    };
    const state = {
        action, timers, headline, image, calls: 0,
        start: () => events.DOMContentLoaded?.(),
        async advance(ms) {
            now += ms;
            for (const [callback, time] of timers) if (time <= now) {
                timers.delete(callback);
                await callback();
            }
        },
        hide(hidden) { document.hidden = hidden; return events.visibilitychange?.(); },
    };
    runInNewContext(source, {
        window: { addEventListener, location: { search } }, document, URLSearchParams,
        CustomEvent: class {},
        Date: class extends Date {
            constructor(value = now) { super(value); }
            static now() { return now; }
        },
        setTimeout: (callback, delay) => { timers.set(callback, now + delay); return callback; },
        clearTimeout: callback => timers.delete(callback),
        async fetch() {
            state.calls++;
            return { ok: true, async json() {
                return { actions: { active: state.action, old: { headline: 'Past', visibility: { until } } },
                    defaultAction: 'active', fallback };
            } };
        },
    });
    return state;
}

test('ordinary homepages stay static even if an older page still loads the script', async () => {
    const app = campaign();
    await app.start();
    await app.hide(false);
    assert.equal(app.calls, 0);
    assert.equal(app.timers.size, 0);
});

test('generated dated homepages use a local deadline and evergreen fallback offline', async () => {
    const app = campaign({ mode: 'dated', expiry: { until, fallback } });
    await app.start();
    assert.equal(app.timers.size, 1);
    await app.advance(1000);
    assert.equal(app.headline.textContent, 'Open');
    await app.advance(1);
    assert.equal(app.headline.textContent, 'Closed');
    assert.equal(app.timers.size, 0);
    assert.equal(app.calls, 0);
});

test('live updates pause in hidden tabs, resume once when due, and stop after resolution', async () => {
    const app = campaign({ mode: 'live', action: {
        strikeClock: { status: 'confirmed' }, headline: 'Live', image: { src: '/images/open.webp' }
    } });
    await app.start();
    assert.equal(app.headline.textContent, 'Live');
    assert.equal(app.image.srcset, '/images/mobile.webp 480w');
    await app.hide(true);
    await app.hide(false);
    assert.equal(app.calls, 1);
    await app.hide(true);
    await app.advance(90000);
    assert.equal(app.calls, 1);
    app.action = fallback;
    await app.hide(false);
    assert.equal(app.image.src, '/images/closed.webp');
    assert.equal(app.image.srcset, undefined);
    assert.equal(app.image.sizes, undefined);
    assert.equal(app.timers.size, 0);
    await app.advance(60000);
    assert.equal(app.calls, 2);
});

test('a visibility deadline wins over another live poll', async () => {
    const app = campaign({ mode: 'live', action: { liveUpdates: true, visibility: { until } } });
    await app.start();
    await app.advance(1001);
    assert.equal(app.headline.textContent, 'Closed');
    assert.equal(app.calls, 1);
    assert.equal(app.timers.size, 0);
});

test('a slug selected by URL stops showing once its visibility ends', async () => {
    const app = campaign({ page: true, search: '?slug=old', action: { headline: 'Current' } });
    await app.start();
    assert.equal(app.headline.textContent, 'Past');
    await app.advance(1001);
    assert.equal(app.headline.textContent, 'Current');
    assert.equal(app.calls, 1);
});

test('explicit live campaigns check once each minute and stop when the flag clears', async () => {
    const app = campaign({ mode: 'live', action: { liveUpdates: true, headline: 'Live' } });
    await app.start();
    await app.advance(59999);
    assert.equal(app.calls, 1);
    app.action = { headline: 'Finished' };
    await app.advance(1);
    assert.equal(app.calls, 2);
    assert.equal(app.headline.textContent, 'Finished');
    assert.equal(app.timers.size, 0);
});
