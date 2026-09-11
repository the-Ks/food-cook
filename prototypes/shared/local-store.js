(function attachLocalStore(global) {
  'use strict';
  const allowed = key => /^food-cook:(recipe-drafts|recipe-discovery-history|personal-records|voice-preference)$/.test(key)
    || key.startsWith('food-cook:p03:draft:');
  const JOURNAL = 'food-cook:store-pending-v1';

  function create({ legacy, native, notify = () => {} }) {
    let values = new Map();
    let revision = 0;
    // Keep the synchronous Storage-shaped API usable during bootstrap. Native
    // pages can render the legacy snapshot while SQLite migration completes;
    // the ready promise remains available for callers that need strict timing.
    let initialized = true;
    let chain = Promise.resolve();
    const keys = () => Array.from({ length: legacy.length }, (_, i) => legacy.key(i)).filter(key => key && allowed(key));
    if (native) keys().forEach(key => values.set(key, legacy.getItem(key)));
    function journal() {
      const raw = legacy.getItem(JOURNAL);
      const result = raw === null ? {} : JSON.parse(raw);
      if (!result || typeof result !== 'object' || Array.isArray(result)) throw new Error('Pending changes cannot be read');
      for (const [key, op] of Object.entries(result)) {
        if (!allowed(key) || op.key !== key || !Number.isSafeInteger(op.revision) || op.revision <= 0
          || !(op.value === null || typeof op.value === 'string')) throw new Error('Invalid pending changes');
      }
      return result;
    }
    function storeJournal(pending) {
      if (Object.keys(pending).length) legacy.setItem(JOURNAL, JSON.stringify(pending));
      else legacy.removeItem(JOURNAL);
    }
    function flush() {
      if (!native) return Promise.resolve();
      const task = chain.catch(() => {}).then(async () => {
        const pending = journal();
        const operations = Object.values(pending);
        if (!operations.length) return;
        await native.commit({ operations });
        const current = journal();
        for (const op of operations) {
          if (current[op.key]?.revision === op.revision) delete current[op.key];
        }
        storeJournal(current);
      });
      chain = task;
      task.catch(() => notify('暂未完成保存，更改已保留，请稍后重试。'));
      return task;
    }
    const ready = native ? (async () => {
      const original = Object.fromEntries(keys().map(key => [key, legacy.getItem(key)]));
      const snapshot = await native.initialize({ legacy: original });
      values = new Map(Object.entries(snapshot.values));
      revision = snapshot.revision || 0;
      for (const op of Object.values(journal())) {
        revision = Math.max(revision, op.revision);
        if (op.value === null) values.delete(op.key); else values.set(op.key, op.value);
      }
      // Replay crash-interrupted writes before exposing data to any page.
      await flush();
      // A committed migration is the only point where the old copies are removed.
      for (const [key, raw] of Object.entries(original)) {
        if (legacy.getItem(key) === raw) legacy.removeItem(key);
      }
      initialized = true;
    })() : Promise.resolve();
    // The page bootstrap owns the visible startup failure message.
    ready.catch(() => {});
    function assertReady() { if (!initialized) throw new Error('Local store is not ready'); }
    function write(key, value) {
      assertReady();
      if (!allowed(key)) throw new Error('Unsupported persistent key');
      if (!native) {
        if (value === null) legacy.removeItem(key); else legacy.setItem(key, value);
        return;
      }
      const pending = journal();
      revision = Math.max(revision + 1, Date.now() * 1000, ...Object.values(pending).map(op => op.revision + 1));
      pending[key] = { key, value, revision };
      // The durable outbox precedes both the UI cache and the asynchronous SQL write.
      // Storage-quota failure throws instead of reporting a successful save.
      storeJournal(pending);
      if (value === null) values.delete(key); else values.set(key, value);
      void flush();
    }
    return Object.freeze({
      ready, flush, backend: native ? 'sqlite' : 'browser',
      get length() { assertReady(); return native ? values.size : keys().length; },
      key(index) { assertReady(); return (native ? [...values.keys()] : keys())[index] ?? null; },
      getItem(key) { assertReady(); return native ? values.get(key) ?? null : legacy.getItem(key); },
      setItem(key, value) { write(String(key), String(value)); },
      removeItem(key) { write(String(key), null); }
    });
  }
  global.FoodCookCreateStore = create;
  const native = global.Capacitor?.getPlatform?.() === 'android'
    ? global.Capacitor.registerPlugin('LocalStore') : null;
  global.FoodCookStorage = create({ legacy: global.localStorage, native,
    notify: message => global.FoodCookMotion?.notify?.(message) });
  global.addEventListener?.('pageshow', () => global.FoodCookStorage.ready.then(() => global.FoodCookStorage.flush()).catch(() => {}));
})(window);
