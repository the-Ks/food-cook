(function attachFoodCookAIDirect(global) {
  'use strict';

  const DEEPSEEK_HOST = 'api.deepseek.com';
  const VISION_MODEL = 'deepseek-v4-flash-vision-exp';
  const RECIPE_MODEL = 'deepseek-v4-flash';
  const MAX_CANDIDATES = 12;
  const MAX_RECIPES = 3;
  const MAX_STEPS = 8;

  function codedError(code, message, extra = {}) {
    const error = new Error(message || code);
    error.code = code;
    Object.assign(error, extra);
    return error;
  }

  function cleanText(value, maxLength = 240) {
    if (!(typeof value === 'string' || typeof value === 'number')) return '';
    const text = String(value).replace(/\s+/g, ' ').trim();
    return !text || text.length > maxLength || /[<>]/.test(text) ? '' : text;
  }

  function cleanLabel(value) {
    return cleanText(value, 32);
  }

  function providerForOrigin(value) {
    try {
      const parsed = new URL(String(value || '').trim());
      if (parsed.protocol !== 'https:' || parsed.hostname.toLowerCase() !== DEEPSEEK_HOST) return null;
      if (parsed.username || parsed.password || parsed.search || parsed.hash) return null;
      return { id: 'deepseek', label: 'DeepSeek 直连' };
    } catch (error) {
      return null;
    }
  }

  function endpoint(origin, kind) {
    const provider = providerForOrigin(origin);
    if (!provider) return '';
    const path = kind === 'vision' ? '/chat/completions' : kind === 'recipe' ? '/responses' : '/models';
    try { return new URL(path, `${String(origin).replace(/\/+$/, '')}/`).toString(); } catch (error) { return ''; }
  }

  function textParts(value) {
    if (typeof value === 'string') return [value];
    if (!Array.isArray(value)) return [];
    return value.flatMap(item => {
      if (typeof item === 'string') return [item];
      if (!item || typeof item !== 'object') return [];
      return typeof item.text === 'string' ? [item.text] : (typeof item.content === 'string' ? [item.content] : []);
    });
  }

  function parseModelJson(content, errorCode, errorMessage) {
    const text = textParts(content).join('').trim();
    if (!text) throw codedError(errorCode, errorMessage);
    const unfenced = text.replace(/^```(?:json)?\s*/i, '').replace(/\s*```$/, '').trim();
    try { return JSON.parse(unfenced); } catch (error) {
      const start = unfenced.indexOf('{');
      const end = unfenced.lastIndexOf('}');
      if (start >= 0 && end > start) {
        try { return JSON.parse(unfenced.slice(start, end + 1)); } catch (nestedError) { /* fall through */ }
      }
    }
    throw codedError(errorCode, errorMessage);
  }

  function extractChatContent(payload) {
    const content = payload?.choices?.[0]?.message?.content;
    if (content !== undefined) return content;
    throw codedError('DEEPSEEK_RESPONSE_INVALID', '视觉模型返回格式无法读取');
  }

  function extractResponsesText(payload) {
    const pieces = [];
    if (Array.isArray(payload?.output)) {
      payload.output.forEach(item => {
        if (!item || typeof item !== 'object') return;
        if (item.type === 'output_text' && typeof item.text === 'string') pieces.push(item.text);
        if (item.type !== 'message') return;
        pieces.push(...textParts(item.content));
      });
    }
    if (!pieces.length && typeof payload?.output_text === 'string') pieces.push(payload.output_text);
    if (!pieces.length) throw codedError('RECIPE_DISCOVERY_RESPONSE_INVALID', '菜谱搜索结果无法读取');
    return pieces.join('\n');
  }

  function candidateLabel(value) {
    if (typeof value === 'string' || typeof value === 'number') return cleanLabel(value);
    if (!value || typeof value !== 'object') return '';
    return cleanLabel(value.label || value.name || value.ingredient || value.food || value.title);
  }

  function normalizeVisionResponse(payload) {
    const parsed = typeof payload === 'string' || Array.isArray(payload)
      ? parseModelJson(payload, 'DEEPSEEK_RESPONSE_INVALID', '视觉模型返回格式无法读取')
      : payload;
    if (!parsed || typeof parsed !== 'object') return { candidates: [], ingredients: [], seasonings: [] };
    const names = key => (Array.isArray(parsed[key]) ? parsed[key].map(candidateLabel).filter(Boolean) : []);
    const ingredients = [...new Set(names('ingredients'))].slice(0, MAX_CANDIDATES);
    const seasonings = [...new Set(names('seasonings').concat(names('condiments')))].slice(0, MAX_CANDIDATES);
    const candidates = [...new Set(names('candidates').concat(ingredients, seasonings, names('objects'), names('items')))].slice(0, MAX_CANDIDATES);
    return { candidates, ingredients, seasonings };
  }

  function parseVisionResponse(payload) {
    return normalizeVisionResponse(parseModelJson(extractChatContent(payload), 'DEEPSEEK_RESPONSE_INVALID', '视觉模型返回格式无法读取'));
  }

  function asList(value, separators = /[、,，;；\n]/) {
    if (Array.isArray(value)) return value;
    if (typeof value === 'string') return value.split(separators).map(item => item.trim()).filter(Boolean);
    return [];
  }

  function firstValue(mapping, ...keys) {
    if (!mapping || typeof mapping !== 'object') return undefined;
    return keys.map(key => mapping[key]).find(value => value !== undefined && value !== null && value !== '');
  }

  function normalizeDirection(value, fallback = 'any') {
    const raw = cleanText(value, 32).toLowerCase();
    const aliases = {
      stirfry: 'stirfry', '炒菜': 'stirfry', '炒': 'stirfry',
      soup: 'soup', '做汤': 'soup', '汤': 'soup',
      quick: 'quick', '简餐': 'quick', '快手': 'quick',
      any: 'any', '不限': 'any', '其他': 'any'
    };
    return aliases[raw] || (['stirfry', 'soup', 'quick', 'any'].includes(fallback) ? fallback : 'any');
  }

  function ingredientName(value) {
    return cleanText(value, 64)
      .replace(/[（(][^（）()]{0,48}[）)]/g, '')
      .replace(/\s*(?:约|大约)?\s*[0-9]+(?:\.[0-9]+)?\s*(?:克|千克|公斤|g|kg|毫升|升|ml|l|个|只|颗|根|片|瓣|把|勺|汤匙|茶匙|包|袋|适量)\s*$/i, '')
      .trim().replace(/[ ：:，,、]+$/, '');
  }

  function normalizeSteps(value) {
    const raw = Array.isArray(value) ? value : (typeof value === 'string' ? value.split(/\n+/).filter(Boolean) : []);
    return raw.slice(0, MAX_STEPS).map((item, index) => {
      let name = '', action = '', completion = '';
      if (Array.isArray(item)) [name, action, completion] = item;
      else if (item && typeof item === 'object') {
        name = firstValue(item, 'name', 'title', 'stepName', 'label', '步骤名', '步骤名称', '标题', '名称') || '';
        action = firstValue(item, 'action', 'instruction', 'instructions', 'detail', '做法', '操作', '具体操作', '说明') || '';
        completion = firstValue(item, 'completion', 'done', 'target', 'standard', '标准', '完成标准', '判断标准') || '';
      } else action = item;
      action = cleanText(action, 220);
      if (!action) return null;
      return [cleanText(name, 48) || `步骤 ${index + 1}`, action, cleanText(completion, 180) || '达到个人可接受的状态后再继续。'];
    }).filter(Boolean);
  }

  function cleanUrl(value) {
    const text = cleanText(value, 512).replace(/[。；，,; )]}>"]+$/, '');
    if (!text) return '';
    const match = text.match(/https?:\/\/[^\s<>'"，。；,;）)\]}]+/i);
    try {
      const parsed = new URL(match ? match[0] : text);
      return ['http:', 'https:'].includes(parsed.protocol) && parsed.hostname ? parsed.toString() : '';
    } catch (error) { return ''; }
  }

  function normalizeSources(value) {
    const entries = Array.isArray(value) ? value : (value && typeof value === 'object' ? [value] : asList(value));
    return [...new Map(entries.map(item => {
      const title = item && typeof item === 'object' ? cleanText(firstValue(item, 'title', 'name', 'label', '标题', '名称', '来源名称') || '公开来源', 120) : '公开来源';
      const raw = item && typeof item === 'object' ? firstValue(item, 'url', 'link', 'href', 'source', '来源', '链接', 'text', 'description') : item;
      const url = cleanUrl(raw);
      return url ? [url, { title: title || '公开来源', url }] : null;
    }).filter(Boolean))].map(([, value]) => value).slice(0, 4);
  }

  function hashId(value) {
    let hash = 2166136261;
    for (let index = 0; index < value.length; index += 1) hash = Math.imul(hash ^ value.charCodeAt(index), 16777619);
    return (hash >>> 0).toString(16).padStart(8, '0');
  }

  function normalizeRecipe(item, index, query) {
    if (!item || typeof item !== 'object') return null;
    const name = cleanText(firstValue(item, 'name', 'title', 'dish', 'recipeName', '菜名', '菜品', '料理', '名称'), 80);
    const steps = normalizeSteps(firstValue(item, 'steps', 'instructions', 'recipeSteps', '做法', '步骤', '烹饪步骤'));
    const sources = normalizeSources(firstValue(item, 'sources', 'references', 'source', 'reference', '来源', '参考来源'));
    if (!name || !steps.length || !sources.length) return null;
    const requestedIngredients = (query.ingredients || []).map(value => cleanText(value, 32)).filter(Boolean);
    const explicitCore = firstValue(item, 'coreIngredients', 'requiredIngredients', '核心食材', '必备食材');
    const rawCore = asList(explicitCore).map(value => cleanText(value, 32)).filter(Boolean);
    const requested = new Set(requestedIngredients.map(value => ingredientName(value).toLowerCase()));
    const missing = rawCore.filter(value => !requested.has(ingredientName(value).toLowerCase()));
    const direction = normalizeDirection(firstValue(item, 'direction', 'category', 'type', '方向', '类别', '分类'), query.direction || 'any');
    return {
      id: `web-${hashId(`${name}|${direction}|${sources[0].url}`)}`,
      name,
      direction,
      time: cleanText(firstValue(item, 'time', 'estimatedTime', '耗时', '时间', '预计时间') || '时间以实际情况为准', 48),
      reason: cleanText(firstValue(item, 'reason', 'matchReason', 'summary', '适配理由', '说明', '匹配') || '根据已确认食材整理', 120),
      optional: cleanText(firstValue(item, 'optional', 'optionalIngredients', 'extras', '可选', '可选食材', '配料') || '可按口味调整', 140),
      target: cleanText(firstValue(item, 'target', 'result', 'doneWhen', '目标', '完成标准', '成品标准', '结果') || '达到个人可接受的熟度和口感', 220),
      coreIngredients: requestedIngredients,
      missingIngredients: missing,
      steps,
      safetyNotes: asList(firstValue(item, 'safetyNotes', 'safety', 'safetyTips', '安全提醒', '注意事项')).map(value => cleanText(value, 160)).filter(Boolean).slice(0, 4),
      sources,
      sourceStatus: 'external_draft',
      draftLabel: 'AI 整理草稿',
      retrievedAt: new Date().toISOString()
    };
  }

  function parseRecipeResponse(payload, query = {}) {
    if (payload?.status === 'failed' || payload?.status === 'incomplete') {
      throw codedError('RECIPE_DISCOVERY_RESPONSE_INCOMPLETE', '菜谱搜索没有完整返回，请稍后重试');
    }
    const parsed = payload && payload.recipes ? payload : parseModelJson(extractResponsesText(payload), 'RECIPE_DISCOVERY_RESPONSE_INVALID', '菜谱搜索结果无法读取');
    let raw = Array.isArray(parsed) ? parsed : firstValue(parsed, 'recipes', 'results', 'items', '方案', '菜谱', '菜品', '结果');
    if (raw === undefined && parsed && typeof parsed === 'object' && firstValue(parsed, 'name', 'title', '菜名', '菜品', '料理', '名称') && firstValue(parsed, 'steps', 'instructions', '做法', '步骤', '烹饪步骤')) raw = [parsed];
    const entries = Array.isArray(raw) ? raw : (raw && typeof raw === 'object' ? [raw] : []);
    const recipes = entries.slice(0, MAX_RECIPES).map((item, index) => normalizeRecipe(item, index, query)).filter(Boolean);
    if (!recipes.length) throw codedError('RECIPE_DISCOVERY_NO_RESULTS', '没有找到带可靠来源的可用菜谱');
    return { recipes, status: 'draft', source: 'web_search', model: RECIPE_MODEL, query: { ingredients: [...(query.ingredients || [])], direction: query.direction || 'any', locale: query.locale || 'zh-CN' } };
  }

  async function readResponsePayload(response) {
    let payload = null;
    try { payload = await response.json(); } catch (error) { /* handled below */ }
    if (!response?.ok) {
      const upstream = payload?.error;
      const code = typeof upstream === 'string' ? upstream : upstream?.code;
      const message = payload?.message || (typeof upstream === 'string' ? upstream : upstream?.message);
      const normalizedCode = [401, 403].includes(Number(response?.status)) || /(?:invalid|auth|api.?key)/i.test(String(code || ''))
        ? 'DEEPSEEK_API_KEY_INVALID'
        : (code || 'AI_UPSTREAM_ERROR');
      throw codedError(normalizedCode, message || `AI 服务返回错误（HTTP ${response?.status || 0}）`, { status: response?.status || 0 });
    }
    if (!payload || typeof payload !== 'object') throw codedError('DEEPSEEK_RESPONSE_INVALID', 'AI 返回格式无法读取');
    return payload;
  }

  async function postJson(url, body, options = {}) {
    const fetchImpl = options.fetchImpl || global.fetch?.bind(global);
    if (!fetchImpl) throw codedError('FETCH_UNAVAILABLE', '当前设备暂时无法连接 AI');
    const headers = { ...(options.headers || {}), 'Content-Type': 'application/json', Accept: 'application/json' };
    if (!headers.Authorization && options.apiKey) headers.Authorization = `Bearer ${String(options.apiKey).trim()}`;
    try {
      const response = await fetchImpl(url, {
        method: 'POST',
        headers,
        body: JSON.stringify(body),
        signal: options.signal
      });
      return await readResponsePayload(response);
    } catch (error) {
      if (error?.code) throw error;
      if (error?.name === 'AbortError') throw error;
      throw codedError('AI_NETWORK_BLOCKED', '当前环境无法直连 AI 服务', { cause: error });
    }
  }

  function buildVisionRequest({ dataUrl, locale = 'zh-CN' } = {}) {
    return {
      model: VISION_MODEL,
      messages: [{ role: 'user', content: [
        { type: 'text', text: `请识别这张图片中清晰可见、适合家庭烹饪的食材和调料。不要猜测看不清或不存在的对象，不要把碗、刀、桌面等厨具和背景列为食材。只返回 JSON，不要 Markdown 或解释文字。格式必须是 {"ingredients":["食材"],"seasonings":["调料"],"candidates":["所有可确认对象"]}。无法确认时返回空数组。语言：${locale}` },
        { type: 'image_url', image_url: { url: dataUrl, detail: 'low' } }
      ] }],
      response_format: { type: 'json_object' },
      thinking: { type: 'disabled' },
      temperature: 0.1,
      max_tokens: 512
    };
  }

  function buildRecipeRequest({ ingredients = [], direction = 'any', locale = 'zh-CN' } = {}) {
    const outputShape = { recipes: [{ name: '', direction: 'stirfry|soup|quick|any', time: '', reason: '', optional: '', target: '', coreIngredients: [''], steps: [{ name: '', action: '', completion: '' }], safetyNotes: [''], sources: [{ title: '', url: 'https://...' }] }] };
    const instructions = '你是 Food-Cook 的菜谱资料整理助手。你必须使用 web_search 搜索公开网页，只整理与用户已确认食材相关、适合家庭烹饪的菜谱草稿。不要编造来源，不要整段复制网页，不要把搜索结果直接当成已验证知识。最终只输出 JSON，不要 Markdown 或解释文字。JSON 字段名必须严格使用 ASCII 英文，不得翻译成中文：recipes、name、direction、time、reason、optional、target、coreIngredients、steps、safetyNotes、sources；步骤字段必须使用 name、action、completion。每个菜谱必须提供 3 到 8 个可执行步骤、每步的完成标准，以及至少一个可访问的公开来源 URL。如果搜索不到可靠来源，返回 {"recipes":[]}。';
    const input = `已确认食材：${ingredients.join('、')}\n料理方向：${direction}\n语言：${locale}\n请返回最多 3 个不同方案。只返回模板中的英文 JSON 字段，不要改名。JSON 格式：${JSON.stringify(outputShape)}`;
    return {
      model: RECIPE_MODEL,
      instructions,
      input,
      tools: [{ type: 'web_search' }],
      tool_choice: { type: 'web_search' },
      text: { format: { type: 'json_object' } },
      reasoning: { effort: 'low' },
      temperature: 0.2,
      max_output_tokens: 3600
    };
  }

  function readFileAsDataUrl(file) {
    return new Promise((resolve, reject) => {
      if (!global.FileReader) return reject(codedError('FETCH_UNAVAILABLE', '当前设备无法读取图片'));
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result || ''));
      reader.onerror = () => reject(codedError('IMAGE_READ_FAILED', '无法读取图片'));
      reader.readAsDataURL(file);
    });
  }

  async function recognize(file, options = {}) {
    if (!file || !String(file.type || '').startsWith('image/')) throw codedError('IMAGE_FILE_REQUIRED', '请选择图片文件');
    const dataUrl = await readFileAsDataUrl(file);
    const controller = typeof AbortController === 'function' ? new AbortController() : null;
    const timeoutMs = Number.isFinite(Number(options.timeoutMs)) ? Number(options.timeoutMs) : 45000;
    const timeout = controller ? global.setTimeout(() => controller.abort(), timeoutMs) : null;
    const forwardAbort = () => controller?.abort();
    if (controller && options.signal) {
      if (options.signal.aborted) controller.abort();
      else options.signal.addEventListener?.('abort', forwardAbort, { once: true });
    }
    try {
      const payload = await postJson(options.endpoint || '', buildVisionRequest({ dataUrl, locale: options.locale || 'zh-CN' }), { ...options, signal: controller?.signal || options.signal });
      const parsed = parseVisionResponse(payload);
      if (!parsed.candidates.length) throw codedError('VISION_NO_CANDIDATES', '没有识别到可确认的食材或调料');
      return { candidates: parsed.candidates, ingredients: parsed.ingredients, seasonings: parsed.seasonings, model: VISION_MODEL };
    } catch (error) {
      if (error?.name === 'AbortError') throw codedError('VISION_TIMEOUT', '图片识别等待时间有点长，可以直接输入食材');
      throw error;
    } finally {
      if (timeout) global.clearTimeout(timeout);
      options.signal?.removeEventListener?.('abort', forwardAbort);
    }
  }

  async function discoverRecipes(options = {}) {
    const query = { ingredients: options.ingredients || [], direction: options.direction || 'any', locale: options.locale || 'zh-CN' };
    const payload = await postJson(options.endpoint || '', buildRecipeRequest(query), options);
    return parseRecipeResponse(payload, query);
  }

  global.FoodCookAIDirect = Object.freeze({
    VISION_MODEL,
    RECIPE_MODEL,
    providerForOrigin,
    endpoint,
    parseVisionResponse,
    parseRecipeResponse,
    buildVisionRequest,
    buildRecipeRequest,
    recognize,
    discoverRecipes
  });
})(window);
