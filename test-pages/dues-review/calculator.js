'use strict';

// Keep the original annual amount through period switches, even when its
// monthly equivalent cannot be displayed exactly in cents.
function estimateDues(text, period) {
    const match = /^\$?(\d+|\d{1,3}(?:,\d{3})+)(?:\.(\d{1,2}))?$/.exec(text.trim());
    if (!match || !['monthly', 'yearly'].includes(period)) return null;
    const cents = Number(match[1].replaceAll(',', '') + (match[2] || '').padEnd(2, '0'));
    const yearlyPay = period === 'yearly' ? cents : cents * 12;
    const monthlyPay = Math.round(yearlyPay / 12);
    // Integer half-up rounding, including when 1.7% ends in exactly half a cent.
    const numerator = monthlyPay * 17 + 500;
    if (yearlyPay < 12 || !Number.isSafeInteger(numerator)) return null;
    const portion = Math.max(500, Math.floor(numerator / 1000));
    const assessment = 275;
    const monthly = portion + assessment;
    return { monthlyPay, yearlyPay, portion, assessment, monthly, yearly: monthly * 12 };
}

if (typeof module !== 'undefined') module.exports = { estimateDues };

if (typeof document !== 'undefined') {
    const byId = id => document.getElementById(id);
    const gross = byId('gross');
    const radios = document.querySelectorAll('input[name="period"]');
    const money = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
    let period, estimate;

    function update(example = false) {
        estimate = estimateDues(gross.value, period);
        gross.setAttribute('aria-invalid', String(!estimate));
        byId('error').textContent = estimate ? '' : 'Enter positive pay of at least one cent per month, using up to two decimal places.';
        if (estimate && estimate.monthly > estimate.monthlyPay) {
            byId('error').textContent = 'This estimate exceeds your pay. Check the amount and pay period with Local 083.';
        }
        for (const id of ['monthly', 'portion', 'assessment', 'yearly']) {
            byId(id).textContent = estimate ? money.format(estimate[id] / 100) : '—';
        }
        byId('status').textContent = estimate
            ? (example ? 'Example based on ' : 'Based on ') + money.format(estimate.monthlyPay / 100) + ' per month.'
            : '';
    }

    function switchPeriod(next) {
        period = next;
        byId('gross-label').textContent = (period === 'monthly' ? 'Monthly' : 'Yearly') + ' pay before taxes ($)';
        if (estimate) gross.value = (estimate[period + 'Pay'] / 100).toFixed(2);
        else if (gross.value) gross.value = '';
    }

    function reset() {
        radios[0].checked = true;
        switchPeriod('monthly');
        gross.value = '4000.00';
        update(true);
    }

    radios.forEach(radio => radio.addEventListener('change', () => switchPeriod(radio.value)));
    gross.addEventListener('input', () => update());
    byId('reset').addEventListener('click', () => {
        reset();
        gross.focus();
    });
    reset();
}
