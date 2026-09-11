import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import vm from 'node:vm';

const source = await readFile(resolve(import.meta.dirname, '..', 'prototypes', 'shared', 'ai-direct.js'), 'utf8');
const window = {};
vm.runInNewContext(source, { window, URL, console, Set, Map, Date });
const direct = window.FoodCookAIDirect;
assert.ok(direct, 'direct AI adapter should attach to window');

assert.equal(direct.providerForOrigin('https://api.deepseek.com').id, 'deepseek');
assert.equal(direct.providerForOrigin('https://api.deepseek.com').label, 'DeepSeek 直连');
assert.equal(direct.providerForOrigin('http://api.deepseek.com'), null);
assert.equal(direct.providerForOrigin('https://example.com'), null);
assert.equal(direct.endpoint('https://api.deepseek.com', 'vision'), 'https://api.deepseek.com/chat/completions');
assert.equal(direct.endpoint('https://api.deepseek.com', 'recipe'), 'https://api.deepseek.com/responses');

const vision = direct.parseVisionResponse({
  choices: [{ message: { content: '{"ingredients":["番茄"],"seasonings":["盐"],"candidates":["番茄","盐"]}' } }]
});
assert.deepEqual([...vision.candidates], ['番茄', '盐']);
assert.deepEqual([...vision.ingredients], ['番茄']);
assert.deepEqual([...vision.seasonings], ['盐']);

const recipe = direct.parseRecipeResponse({
  output: [{
    type: 'message',
    content: [{ type: 'output_text', text: JSON.stringify({ recipes: [{
      name: '番茄鸡蛋汤',
      direction: 'soup',
      time: '约 20 分钟',
      reason: '番茄和鸡蛋都已确认',
      optional: '葱可选',
      target: '汤味平衡',
      coreIngredients: ['番茄', '鸡蛋'],
      steps: [{ name: '处理食材', action: '番茄切块，鸡蛋打散。', completion: '切块均匀。' }],
      safetyNotes: ['小心热汤'],
      sources: [{ title: '示例来源', url: 'https://example.com/recipe' }]
    }] }) }]
  }]
}, { ingredients: ['番茄', '鸡蛋'], direction: 'soup', locale: 'zh-CN' });
assert.equal(recipe.recipes.length, 1);
assert.equal(recipe.recipes[0].name, '番茄鸡蛋汤');
assert.equal(recipe.recipes[0].sourceStatus, 'external_draft');
assert.equal(recipe.recipes[0].steps[0][0], '处理食材');
assert.equal(recipe.recipes[0].sources[0].url, 'https://example.com/recipe');

assert.throws(
  () => direct.parseRecipeResponse({ status: 'failed', error: { code: 'invalid_request', message: 'bad request' } }),
  error => error?.code === 'RECIPE_DISCOVERY_RESPONSE_INCOMPLETE'
);

console.log('Direct AI adapter regression checks passed (10 cases).');
