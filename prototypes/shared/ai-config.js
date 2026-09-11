(function attachFoodCookAIConfig(global) {
  'use strict';

  const STORAGE_KEY = 'food-cook:ai-config';
  const DEFAULTS = Object.freeze({
    serviceOrigin: '',
    apiKey: ''
  });

  function asText(value) {
    return typeof value === 'string' ? value.trim() : '';
  }

  function normalizeOrigin(value) {
    const raw = asText(value);
    if (!raw) return '';
    if (raw.startsWith('/')) return raw.replace(/\/+$/, '') || '/';
    try {
      const parsed = new URL(raw);
      if (!['http:', 'https:'].includes(parsed.protocol) || parsed.username || parsed.password || parsed.search || parsed.hash) return '';
      return parsed.toString().replace(/\/+$/, '');
    } catch (error) {
      return '';
    }
  }

  function normalize(input = {}) {
    const source = input && typeof input === 'object' ? input : {};
    return {
      serviceOrigin: normalizeOrigin(source.serviceOrigin),
      apiKey: asText(source.apiKey).slice(0, 512)
    };
  }

  function provider(config) {
    const current = normalize(config);
    if (!current.serviceOrigin) return 'none';
    try {
      const parsed = new URL(current.serviceOrigin);
      return parsed.protocol === 'https:' && parsed.hostname.toLowerCase() === 'api.deepseek.com' && !parsed.username && !parsed.password && !parsed.search && !parsed.hash
        ? 'deepseek'
        : 'compatible';
    } catch (error) {
      return 'compatible';
    }
  }

  function read(storage = global.localStorage) {
    try {
      const parsed = JSON.parse(storage.getItem(STORAGE_KEY) || 'null');
      return normalize({ ...DEFAULTS, ...(parsed && typeof parsed === 'object' ? parsed : {}) });
    } catch (error) {
      return { ...DEFAULTS };
    }
  }

  function save(input, storage = global.localStorage) {
    const config = normalize(input);
    try {
      if (config.serviceOrigin || config.apiKey) storage.setItem(STORAGE_KEY, JSON.stringify(config));
      else storage.removeItem(STORAGE_KEY);
    } catch (error) {
      // The caller can still use the normalized in-memory value for this page.
    }
    return config;
  }

  function clear(storage = global.localStorage) {
    try { storage.removeItem(STORAGE_KEY); } catch (error) { /* storage unavailable */ }
    return { ...DEFAULTS };
  }

  function endpoint(config, kind) {
    const current = normalize(config);
    if (!current.serviceOrigin) return '';
    const directPath = kind === 'vision' ? '/chat/completions' : kind === 'recipe' ? '/responses' : kind === 'health' ? '/models' : '';
    const path = provider(current) === 'deepseek' && directPath
      ? directPath
      : kind === 'vision' ? '/api/vision' : '/api/recipe-discovery';
    if (current.serviceOrigin.startsWith('/')) {
      const prefix = current.serviceOrigin === '/' ? '' : current.serviceOrigin;
      return `${prefix}${path}`;
    }
    return new URL(path, `${current.serviceOrigin}/`).toString();
  }

  function headers(config) {
    const current = normalize(config);
    return current.apiKey ? { Authorization: `Bearer ${current.apiKey}` } : {};
  }

  function maskKey(value) {
    const key = asText(value);
    if (!key) return '';
    if (key.length <= 8) return '••••••••';
    return `${key.slice(0, 4)}••••${key.slice(-4)}`;
  }

  function hasSavedConfig(config = read()) {
    const current = normalize(config);
    return Boolean(current.serviceOrigin || current.apiKey);
  }

  global.FoodCookAIConfig = Object.freeze({
    STORAGE_KEY,
    DEFAULTS,
    normalize,
    read,
    save,
    clear,
    provider,
    endpoint,
    headers,
    maskKey,
    hasSavedConfig
  });
})(window);
