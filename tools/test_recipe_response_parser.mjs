import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';

const html = await readFile(resolve(import.meta.dirname, '..', 'prototypes', 'p01-eating-path', 'index.html'), 'utf8');
const match = html.match(/async function readRecipeDiscoveryPayload\(response\) \{([\s\S]*?)\n    \}/);
if (!match) {
  throw new Error('Could not find readRecipeDiscoveryPayload in P-01.');
}

const readRecipeDiscoveryPayload = Function(
  `return (async function readRecipeDiscoveryPayload(response) {${match[1]}\n})`
)();

await assert.rejects(
  () => readRecipeDiscoveryPayload(new Response('<!doctype html><title>Food-Cook</title>', {
    status: 200,
    headers: { 'content-type': 'text/html; charset=utf-8' }
  })),
  error => error?.code === 'RECIPE_DISCOVERY_RESPONSE_INVALID'
);

await assert.rejects(
  () => readRecipeDiscoveryPayload(Response.json({ recipes: [] })),
  error => error?.code === 'RECIPE_DISCOVERY_NO_RESULTS'
);

await assert.rejects(
  () => readRecipeDiscoveryPayload(Response.json(
    { error: 'DEEPSEEK_API_KEY_MISSING', message: 'missing key' },
    { status: 503 }
  )),
  error => error?.code === 'DEEPSEEK_API_KEY_MISSING'
);

const payload = { recipes: [{ id: 'recipe-1', name: '测试菜品' }] };
assert.deepEqual(await readRecipeDiscoveryPayload(Response.json(payload)), payload);

console.log('Recipe response parser regression checks passed (4 cases).');
