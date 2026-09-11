import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import vm from 'node:vm';

class MemoryStorage {
  #values = new Map();
  getItem(key) { return this.#values.has(key) ? this.#values.get(key) : null; }
  setItem(key, value) { this.#values.set(String(key), String(value)); }
  removeItem(key) { this.#values.delete(String(key)); }
}

const source = await readFile(resolve(import.meta.dirname, '..', 'prototypes', 'shared', 'ai-config.js'), 'utf8');
const window = { localStorage: new MemoryStorage() };
vm.runInNewContext(source, { window, URL, console });
const config = window.FoodCookAIConfig;
assert.ok(config, 'shared AI config module should attach to window');

const normalized = config.normalize({ serviceOrigin: 'https://example.com///', apiKey: '  sk-test  ' });
assert.equal(JSON.stringify(normalized), JSON.stringify({ serviceOrigin: 'https://example.com', apiKey: 'sk-test' }));
assert.equal(config.normalize({ serviceOrigin: 'https://user:pass@example.com/?x=1' }).serviceOrigin, '');
assert.equal(config.endpoint(normalized, 'vision'), 'https://example.com/api/vision');
assert.equal(config.endpoint(normalized, 'recipe'), 'https://example.com/api/recipe-discovery');
assert.equal(config.provider(normalized), 'compatible');
assert.equal(JSON.stringify(config.headers(normalized)), JSON.stringify({ Authorization: 'Bearer sk-test' }));

const deepseek = config.normalize({ serviceOrigin: 'https://api.deepseek.com', apiKey: 'sk-test' });
assert.equal(config.provider(deepseek), 'deepseek');
assert.equal(config.endpoint(deepseek, 'vision'), 'https://api.deepseek.com/chat/completions');
assert.equal(config.endpoint(deepseek, 'recipe'), 'https://api.deepseek.com/responses');
assert.equal(config.endpoint(deepseek, 'health'), 'https://api.deepseek.com/models');

config.save(normalized);
assert.equal(JSON.stringify(config.read()), JSON.stringify(normalized));
assert.equal(config.hasSavedConfig(), true);
config.clear();
assert.equal(JSON.stringify(config.read()), JSON.stringify({ serviceOrigin: '', apiKey: '' }));
assert.equal(config.hasSavedConfig(), false);

console.log('AI config regression checks passed (11 cases).');
