/* GitHub Pages serves 404.html at the requested URL. Keep the 404 status
   and show the visitor where to go, without redirecting or echoing the URL. */
(function () {
    'use strict';

    const archive = (capture, path) => ({
        url: `https://web.archive.org/web/${capture}/https://www.local083.org${path}`,
        date: `${capture.slice(0, 4)}-${capture.slice(4, 6)}-${capture.slice(6, 8)}`
    });
    const notices = new Map();
    function add(paths, reason, href, label, snapshot) {
        for (const path of paths) notices.set(path, { reason, href, label, snapshot });
    }

    // Only link to checked captures of published pages. Never archive a draft URL.
    const published = 'We removed this review copy because the finished page is now available.';
    const strike = 'We removed the campaign preview after the strike was called off. Members ratified the agreement in October 2026.';
    add(['/test-pages/2026-04-16-membership-meeting-update'], published,
        '/news/2026-04-16-membership-meeting-update.html', 'Read the April 16 bargaining update',
        archive('20260921153649', '/news/2026-04-16-membership-meeting-update.html'));
    add(['/test-pages/layoff-workflow'], published,
        '/resources/layoff-workflow.html', 'Open the current layoff guide',
        archive('20260928164045', '/resources/layoff-workflow.html'));
    add(['/test-pages/homepage-strike-links'], strike, '/', 'Go to the current homepage',
        archive('20260921150135', '/'));
    add(['/test-pages/strike-with-support-links'], strike, '/strike/', 'See the strike campaign timeline',
        archive('20260921161329', '/strike/'));
    add(['/test-pages/osu-community-support'], strike, '/resources/strike-support.html', 'Find food and housing support',
        archive('20260928024757', '/strike/community-support/'));
    add(['/test-pages/osu-picket-logistics'], strike, '/strike/', 'See the strike campaign timeline',
        archive('20260928024808', '/strike/picket-preparation/'));

    const draft = 'This draft hadn’t completed review. We only link to archived copies of published pages.';
    add(['/resources/elr-contacted-you-playbook', '/resources/oregon-elr-rights'], draft,
        '/resources/weingarten-rights.html', 'Read about representation rights');
    add(['/resources/oregon-boli-rights', '/resources/oregon-erb-rights', '/resources/ors-244-ethics-guide'], draft,
        '/resources/stewards.html', 'Find a union steward');
    add(['/resources/corvallis-civic-action'], draft, '/action/', 'Get involved with Local 083');
    add(['/news/2026-03-11-protecting-our-hardship-leave'], draft,
        '/resources/hardship-leave.html', 'Read the hardship leave guide');
    add(['/news/2026-02-06-leadership-meets-legislators-salem'], draft, '/news.html#news-archive', 'Browse published news');
    add(['/calculator', '/resources/calculator', '/test-pages/calculator'], 'We retired the dues calculator while it was still a test page.',
        '/about.html#membership-heading', 'Learn about membership');
    add(['/test-pages/contract-summary', '/test-pages/annotated-page', '/news/2025-06-15-cola'],
        'This information applied to an earlier agreement. Check the current contract for pay dates and terms.',
        '/2026-bargaining/#documents', 'Find the contract and pay dates');
    add(['/2026-bargaining/bargaining-survey-coming-soon', '/news/unpub-2025-09'],
        'The bargaining survey closed. You can still read the original announcement in our news archive.',
        '/news/2025-10-01-bargaining-survey-live.html', 'Read the archived survey announcement');
    const flyer = 'We removed the working copies of the rally materials after the event. You can still find the event in our archive.';
    add(['/test-pages/2026-03-31-rally-desk-drop-option-3', '/test-pages/2026-03-31-rally-print-kit',
        '/test-pages/2026-03-31-rally-wearables', '/marketing/2026-03-31-rally-print-kit',
        '/marketing/flyiers/2026-03-31-rally-desk-drop-option-3', '/marketing/flyiers/2026-03-31-rally-wearables'],
        flyer, '/events/2026-03-31-Rally-at-OSU.html', 'See the March 31 rally listing');
    add(['/test-pages/2026-05-15-uo-rally-flyer'], 'We removed the flyer after the rally. Our news archive has a report from the event.',
        '/news/2026-05-15-eugene-rally-zero-wage-growth.html', 'Read the Eugene rally story');
    add(['/marketing/july-26/website/2026-07-01-rally-recap', '/marketing/july-26/email/2026-07-01-rally-recap',
        '/marketing/email/2026-07-01-june-30-rally-thank-you-draft', '/marketing/flyiers/2026-06-30-rally-signup-form'],
        'The June 30 rally is over. We removed the working materials and kept the published recap.',
        '/news/2026-07-01-mcnary-field-rally-recap.html', 'Read the McNary Field rally recap');
    add(['/powerpoint', '/slides/2026-09-25-emergency-membership-meeting/2026-09-25-e-meeting.pptx'],
        'We retired the slide download after the September 25 meeting. The meeting listing is still in our archive.',
        '/events/2026-09-25-Emergency-Membership-Meeting.html', 'View the September 25 meeting');
    add(['/events/2026-09-29-emergency-membership-meeting'],
        'We removed this meeting announcement because the meeting was unconfirmed.',
        '/events.html', 'Check the meeting calendar');
    add(['/events/2025-12-25-stewards-meeting', '/events/2026-01-01-bargaining-committee-meeting'],
        'We removed this date from the meeting calendar. Check the calendar for current dates.',
        '/events.html', 'View the calendar');

    const moved = 'We changed the address of this page. You can still read it in our archive.';
    add(['/news/2026-01-09-bargaining-kickoff'], moved, '/news/2026-01-09-kickoff.html', 'Read the January kickoff story');
    add(['/news/2025-10-26-bowling-event', '/news/2025-10-26-bowling-striking-success'], moved,
        '/news/2025-10-27-bowling-striking-success.html', 'Read the bowling night recap');
    add(['/events/2025-08-24-steward-meeting'], moved, '/events/2025-08-28-Steward-Meeting.html', 'View the August 28 meeting');
    add(['/events/2025-09-22-bowling'], moved, '/events/2025-10-23-Bowling.html', 'View the October 23 event');

    // These entire sections were removed from the site. Avoid publishing an
    // inventory of individual drafts, emails and working files in the browser.
    const templates = 'We removed working templates from the website. You can find published information in our member resources.';
    add(['/templates', '/events/template', '/events/redirect-time-change-template', '/minutes/template',
        '/news/ba-template', '/news/spotlight-template'], templates, '/resources.html', 'Browse member resources');
    add(['/test-pages'], 'We removed test pages and previews so members can find the published information instead.',
        '/resources.html', 'Browse member resources');
    add(['/welcome'], 'This link led to an early version of our welcome materials. We removed those drafts from the site.',
        '/about.html#membership-heading', 'Learn about Local 083 membership');
    add(['/marketing'], 'We removed email previews, flyers and campaign planning materials from the website. Our news archive has the published updates.',
        '/news.html#news-archive', 'Browse the news archive');

    function findNotice(pathname) {
        let path;
        try {
            path = decodeURI(pathname).toLowerCase().replace(/\/index\.html$/, '/').replace(/\/$/, '').replace(/\.html$/, '');
        } catch {
            return undefined;
        }
        if (notices.has(path)) return notices.get(path);
        const section = path.split('/')[1];
        if (['test-pages', 'welcome', 'marketing', 'templates'].includes(section)) return notices.get('/' + section);
    }

    if (typeof module !== 'undefined' && module.exports) module.exports = { findNotice, notices };
    if (typeof document === 'undefined') return;

    const notice = findNotice(window.location.pathname);
    if (!notice) return;

    document.title = 'Page removed | SEIU Local 083';
    document.getElementById('error-heading').textContent = 'This page has been removed.';
    document.getElementById('error-reason').textContent = notice.reason;
    const link = document.getElementById('replacement');
    link.href = notice.href;
    link.textContent = notice.label;
    document.getElementById('removed-links').hidden = false;
    for (const other of document.querySelectorAll('#main-content nav a')) {
        if (other.href === link.href) other.closest('li').remove();
    }
    if (notice.snapshot) {
        const saved = document.getElementById('archived-version');
        saved.href = notice.snapshot.url;
        const date = new Date(notice.snapshot.date).toLocaleDateString('en-US', {
            year: 'numeric', month: 'long', day: 'numeric', timeZone: 'UTC'
        });
        saved.textContent = `Archived copy · ${date}`;
        document.getElementById('archive-note').hidden = false;
    }
}());
