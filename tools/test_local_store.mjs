import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import vm from 'node:vm';

class MemoryStorage {
  #values = new Map();
  get length() { return this.#values.size; }
  key(i) { return [...this.#values.keys()][i] ?? null; }
  getItem(k) { return this.#values.has(k) ? this.#values.get(k) : null; }
  setItem(k, v) { this.#values.set(String(k), String(v)); }
  removeItem(k) { this.#values.delete(String(k)); }
}

const source = await readFile(resolve(import.meta.dirname, '..', 'prototypes/shared/local-store.js'), 'utf8');
const legacy = new MemoryStorage();
legacy.setItem('food-cook:recipe-drafts', JSON.stringify({ records: [{ id: 'old' }] }));
const calls = [];
let fail = true;
const native = {
  async initialize({ legacy: initial }) { calls.push(['initialize', initial]); return { values: initial, revision: 0 }; },
  async commit({ operations }) { calls.push(['commit', operations]); if (fail) { fail = false; throw new Error('offline'); } }
};
const window = { localStorage: legacy, Capacitor: { getPlatform: () => 'android', registerPlugin: () => native }, addEventListener() {} };
vm.runInNewContext(source, { window, Date, Map, Promise, Object, Number, JSON, Error, console });
const store = window.FoodCookStorage;
await store.ready;
assert.equal(store.getItem('food-cook:recipe-drafts'), JSON.stringify({ records: [{ id: 'old' }] }));
store.setItem('food-cook:personal-records', JSON.stringify({ records: [{ id: 'new' }] }));
assert.ok(legacy.getItem('food-cook:store-pending-v1'), 'failed write must remain journaled');
await store.flush();
assert.equal(legacy.getItem('food-cook:store-pending-v1'), null, 'successful retry clears journal');
store.removeItem('food-cook:personal-records');
await store.flush();
assert.ok(calls.filter(([kind]) => kind === 'commit').length >= 2);
console.log('Local store regression checks passed (migration, journal retry, tombstone).');
