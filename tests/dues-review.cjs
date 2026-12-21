const test = require('node:test');
const assert = require('node:assert/strict');
const { estimateDues } = require('../test-pages/dues-review/calculator.js');

test('monthly and yearly gross agree, including the flat monthly assessment', () => {
    const example = { monthlyPay: 400000, yearlyPay: 4800000, portion: 6800,
        assessment: 275, monthly: 7075, yearly: 84900 };
    assert.deepEqual(estimateDues(' $4,000.00 ', 'monthly'), example);
    assert.deepEqual(estimateDues('48000', 'yearly'), example);
});

test('round monthly pay first, then dues, then multiply by 12', () => {
    const result = estimateDues('48029.94', 'yearly');
    assert.equal(result.yearlyPay, 4802994);
    assert.equal(result.monthlyPay, 400250);
    assert.equal(result.portion, 6804);
    assert.equal(result.yearly, 84948);
    assert.equal(estimateDues('4002.49', 'monthly').portion, 6804);
    assert.equal(estimateDues('4005', 'monthly').portion, 6809);
    assert.equal(estimateDues('4004.99', 'monthly').portion, 6808);
});

test('invalid and unpaid periods do not yield a dues estimate', () => {
    for (const input of ['', ' ', '0', '-3', '$0.00', '1,20', '1.555', '1e4', 'NaN', '1abc', '5'.repeat(40)]) {
        assert.equal(estimateDues(input, 'monthly'), null, input);
    }
    assert.equal(estimateDues('0.11', 'yearly'), null);
    assert.equal(estimateDues('0.12', 'yearly').monthlyPay, 1);
    assert.equal(estimateDues('4000', 'weekly'), null);
});

test('apply the $5 base minimum before adding the assessment', () => {
    assert.equal(estimateDues('100', 'monthly').monthly, 775);
    assert.equal(estimateDues('300', 'monthly').monthly, 785);
    assert.equal(estimateDues('1200', 'yearly').yearly, 9300);
});
