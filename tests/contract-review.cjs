const test = require('node:test');
const assert = require('node:assert/strict');
const { estimate } = require('../test-pages/contract-review/calculator.js');

test('a post-2026 rate earns only the remaining raise, in cents', () => {
    assert.deepEqual(estimate('25', '40', 'one'), {
        first: 2500, last: 2575, difference: 75, gain: 156000, percent: '3%'
    });
});

test('both increases compound and annualize before hourly rounding', () => {
    assert.deepEqual(estimate('25.00', '40', 'both'), {
        first: 2575, last: 2652, difference: 152, gain: 316680, percent: '6.09%'
    });
    assert.equal(estimate('25', '20.5', 'both').gain, 162299);
    assert.equal(estimate('20.50', '1', 'one').difference, 62);
    assert.equal(estimate('20.50', '.5', 'one').gain, 1599);
});

test('invalid fields suppress estimates rather than producing partial values', () => {
    for (const value of ['', ' ', '0', '-1', '+1', '2e2', '0.001', '2x', 'Infinity', '1,000', '1234567', null]) {
        const result = estimate(value, value, 'both');
        assert.ok(result.errors.rate && result.errors.hours);
        assert.equal(result.gain, undefined);
    }
    assert.ok(estimate('25', '40.01', 'one').errors.hours);
    assert.throws(() => estimate('25', '40', 'unknown'), RangeError);
});
