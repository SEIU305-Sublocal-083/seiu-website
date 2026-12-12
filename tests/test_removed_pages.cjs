const { test } = require('node:test');
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const path = require('node:path');
const { findNotice, notices } = require('../js/removed-pages.js');

test('removed sections and old guide links explain the removal without linking to drafts', () => {
    for (const url of [
        '/test-pages.html', '/test-pages/calculator.html', '/welcome/index.html',
        '/marketing/email-editor/', '/templates/events/template.html',
        '/news/2026-03-11-protecting-our-hardship-leave.html',
        '/resources/oregon-boli-rights.html', '/resources/oregon-erb-rights.html',
        '/resources/oregon-elr-rights.html', '/resources/ors-244-ethics-guide.html',
        '/resources/elr-contacted-you-playbook.html', '/resources/corvallis-civic-action.html',
    ]) {
        const notice = findNotice(url);
        assert.ok(notice?.reason, url);
        assert.equal(notice.snapshot, undefined, url);
    }
    assert.equal(findNotice('/resources/elr-contacted-you-playbook').href, '/resources/weingarten-rights.html');
    assert.equal(findNotice('/test-pages/2026-05-15-uo-rally-flyer.html').href, '/news/2026-05-15-eugene-rally-zero-wage-growth.html');
});

test('unrecognized addresses keep the ordinary missing-page message', () => {
    for (const url of ['/404.html', '/marketing-news.html', '/news/missing.html', '/bad%xx', '/templates-other/', '/__proto__']) {
        assert.equal(findNotice(url), undefined, url);
    }
});

test('links lead to existing public pages and dated copies of published content', () => {
    const april = findNotice('/test-pages/2026-04-16-membership-meeting-update.html');
    assert.equal(april.snapshot.date, '2026-09-21');
    assert.equal(april.snapshot.url, 'https://web.archive.org/web/20260921153649/https://www.local083.org/news/2026-04-16-membership-meeting-update.html');
    for (const [source, notice] of notices) {
        assert.equal(findNotice(source), notice);
        assert.ok(notice.reason && notice.label, source);
        const { pathname, hash, origin } = new URL(notice.href, 'https://www.local083.org');
        assert.equal(origin, 'https://www.local083.org');
        assert.equal(findNotice(pathname), undefined, source);
        const page = path.join(__dirname, '..', pathname, pathname.endsWith('/') ? 'index.html' : '');
        const html = readFileSync(page, 'utf8');
        if (hash) assert.ok(html.includes(`id="${hash.slice(1)}"`), source);
        if (notice.snapshot) {
            assert.match(notice.snapshot.url, /^https:\/\/web\.archive\.org\/web\/\d{14}\/https:\/\/www\.local083\.org\//);
            const published = notice.snapshot.url.split('www.local083.org')[1];
            assert.equal(findNotice(published), undefined, source);
        }
    }
});
