import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import vm from 'node:vm';

const source = await readFile(resolve(import.meta.dirname, '..', 'prototypes', 'shared', 'back-navigation.js'), 'utf8');
const details = [{ open: true, classList: { contains: () => false } }];
const window = {
  document: { querySelectorAll: selector => selector === 'details[open]' && details[0].open ? details : [] }
};
vm.runInNewContext(source, { window });
const navigation = window.FoodCookBackNavigation;
assert.ok(navigation, 'back navigation module should attach to window');

const calls = [];
const unregisterFirst = navigation.register(() => { calls.push('first'); return false; });
const unregisterSecond = navigation.register(() => { calls.push('second'); return true; });
assert.equal(navigation.handle(), true);
assert.deepEqual(calls, ['second'], 'handlers should run newest-first and stop after handling');

unregisterFirst();
unregisterSecond();
assert.equal(navigation.handle(), true, 'open details should close when no page handler handles back');
assert.equal(details[0].open, false);

navigation.register(() => { throw new Error('handler failure'); });
assert.equal(navigation.handle(), false, 'handler errors should not escape into the native back callback');
console.log('Back navigation regression checks passed (5 cases).');
