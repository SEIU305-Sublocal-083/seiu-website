'use strict';

// Parse decimal text into hundredths without accepting partial numbers or exponents.
function hundredths(text) {
    if (typeof text !== 'string' || !/^(?:\d{1,6}(?:\.\d{1,2})?|\.\d{1,2})$/.test(text.trim())) return 0;
    const [whole, fraction = ''] = text.trim().split('.');
    return Number(whole) * 100 + Number(fraction.padEnd(2, '0'));
}

function estimate(rate, hours, baseline) {
    const cents = hundredths(rate);
    const weekly = hundredths(hours);
    const errors = {};
    if (!cents) errors.rate = 'Enter a positive hourly rate with up to six digits and two decimal places.';
    if (!weekly || weekly > 4000) errors.hours = 'Enter more than 0 and up to 40 hours with up to two decimal places.';
    if (!['one', 'both'].includes(baseline)) throw new RangeError('Unknown starting period');
    if (Object.keys(errors).length) return { errors };

    // Basis points preserve the full compounded increase until display rounding.
    const points = baseline === 'both' ? 609 : 300;
    const increase = cents * points;
    return {
        first: baseline === 'both' ? Math.round(cents * 103 / 100) : cents,
        last: cents + Math.round(increase / 10000),
        difference: Math.round(increase / 10000),
        // Reduce 52 / 1,000,000 so even the largest numerator is a safe integer.
        gain: Math.round(increase * weekly * 13 / 250000),
        percent: points / 100 + '%'
    };
}

if (typeof module !== 'undefined') module.exports = { estimate };

if (typeof document !== 'undefined') {
    const byId = id => document.getElementById(id);
    const money = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
    function update() {
        const period = document.querySelector('[name="baseline"]:checked').value;
        const result = estimate(byId('rate').value, byId('hours').value, period);
        for (const id of ['rate', 'hours']) {
            const message = result.errors?.[id];
            byId(id).setAttribute('aria-invalid', String(Boolean(message)));
            byId(id + '-error').hidden = !message;
            byId(id + '-error').textContent = message || '';
        }
        for (const id of ['first', 'last', 'difference', 'gain']) {
            byId(id).textContent = result.errors ? '—' : money.format(result[id] / 100);
        }
        byId('first-label').textContent = period === 'one' ? 'Starting rate' : 'After the 2026 COLA';
        byId('percent').textContent = result.percent || '—';
        byId('comparison').textContent = result.errors ? 'Check your starting pay and hours.' :
            period === 'one' ? 'Includes only the November 2027 raise. Your starting rate already includes the 2026 raise.' :
            'Includes both the November 2026 and November 2027 raises.';
    }
    document.querySelectorAll('input').forEach(input => input.addEventListener('input', update));
    byId('reset').addEventListener('click', () => {
        byId('rate').value = '25.00';
        byId('hours').value = '40';
        document.querySelector('[value="one"]').checked = true;
        update();
        byId('rate').focus();
    });
    update();
}
