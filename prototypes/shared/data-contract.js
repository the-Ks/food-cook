/*
 * Food-Cook shared data contract (prototype adapter)
 *
 * The pages in this folder are intentionally small, self-contained HTML
 * prototypes.  This file keeps the cross-page domain shape in one place while
 * preserving the legacy fields that the prototypes already render.  The
 * production implementation should move the same contract to the domain
 * package and validate it at the API boundary.
 */
(function attachFoodCookDataContract(global) {
  'use strict';

  const SCHEMA_VERSION = 1;
  const hasOwn = (value, key) => Object.prototype.hasOwnProperty.call(value || {}, key);
  const asText = (value, fallback = '') => value === null || value === undefined ? fallback : String(value);
  const clone = value => value === undefined ? undefined : JSON.parse(JSON.stringify(value));
  const unique = values => [...new Set((Array.isArray(values) ? values : []).filter(Boolean))];

  function normalizeRangeText(value) {
    return asText(value).trim()
      .replace(/\s*(?:~|-|至|到|—|–)\s*/g, '～')
      .replace(/\s+/g, '');
  }

  function splitQuantity(value) {
    const match = asText(value).trim().match(/^([0-9]+(?:\.[0-9]+)?)(.*)$/);
    return match ? { value: match[1], unit: match[2] || '' } : { value: '', unit: '' };
  }

  function normalizeMeasurement(input, options = {}) {
    const source = input && typeof input === 'object'
      ? input
      : (typeof input === 'string' || typeof input === 'number' ? { raw: input } : {});
    const explicitKind = asText(source.kind).trim();
    // `original` is provenance, not the current value: a user may have
    // changed `value` after recognition.  Prefer the current display/value
    // when normalizing so a manual quantity change is never lost.
    const raw = asText(
      source.display ?? source.value ?? source.raw ?? source.original,
      ''
    ).trim();
    const rangeRaw = normalizeRangeText(raw);
    const rangeMatch = rangeRaw.match(/^(.+?)～(.+)$/);
    let kind = explicitKind;
    let value = hasOwn(source, 'value') && source.value !== null ? asText(source.value).trim() : '';
    let min = hasOwn(source, 'min') && source.min !== null ? asText(source.min).trim() : '';
    let max = hasOwn(source, 'max') && source.max !== null ? asText(source.max).trim() : '';
    let unit = asText(source.unit).trim();
    let display = asText(source.display).trim();

    if (!kind) {
      if (options.optional && !raw) kind = 'optional';
      else if (!raw || raw === '待确认') kind = 'custom';
      else if (rangeMatch) kind = 'range';
      else if (/^(?:数量可选|可选|适量)$/.test(raw)) kind = 'optional';
      else kind = 'single';
    }

    if (kind === 'range') {
      if ((!min || !max) && rangeMatch) {
        const left = splitQuantity(rangeMatch[1]);
        const right = splitQuantity(rangeMatch[2]);
        min = min || left.value;
        max = max || right.value;
        unit = unit || right.unit || left.unit;
      }
      display = display || (min && max ? `${min}～${max}${unit}` : rangeRaw);
      value = '';
    } else if (kind === 'single') {
      if (!value && raw) value = splitQuantity(raw).value || raw;
      if (!unit && raw) unit = splitQuantity(raw).unit;
      display = display || (value ? `${value}${unit}` : raw || '');
      min = '';
      max = '';
    } else if (kind === 'optional') {
      value = '';
      min = '';
      max = '';
      display = display || (raw && raw !== '数量可选' ? raw : '数量可选');
    } else {
      // `custom` deliberately keeps the author's expression intact.  This is
      // where “1～3个”、比例和设备特例 live until a future numeric model is
      // introduced.
      display = display || raw;
    }

    return {
      kind: ['single', 'range', 'custom', 'optional'].includes(kind) ? kind : 'custom',
      value: value || null,
      min: min || null,
      max: max || null,
      unit: unit || null,
      display,
      original: asText(source.original ?? source.raw ?? raw, '').trim() || null,
      legacyMode: asText(source.mode).trim() || null,
      manual: source.manual === true,
      inferred: source.inferred === true,
      valuesByMode: clone(source.valuesByMode || {})
    };
  }

  function objectKeyFor(item) {
    if (!item || typeof item !== 'object') return '';
    return asText(item.objectKey || item.key || item.poolItemKey || (
      item.sourceType && item.sourceId ? `${item.sourceType}:${item.sourceId}` : item.id
    )).trim();
  }

  function normalizeRecipeObject(item) {
    const source = item && typeof item === 'object' ? item : {};
    const sourceType = asText(source.sourceType || source.type, 'ingredient').trim();
    const sourceId = asText(source.sourceId || source.id, '').trim();
    const key = objectKeyFor(source) || (sourceType && sourceId ? `${sourceType}:${sourceId}` : '');
    const optional = sourceType === 'ingredient' && sourceId === 'water';
    return {
      schemaVersion: SCHEMA_VERSION,
      objectKey: key,
      id: asText(source.id || key).trim() || key,
      sourceType,
      sourceId,
      label: asText(source.label || source.name, key).trim(),
      hint: asText(source.hint).trim(),
      measurement: normalizeMeasurement(source.measurementSpec || source.measurement, { optional }),
      originalText: asText(source.originalText || source.sourceText || source.label, '').trim(),
      confidence: source.confidence ?? null,
      provenance: clone(source.provenance || null)
    };
  }

  function canonicalStepId(id, fallbackIndex = 0) {
    const raw = asText(id).trim() || `step-${fallbackIndex + 1}`;
    return raw.startsWith('step-') ? raw : `step-${raw}`;
  }

  function canonicalDependencyId(id) {
    const raw = asText(id).trim();
    if (!raw) return '';
    return raw.startsWith('step-') ? raw : `step-${raw}`;
  }

  function normalizeObjectRef(item) {
    const source = item && typeof item === 'object' ? item : {};
    const key = objectKeyFor(source);
    const sourceType = asText(source.sourceType).trim();
    const sourceId = asText(source.sourceId).trim();
    return {
      objectKey: key,
      sourceType,
      sourceId,
      label: asText(source.label).trim(),
      role: asText(source.role).trim() || null,
      measurement: normalizeMeasurement(source.measurementSpec || source.measurement, {
        optional: sourceType === 'ingredient' && sourceId === 'water'
      })
    };
  }

  function normalizeTutorialStep(step, index = 0) {
    const source = step && typeof step === 'object' ? step : {};
    const id = canonicalStepId(source.stepId || source.id, index);
    const legacyDependencies = source.dependsOnStepIds || source.dependsOn || [];
    const objectRefs = (Array.isArray(source.objectRefs) ? source.objectRefs : (source.items || []))
      .map(normalizeObjectRef)
      .filter(ref => ref.objectKey);
    return {
      schemaVersion: SCHEMA_VERSION,
      id,
      legacyId: asText(source.legacyId || source.id).trim() || id,
      groupId: asText(source.groupId).trim() || null,
      order: Number.isFinite(Number(source.order)) ? Number(source.order) : index + 1,
      dependsOn: unique(legacyDependencies.map(canonicalDependencyId).filter(dep => dep && dep !== id)),
      title: asText(source.title || source.label, `第 ${index + 1} 步`).trim(),
      instructions: asText(source.instructions || source.detail || source.notes).trim(),
      detail: asText(source.detail || source.instructions || source.notes).trim(),
      notes: asText(source.notes || source.detail || source.instructions).trim(),
      doneWhen: asText(source.doneWhen || source.target).trim(),
      objectRefs,
      media: Array.isArray(source.media) ? clone(source.media) : [],
      referenceStepId: asText(source.referenceStepId).trim() || null,
      template: asText(source.template || source.type).trim() || 'custom',
      source: asText(source.source).trim() || null,
      cachedAt: asText(source.cachedAt).trim() || null
    };
  }

  function normalizeImprovementDiff(diff) {
    const source = diff && typeof diff === 'object' ? diff : {};
    return {
      schemaVersion: SCHEMA_VERSION,
      id: asText(source.id).trim() || null,
      kind: asText(source.kind).trim() || 'text',
      targetId: asText(source.targetId || source.stepId || source.objectKey).trim() || null,
      field: asText(source.field).trim() || null,
      objectKey: asText(source.objectKey).trim() || null,
      before: source.before ?? null,
      after: source.after ?? null,
      summary: asText(source.summary).trim(),
      confirmed: source.confirmed !== false
    };
  }

  function mapSteps(steps) {
    return (Array.isArray(steps) ? steps : []).map((step, index) => normalizeTutorialStep(step, index));
  }

  function mapObjects(objects) {
    const byKey = new Map();
    (Array.isArray(objects) ? objects : []).forEach(item => {
      const normalized = normalizeRecipeObject(item);
      if (normalized.objectKey && !byKey.has(normalized.objectKey)) byKey.set(normalized.objectKey, normalized);
    });
    return [...byKey.values()];
  }

  function normalizeTutorialDraft(input = {}) {
    const source = input && typeof input === 'object' ? input : {};
    const rawSteps = source.steps || source.flowSteps || source.savedSteps || [];
    const rawObjects = source.objects || source.objectPool || [];
    const steps = mapSteps(rawSteps);
    const objects = mapObjects(rawObjects);
    const suppliedDiffs = Array.isArray(source.improvementDiffs) ? source.improvementDiffs : [];
    return {
      schemaVersion: SCHEMA_VERSION,
      id: asText(source.id).trim() || null,
      tutorialObject: asText(source.tutorialObject || source.dish).trim() || null,
      title: asText(source.title || source.tutorialTitle || source.name).trim(),
      target: asText(source.target).trim(),
      parentRecipeId: asText(source.parentRecipeId || source.selectedRecipeId).trim() || null,
      workflowMode: asText(source.workflowMode || source.mode).trim() || null,
      source: asText(source.source || source.workflowSource || source.entrySource).trim() || null,
      objects,
      steps,
      improvementDiffs: suppliedDiffs.map(normalizeImprovementDiff),
      provenance: clone(source.provenance || null),
      status: asText(source.status).trim() || 'draft',
      createdAt: asText(source.createdAt).trim() || null,
      updatedAt: asText(source.updatedAt).trim() || new Date().toISOString()
    };
  }

  function validateTutorialDraft(input) {
    const draft = normalizeTutorialDraft(input);
    const errors = [];
    const stepIds = new Set();
    const objectKeys = new Set(draft.objects.map(object => object.objectKey));
    draft.steps.forEach(step => {
      if (!step.id) errors.push('步骤缺少稳定 ID');
      if (stepIds.has(step.id)) errors.push(`步骤 ID 重复：${step.id}`);
      stepIds.add(step.id);
    });
    draft.steps.forEach(step => {
      step.dependsOn.forEach(dependency => {
        if (dependency === step.id) errors.push(`步骤不能依赖自身：${step.id}`);
        else if (!stepIds.has(dependency)) errors.push(`步骤依赖不存在：${step.id} → ${dependency}`);
      });
      step.objectRefs.forEach(ref => {
        if (!objectKeys.has(ref.objectKey)) errors.push(`步骤引用不存在的对象：${ref.objectKey}`);
        if (ref.measurement.kind === 'range' && ref.measurement.min && ref.measurement.max) {
          const min = Number(ref.measurement.min);
          const max = Number(ref.measurement.max);
          if (Number.isFinite(min) && Number.isFinite(max) && min > max) errors.push(`范围用量上下限颠倒：${ref.objectKey}`);
        }
      });
    });

    const visiting = new Set();
    const visited = new Set();
    const stepById = new Map(draft.steps.map(step => [step.id, step]));
    function visit(id) {
      if (visiting.has(id)) return true;
      if (visited.has(id)) return false;
      visiting.add(id);
      const cycle = (stepById.get(id)?.dependsOn || []).some(visit);
      visiting.delete(id);
      visited.add(id);
      return cycle;
    }
    draft.steps.forEach(step => { if (visit(step.id)) errors.push(`步骤依赖形成循环：${step.id}`); });
    return { ok: errors.length === 0, errors, draft };
  }

  function stepMatchKey(step) {
    return asText(step?.referenceStepId || step?.id || '').trim();
  }

  function stepAliases(step) {
    const rawIds = [step?.referenceStepId, step?.id, step?.legacyId]
      .map(value => asText(value).trim())
      .filter(Boolean);
    return unique(rawIds.flatMap(id => [id, canonicalStepId(id)]));
  }

  function buildImprovementDiff(referenceSteps, currentSteps, referenceObjects, currentObjects) {
    const before = mapSteps(referenceSteps);
    const after = mapSteps(currentSteps);
    const diffs = [];
    const beforeByKey = new Map();
    before.forEach(step => stepAliases(step).forEach(alias => beforeByKey.set(alias, step)));
    const afterKeys = new Set(after.flatMap(stepAliases));
    after.forEach((step, index) => {
      const aliases = stepAliases(step);
      const key = aliases[0] || `step-${index + 1}`;
      const original = aliases.map(alias => beforeByKey.get(alias)).find(Boolean);
      if (!original) {
        diffs.push(normalizeImprovementDiff({ kind: 'step_added', targetId: step.id, after: step.title, summary: `新增步骤：${step.title}` }));
        return;
      }
      [['title', '步骤名称'], ['detail', '具体操作'], ['doneWhen', '完成标准']].forEach(([field, label]) => {
        const oldValue = asText(original[field]).trim();
        const newValue = asText(step[field]).trim();
        if (oldValue !== newValue) {
          diffs.push(normalizeImprovementDiff({ kind: 'text', targetId: step.id, field, before: oldValue, after: newValue, summary: `${label}已调整` }));
        }
      });
      if (Number(original.order) !== Number(step.order)) {
        diffs.push(normalizeImprovementDiff({ kind: 'step_reordered', targetId: step.id, before: original.order, after: step.order, summary: `调整步骤顺序：${step.title}` }));
      }
    });
    before.forEach(step => {
      const aliases = stepAliases(step);
      if (aliases.length && !aliases.some(alias => afterKeys.has(alias))) {
        diffs.push(normalizeImprovementDiff({ kind: 'step_removed', targetId: step.id, before: step.title, summary: `删除步骤：${step.title}` }));
      }
    });

    const beforeObjectMap = new Map(mapObjects(referenceObjects).map(object => [object.objectKey, object]));
    mapObjects(currentObjects).forEach(object => {
      const original = beforeObjectMap.get(object.objectKey);
      if (!original) return;
      if (original.measurement.display !== object.measurement.display) {
        diffs.push(normalizeImprovementDiff({
          kind: 'measurement',
          targetId: object.objectKey,
          objectKey: object.objectKey,
          before: original.measurement.display,
          after: object.measurement.display,
          summary: `${object.label}计量由${original.measurement.display || '未设置'}调整为${object.measurement.display || '未设置'}`
        }));
      }
    });
    return diffs;
  }

  function normalizePersonalMealRecord(record = {}) {
    const source = record && typeof record === 'object' ? record : {};
    const photo = source.photo && typeof source.photo === 'object' ? source.photo.dataUrl : source.photo;
    return {
      schemaVersion: SCHEMA_VERSION,
      id: asText(source.id).trim() || null,
      date: asText(source.date).trim(),
      mealSlot: asText(source.mealSlot).trim() || 'dinner',
      meal: asText(source.meal).trim(),
      dish: asText(source.dish).trim(),
      photo: asText(photo).trim() || null,
      photoName: asText(source.photoName || source.photo?.name).trim(),
      createdAt: asText(source.createdAt).trim() || new Date().toISOString(),
      updatedAt: asText(source.updatedAt || source.savedAt).trim() || new Date().toISOString()
    };
  }

  function normalizePersonalRecordsStorage(raw) {
    const records = Array.isArray(raw) ? raw : (Array.isArray(raw?.records) ? raw.records : []);
    return {
      schemaVersion: SCHEMA_VERSION,
      records: records.map(normalizePersonalMealRecord).filter(record => record.date && record.dish).slice(0, 100)
    };
  }

  function normalizeExternalRecipeDraft(recipe = {}) {
    const source = recipe && typeof recipe === 'object' ? recipe : {};
    const sourceEntries = Array.isArray(source.sources) ? source.sources : (source.sourceUrl ? [source.sourceUrl] : []);
    const sourceUrls = sourceEntries.map(entry => typeof entry === 'string' ? entry : entry?.url).filter(Boolean);
    return {
      ...clone(source),
      schemaVersion: SCHEMA_VERSION,
      sourceStatus: 'external_draft',
      confirmationRequired: true,
      provenance: {
        kind: 'web_search',
        status: 'unverified',
        urls: unique(sourceUrls.map(asText)),
        retrievedAt: asText(source.retrievedAt || source.discoveredAt).trim() || new Date().toISOString(),
        model: asText(source.discoveryModel || source.model).trim() || null
      }
    };
  }

  global.FoodCookDataContract = Object.freeze({
    SCHEMA_VERSION,
    normalizeMeasurement,
    normalizeRecipeObject,
    normalizeTutorialStep,
    normalizeTutorialDraft,
    validateTutorialDraft,
    buildImprovementDiff,
    normalizeImprovementDiff,
    normalizePersonalMealRecord,
    normalizePersonalRecordsStorage,
    normalizeExternalRecipeDraft
  });
})(window);
