/*
 * Food-Cook local data backup adapter (prototype)
 *
 * The production app should move this boundary into the local domain package.
 * This adapter deliberately only touches durable Food-Cook keys.  Session
 * hand-off keys, API keys, and unrelated site storage never enter a backup.
 */
(function attachFoodCookLocalBackup(global) {
  'use strict';

  const FORMAT = 'food-cook-local-backup';
  const VERSION = 1;
  const PERSISTENT_KEY_PATTERNS = [
    /^food-cook:recipe-drafts$/,
    /^food-cook:recipe-discovery-history$/,
    /^food-cook:personal-records$/,
    /^food-cook:voice-preference$/,
    /^food-cook:p03:draft:/
  ];

  function clone(value) {
    return value === undefined ? undefined : JSON.parse(JSON.stringify(value));
  }

  function isPersistentKey(key) {
    return PERSISTENT_KEY_PATTERNS.some(pattern => pattern.test(String(key || '')));
  }

  function parseStoredValue(raw) {
    try {
      return { ok: true, value: JSON.parse(raw) };
    } catch (error) {
      return { ok: false, value: null, error };
    }
  }

  function storageKeys(storage) {
    const keys = [];
    for (let index = 0; index < (storage?.length || 0); index += 1) {
      const key = storage.key(index);
      if (isPersistentKey(key)) keys.push(key);
    }
    return keys.sort();
  }

  function collect(storage = global.FoodCookStorage || global.localStorage) {
    const entries = [];
    const errors = [];
    storageKeys(storage).forEach(key => {
      const parsed = parseStoredValue(storage.getItem(key));
      if (!parsed.ok) {
        errors.push({ key, code: 'BACKUP_VALUE_INVALID' });
        return;
      }
      entries.push({ key, value: clone(parsed.value) });
    });
    return {
      format: FORMAT,
      version: VERSION,
      schemaVersion: Number(global.FoodCookDataContract?.SCHEMA_VERSION || 1),
      app: 'Food-Cook',
      exportedAt: new Date().toISOString(),
      entries,
      errors
    };
  }

  function validate(input) {
    let backup = input;
    if (typeof input === 'string') {
      try { backup = JSON.parse(input); } catch (error) { return { ok: false, code: 'BACKUP_JSON_INVALID', message: '备份文件不是有效的 JSON。' }; }
    }
    if (!backup || typeof backup !== 'object' || Array.isArray(backup)) {
      return { ok: false, code: 'BACKUP_SHAPE_INVALID', message: '备份文件格式无法读取。' };
    }
    if (backup.format !== FORMAT) {
      return { ok: false, code: 'BACKUP_FORMAT_UNSUPPORTED', message: '这不是 Food-Cook 的本地备份文件。' };
    }
    if (Number(backup.version) !== VERSION) {
      return { ok: false, code: 'BACKUP_VERSION_UNSUPPORTED', message: `备份版本 ${backup.version || '未知'} 暂不支持。` };
    }
    if (!Array.isArray(backup.entries)) {
      return { ok: false, code: 'BACKUP_ENTRIES_INVALID', message: '备份文件缺少可导入的数据。' };
    }
    const entries = [];
    const invalidKeys = [];
    backup.entries.forEach(entry => {
      const key = String(entry?.key || '');
      if (!isPersistentKey(key) || !Object.prototype.hasOwnProperty.call(entry || {}, 'value')) {
        invalidKeys.push(key || '(空 key)');
        return;
      }
      entries.push({ key, value: clone(entry.value) });
    });
    if (!entries.length && invalidKeys.length) {
      return { ok: false, code: 'BACKUP_NO_SUPPORTED_ENTRIES', message: '备份中没有可识别的 Food-Cook 数据。' };
    }
    return { ok: true, backup: { ...backup, entries }, invalidKeys };
  }

  function listValue(value) {
    if (Array.isArray(value)) return value;
    if (Array.isArray(value?.records)) return value.records;
    return [];
  }

  function timestampOf(value) {
    const raw = value?.updatedAt || value?.savedAt || value?.createdAt || value?.searchedAt;
    const time = raw ? Date.parse(raw) : NaN;
    return Number.isFinite(time) ? time : 0;
  }

  function identityOf(value, category) {
    if (!value || typeof value !== 'object') return '';
    if (category === 'personal') {
      return String(value.id || [value.date, value.mealSlot || value.meal, value.dish].join('|')).trim();
    }
    return String(value.id || value.recipeId || '').trim();
  }

  function mergeList(existingValue, incomingValue, category) {
    const existing = listValue(existingValue).map(clone);
    const incoming = listValue(incomingValue).map(clone);
    const result = [];
    const indexByIdentity = new Map();
    const append = value => {
      const identity = identityOf(value, category);
      if (!identity || !indexByIdentity.has(identity)) {
        indexByIdentity.set(identity || `anonymous-${result.length}`, result.length);
        result.push(value);
        return;
      }
      const index = indexByIdentity.get(identity);
      if (timestampOf(value) >= timestampOf(result[index])) result[index] = value;
    };
    existing.forEach(append);
    incoming.forEach(append);
    return {
      schemaVersion: Number(global.FoodCookDataContract?.SCHEMA_VERSION || 1),
      records: result.slice(0, 100)
    };
  }

  function mergeDraft(existingValue, incomingValue) {
    if (!existingValue || typeof existingValue !== 'object') return clone(incomingValue);
    if (!incomingValue || typeof incomingValue !== 'object') return clone(existingValue);
    return Number(incomingValue.savedAt || 0) >= Number(existingValue.savedAt || 0)
      ? clone(incomingValue)
      : clone(existingValue);
  }

  function mergeValue(key, existingValue, incomingValue) {
    if (key === 'food-cook:personal-records') return mergeList(existingValue, incomingValue, 'personal');
    if (key === 'food-cook:recipe-drafts') return mergeList(existingValue, incomingValue, 'recipe');
    if (key === 'food-cook:recipe-discovery-history') return mergeList(existingValue, incomingValue, 'discovery');
    if (key.startsWith('food-cook:p03:draft:')) return mergeDraft(existingValue, incomingValue);
    if (key === 'food-cook:voice-preference') return clone(incomingValue);
    return clone(incomingValue);
  }

  function importBackup(input, storage = global.FoodCookStorage || global.localStorage) {
    const checked = validate(input);
    if (!checked.ok) return { ...checked, imported: 0, updated: 0, skipped: 0 };
    const writtenKeys = [];
    const errors = [];
    checked.backup.entries.forEach(entry => {
      try {
        const existingRaw = storage.getItem(entry.key);
        const existing = existingRaw === null ? null : parseStoredValue(existingRaw).value;
        const merged = mergeValue(entry.key, existing, entry.value);
        storage.setItem(entry.key, JSON.stringify(merged));
        writtenKeys.push(entry.key);
      } catch (error) {
        errors.push({ key: entry.key, code: 'BACKUP_IMPORT_WRITE_FAILED' });
      }
    });
    return {
      ok: errors.length === 0,
      imported: writtenKeys.length,
      updated: writtenKeys.length,
      skipped: checked.invalidKeys.length,
      writtenKeys,
      invalidKeys: checked.invalidKeys,
      errors
    };
  }

  function download(storage = global.FoodCookStorage || global.localStorage, filename = '') {
    const backup = collect(storage);
    const stamp = backup.exportedAt.slice(0, 10);
    const name = filename || `food-cook-backup-${stamp}.json`;
    const blob = new Blob([JSON.stringify(backup, null, 2)], { type: 'application/json;charset=utf-8' });
    const url = global.URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = name;
    anchor.click();
    global.setTimeout(() => global.URL.revokeObjectURL(url), 0);
    return backup;
  }

  global.FoodCookLocalBackup = Object.freeze({
    FORMAT,
    VERSION,
    isPersistentKey,
    collect,
    validate,
    importBackup,
    download
  });
})(window);
