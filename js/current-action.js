(function () {
    const DATA_URL = '/data/current-action.json';
    const mode = document.currentScript?.dataset.campaign;
    const home = document.querySelector('[data-current-action-home]');
    const page = document.querySelector('[data-current-action-page]');
    if (!(home && mode) && !page && !document.querySelector('[data-email-action]')) return;

    const safeText = (value) => String(value || '');

    const safeHref = (value) => {
        const href = safeText(value).trim();
        if (/^\/(?!\/)[A-Za-z0-9._~!$&'()*+,;=:@%/?#-]*$/.test(href)) return href;
        if (/^mailto:[^\s@?]+@[^\s@?]+(?:\?[^\s]*)?$/i.test(href)) return href;
        try {
            const url = new URL(href);
            const allowedHosts = new Set(['www.local083.org', 'local083.org', 'seiu503.org', 'seiu503.tfaforms.net', 'www2.seiu503.org', 'seiu503-org.zoom.us']);
            return url.protocol === 'https:' && allowedHosts.has(url.hostname) ? url.toString() : '#';
        } catch (error) {
            return '#';
        }
    };

    const safeImageSrc = (value) => {
        const src = safeText(value).trim();
        return /^\/images\/[A-Za-z0-9._~%/-]+$/.test(src) ? src : '';
    };

    const isVisible = (action, now = new Date()) => {
        const visibility = action && action.visibility;
        if (!visibility) return true;
        const starts = visibility.from ? new Date(visibility.from) : null;
        const ends = visibility.until ? new Date(visibility.until) : null;
        if (starts && now < starts) return false;
        if (ends && now > ends) return false;
        return true;
    };

    const getAction = (payload, slotName, requestedSlug) => {
        const slug = payload?.slots?.[slotName] || payload?.defaultAction;
        const actions = payload?.actions || {};
        const requested = requestedSlug && Object.hasOwn(actions, requestedSlug) && actions[requestedSlug];
        return [requested, actions[slug], payload?.fallback].find(action => action && isVisible(action));
    };

    const setText = (selector, value) => {
        const element = document.querySelector(selector);
        if (element && value) element.textContent = value;
    };

    const setImage = (selector, image) => {
        const element = document.querySelector(selector);
        const src = safeImageSrc(image?.src);
        if (!element || !src) return;
        if (element.getAttribute('src') !== src) {
            element.removeAttribute('srcset');
            element.removeAttribute('sizes');
            element.setAttribute('src', src);
        }
        if (image.alt) element.setAttribute('alt', image.alt);
        if (Number.isInteger(image.width) && image.width > 0) element.setAttribute('width', String(image.width));
        if (Number.isInteger(image.height) && image.height > 0) element.setAttribute('height', String(image.height));
    };

    const applyAnalytics = (element, cta) => {
        const analytics = cta.analytics || {};
        if (analytics.event) element.dataset.phEvent = analytics.event;
        if (analytics.label) element.dataset.phLabel = analytics.label;
        if (analytics.metadata) element.dataset.phMetadata = JSON.stringify(analytics.metadata);
    };

    const randomIndex = (count) => {
        if (count <= 1) return 0;
        if (window.crypto?.getRandomValues) {
            const value = new Uint32Array(1);
            window.crypto.getRandomValues(value);
            return value[0] % count;
        }
        return Math.floor(Math.random() * count);
    };

    const mailtoFor = (emailAction, subject) => {
        const recipient = safeText(emailAction?.recipient);
        if (!recipient) return '#';
        const params = [];
        const cc = safeText(emailAction?.cc).trim();
        if (cc) params.push(`cc=${encodeURIComponent(cc)}`);
        if (subject) params.push(`subject=${encodeURIComponent(subject)}`);
        if (emailAction?.body) params.push(`body=${encodeURIComponent(emailAction.body)}`);
        return `mailto:${recipient}?${params.join('&')}`;
    };

    const configureEmailActions = (payload) => {
        document.querySelectorAll('[data-email-action]').forEach(element => {
            const emailAction = payload?.emailActions?.[element.dataset.emailAction];
            const subjects = emailAction?.subjects || [];
            if (!emailAction?.recipient || !subjects.length) return;

            const subjectIndex = randomIndex(subjects.length);
            element.setAttribute('href', mailtoFor(emailAction, subjects[subjectIndex]));
            element.removeAttribute('target');
            element.removeAttribute('rel');
            element.dataset.emailSubjectVariant = String(subjectIndex + 1);

            if (element.dataset.phMetadata) {
                try {
                    const metadata = JSON.parse(element.dataset.phMetadata);
                    element.dataset.phMetadata = JSON.stringify({
                        ...metadata,
                        email_subject_variant: subjectIndex + 1
                    });
                } catch (error) {
                    // Leave malformed analytics metadata untouched.
                }
            }
        });
    };

    const setCta = (selector, cta) => {
        document.querySelectorAll(selector).forEach(element => {
            if (!cta) {
                element.classList.add('hidden');
                return;
            }

            element.classList.remove('hidden');
            element.textContent = safeText(cta.label);
            const href = safeHref(cta.href || '#');
            element.setAttribute('href', href);
            applyAnalytics(element, cta);

            if (cta.emailAction) {
                element.dataset.emailAction = safeText(cta.emailAction);
            } else {
                delete element.dataset.emailAction;
                delete element.dataset.emailSubjectVariant;
            }

            if (/^https:\/\//i.test(href)) {
                element.setAttribute('target', '_blank');
                element.setAttribute('rel', 'noopener noreferrer');
            } else {
                element.removeAttribute('target');
                element.removeAttribute('rel');
            }
        });
    };

    const renderDetails = (selector, details) => {
        const container = document.querySelector(selector);
        if (!container || !Array.isArray(details)) return;

        container.replaceChildren();
        details.forEach(detail => {
            const item = document.createElement('div');
            item.className = 'rounded-lg border border-border-color bg-brand-light p-4';

            const term = document.createElement('dt');
            term.className = 'text-sm font-bold uppercase tracking-wide text-brand-purple';
            term.textContent = safeText(detail.label);

            const description = document.createElement('dd');
            description.className = 'mt-1 text-text-primary font-semibold';
            description.textContent = safeText(detail.value);

            item.append(term, description);
            container.appendChild(item);
        });
    };

    const ctaById = (action, id) => {
        return (action?.ctas || []).find(cta => cta.id === id) || null;
    };

    const renderHomepage = (action) => {
        setText('[data-action-eyebrow]', action.eyebrow);
        setText('[data-action-headline]', action.headline);
        setText('[data-action-summary]', action.summary);
        setImage('[data-action-image]', action.image);
        renderDetails('[data-action-details]', action.details);

        setText('[data-action-promo-eyebrow]', action.promoEyebrow);
        setText('[data-action-promo-headline]', action.promoHeadline);
        setText('[data-action-promo-body]', action.promoBody);

        setCta('[data-action-primary]', ctaById(action, 'primary'));
        setCta('[data-action-secondary]', ctaById(action, 'secondary'));
        setCta('[data-action-tertiary]', ctaById(action, 'tertiary'));
        document.dispatchEvent(new CustomEvent('local083:homepage-action', { detail: action }));
    };

    const renderActionPage = (action) => {
        setText('[data-action-page-eyebrow]', action.eyebrow);
        setText('[data-action-page-headline]', action.actionPage?.headline || action.headline);
        setText('[data-action-page-body]', action.actionPage?.body || action.summary);
        setText('[data-action-page-next-step]', action.actionPage?.nextStep);
        setImage('[data-action-page-image]', action.image);
        renderDetails('[data-action-page-details]', action.details);

        setCta('[data-action-page-primary]', ctaById(action, 'primary'));
        setCta('[data-action-page-secondary]', ctaById(action, 'secondary'));
        setCta('[data-action-page-tertiary]', ctaById(action, 'tertiary'));
    };

    const slugFromQuery = () => {
        try {
            return new URLSearchParams(window.location.search).get('slug');
        } catch (error) {
            return null;
        }
    };

    // Generated, dated heroes carry their approved replacement locally. This
    // lets an already-open page switch even when the network is unavailable.
    const expiry = document.getElementById('homepage-action-expiry');
    let payload = expiry ? JSON.parse(expiry.textContent) : null;
    let live = mode === 'live';
    let expires = payload ? Date.parse(payload.until) + 1 : Infinity;
    let lastCheck = null;
    let loading = false;
    let timer;

    const apply = () => {
        const action = home ? getAction(payload, 'homepageHero')
            : page && getAction(payload, 'actionPageDefault', slugFromQuery());
        live = false;
        expires = Infinity;
        if (action) {
            if (home) renderHomepage(action);
            if (page) renderActionPage(action);
            live = action.strikeClock ? action.strikeClock.status === 'confirmed' : action.liveUpdates === true;
            // The existing visibility rule includes the exact 'until' instant.
            const end = Date.parse(action.visibility?.until);
            if (Number.isFinite(end)) expires = end + 1;
        }
        configureEmailActions(payload);
    };

    const schedule = () => {
        clearTimeout(timer);
        if (document.hidden) return;
        const next = Math.min(expires, live && !loading ? lastCheck + 60000 : Infinity);
        if (Number.isFinite(next)) {
            timer = setTimeout(check, Math.min(next - Date.now(), 2147483647));
        }
    };

    // A dated campaign needs only its deadline. Live pages also check for an
    // editorial update once per visible minute, including after a long absence.
    const check = async () => {
        if (Date.now() >= expires) apply();
        const due = lastCheck === null ? !payload || live : live && Date.now() >= lastCheck + 60000;
        if (due && !document.hidden && !loading) {
            loading = true;
            schedule(); // The local deadline still applies while a request is pending.
            try {
                const response = await fetch(DATA_URL, { cache: 'no-store' });
                if (!response.ok) throw new Error('Current action payload unavailable');
                payload = await response.json();
                apply();
            } catch (error) {
                if (window.location.search.includes('action_debug=1')) {
                    console.warn('[current-action]', error);
                }
            } finally {
                lastCheck = Date.now();
                loading = false;
            }
        }
        schedule();
    };

    document.addEventListener('DOMContentLoaded', check);
    document.addEventListener('visibilitychange', check);
    window.addEventListener('pageshow', event => { if (event.persisted) check(); });
})();
