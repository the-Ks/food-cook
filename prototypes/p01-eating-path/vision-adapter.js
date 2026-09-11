(function attachFoodCookVision(global) {
  const MAX_CANDIDATES = 12;

  function cleanLabel(value) {
    const raw = String(value ?? '').trim();
    if (/[<>]/.test(raw)) return '';
    return raw
      .replace(/\s+/g, ' ')
      .trim()
      .slice(0, 32);
  }

  function labelFromCandidate(candidate) {
    if (typeof candidate === 'string' || typeof candidate === 'number') return cleanLabel(candidate);
    if (!candidate || typeof candidate !== 'object') return '';
    return cleanLabel(candidate.label || candidate.name || candidate.ingredient || candidate.food || candidate.title);
  }

  function normalizeResponse(payload) {
    if (!payload || typeof payload !== 'object') return [];
    const collections = [
      payload.ingredients,
      payload.candidates,
      payload.labels,
      payload.objects,
      payload.items,
      payload.results
    ];
    const labels = collections
      .flatMap(value => Array.isArray(value) ? value : [])
      .map(labelFromCandidate)
      .filter(label => label.length >= 1 && label.length <= 32);
    return [...new Set(labels)].slice(0, MAX_CANDIDATES);
  }

  async function recognize(file, options = {}) {
    const endpoint = String(options.endpoint || '').trim();
    if (!endpoint) {
      const error = new Error('VISION_ENDPOINT_MISSING');
      error.code = 'VISION_ENDPOINT_MISSING';
      throw error;
    }
    if (!file || !String(file.type || '').startsWith('image/')) {
      const error = new Error('IMAGE_FILE_REQUIRED');
      error.code = 'IMAGE_FILE_REQUIRED';
      throw error;
    }
    const fetchImpl = options.fetchImpl || global.fetch?.bind(global);
    if (!fetchImpl) {
      const error = new Error('FETCH_UNAVAILABLE');
      error.code = 'FETCH_UNAVAILABLE';
      throw error;
    }

    const controller = typeof AbortController === 'function' ? new AbortController() : null;
    const timeoutMs = Number.isFinite(Number(options.timeoutMs)) ? Number(options.timeoutMs) : 45000;
    const timeout = controller ? global.setTimeout(() => controller.abort(), timeoutMs) : null;
    try {
      const body = new FormData();
      body.append('image', file, file.name || 'ingredient.jpg');
      body.append('locale', 'zh-CN');
      const response = await fetchImpl(endpoint, {
        method: 'POST',
        body,
        signal: controller?.signal,
        headers: options.headers || undefined
      });
      let payload = null;
      try {
        payload = await response.json();
      } catch (parseError) {
        payload = null;
      }
      if (!response?.ok) {
        const upstreamCode = cleanLabel(payload?.error);
        const error = new Error(payload?.message || `VISION_HTTP_${response?.status || 0}`);
        error.code = upstreamCode || 'VISION_HTTP_ERROR';
        error.status = response?.status || 0;
        throw error;
      }
      const candidates = normalizeResponse(payload);
      if (!candidates.length) {
        const error = new Error('VISION_NO_CANDIDATES');
        error.code = 'VISION_NO_CANDIDATES';
        throw error;
      }
      return { candidates };
    } catch (error) {
      if (error?.name === 'AbortError') {
        const timeoutError = new Error('VISION_TIMEOUT');
        timeoutError.code = 'VISION_TIMEOUT';
        throw timeoutError;
      }
      throw error;
    } finally {
      if (timeout) global.clearTimeout(timeout);
    }
  }

  global.FoodCookVision = { normalizeResponse, recognize };
})(window);
