"""Food-Cook schema v1 normalisation and validation for server boundaries.

The prototypes keep a small browser adapter in ``prototypes/shared``.  This
module is its dependency-free server counterpart.  It deliberately does not
persist anything or know about accounts: it turns legacy payloads into one
versioned DTO and reports domain validation errors before a future repository
or API handler stores the data.
"""

from __future__ import annotations

import copy
import datetime as _datetime
import re
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple


SCHEMA_VERSION = 1
MAX_RECORDS = 100


class ContractError(ValueError):
    """An invalid contract request with a stable public error code."""

    def __init__(self, code: str, message: str, details: Optional[Sequence[str]] = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = list(details or [])


def _text(value: Any, fallback: str = "") -> str:
    if value is None:
        return fallback
    return str(value)


def _clean(value: Any, fallback: str = "") -> str:
    return re.sub(r"\s+", " ", _text(value, fallback).strip())


def _clone(value: Any) -> Any:
    return copy.deepcopy(value)


def _now_iso() -> str:
    return _datetime.datetime.now(_datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _unique(values: Iterable[str]) -> List[str]:
    result: List[str] = []
    seen = set()
    for value in values:
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    return result


def _source_dict(value: Any) -> Dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _normalize_range_text(value: Any) -> str:
    return re.sub(r"\s*(?:~|-|至|到|—|–)\s*", "～", _text(value).strip()).replace(" ", "")


def _split_quantity(value: Any) -> Tuple[str, str]:
    match = re.match(r"^([0-9]+(?:\.[0-9]+)?)(.*)$", _text(value).strip())
    return (match.group(1), match.group(2) or "") if match else ("", "")


def normalize_measurement(value: Any = None, *, optional: bool = False) -> Dict[str, Any]:
    """Return the canonical ``MeasurementSpec`` while preserving provenance.

    ``display``/current ``value`` intentionally win over ``original``.  This
    prevents a later AI re-normalisation from silently replacing a quantity a
    person edited by hand.
    """

    source = _source_dict(value)
    if not source and isinstance(value, (str, int, float)) and not isinstance(value, bool):
        source = {"raw": value}
    explicit_kind = _clean(source.get("kind"))
    raw_value = source.get("display")
    if raw_value is None:
        raw_value = source.get("value")
    if raw_value is None:
        raw_value = source.get("raw")
    if raw_value is None:
        raw_value = source.get("original")
    raw = _text(raw_value).strip()
    range_raw = _normalize_range_text(raw)
    range_match = re.match(r"^(.+?)～(.+)$", range_raw)

    value_text = _text(source.get("value")).strip() if source.get("value") is not None else ""
    min_text = _text(source.get("min")).strip() if source.get("min") is not None else ""
    max_text = _text(source.get("max")).strip() if source.get("max") is not None else ""
    unit = _clean(source.get("unit"))
    display = _clean(source.get("display"))

    if not explicit_kind:
        if optional and not raw:
            kind = "optional"
        elif not raw or raw == "待确认":
            kind = "custom"
        elif range_match:
            kind = "range"
        elif raw in {"数量可选", "可选", "适量"}:
            kind = "optional"
        else:
            kind = "single"
    else:
        kind = explicit_kind

    if kind == "range":
        if (not min_text or not max_text) and range_match:
            left_value, left_unit = _split_quantity(range_match.group(1))
            right_value, right_unit = _split_quantity(range_match.group(2))
            min_text = min_text or left_value
            max_text = max_text or right_value
            unit = unit or right_unit or left_unit
        display = display or (f"{min_text}～{max_text}{unit}" if min_text and max_text else range_raw)
        value_text = ""
    elif kind == "single":
        if not value_text and raw:
            value_text = _split_quantity(raw)[0] or raw
        if not unit and raw:
            unit = _split_quantity(raw)[1]
        display = display or (f"{value_text}{unit}" if value_text else raw)
        min_text = ""
        max_text = ""
    elif kind == "optional":
        value_text = ""
        min_text = ""
        max_text = ""
        display = display or (raw if raw and raw != "数量可选" else "数量可选")
    else:
        kind = "custom" if kind not in {"single", "range", "custom", "optional"} else kind
        display = display or raw

    original = source.get("original")
    if original is None:
        original = source.get("raw")
    if original is None:
        original = raw
    return {
        "kind": kind,
        "value": value_text or None,
        "min": min_text or None,
        "max": max_text or None,
        "unit": unit or None,
        "display": display,
        "original": _text(original).strip() or None,
        "legacyMode": _clean(source.get("legacyMode") or source.get("mode")) or None,
        "manual": source.get("manual") is True,
        "inferred": source.get("inferred") is True,
        "valuesByMode": _clone(source.get("valuesByMode") if isinstance(source.get("valuesByMode"), Mapping) else {}),
    }


def _object_key(item: Any) -> str:
    source = _source_dict(item)
    key = source.get("objectKey") or source.get("key") or source.get("poolItemKey")
    if not key and source.get("sourceType") and source.get("sourceId"):
        key = f"{source.get('sourceType')}:{source.get('sourceId')}"
    if not key:
        key = source.get("id")
    return _clean(key)


def normalize_recipe_object(item: Any = None) -> Dict[str, Any]:
    source = _source_dict(item)
    source_type = _clean(source.get("sourceType") or source.get("type"), "ingredient")
    source_id = _clean(source.get("sourceId") or source.get("id"))
    key = _object_key(source) or (f"{source_type}:{source_id}" if source_type and source_id else "")
    optional = source_type == "ingredient" and source_id == "water"
    return {
        "schemaVersion": SCHEMA_VERSION,
        "objectKey": key,
        "id": _clean(source.get("id") or key) or key,
        "sourceType": source_type,
        "sourceId": source_id,
        "label": _clean(source.get("label") or source.get("name"), key),
        "hint": _clean(source.get("hint")),
        "measurement": normalize_measurement(source.get("measurementSpec") or source.get("measurement"), optional=optional),
        "originalText": _clean(source.get("originalText") or source.get("sourceText") or source.get("label")),
        "confidence": source.get("confidence"),
        "provenance": _clone(source.get("provenance")) if source.get("provenance") is not None else None,
    }


def _canonical_step_id(value: Any, fallback_index: int = 0) -> str:
    raw = _clean(value) or f"step-{fallback_index + 1}"
    return raw if raw.startswith("step-") else f"step-{raw}"


def _canonical_dependency_id(value: Any) -> str:
    raw = _clean(value)
    if not raw:
        return ""
    return raw if raw.startswith("step-") else f"step-{raw}"


def _normalize_object_ref(item: Any) -> Dict[str, Any]:
    source = _source_dict(item)
    source_type = _clean(source.get("sourceType"))
    source_id = _clean(source.get("sourceId"))
    return {
        "objectKey": _object_key(source),
        "sourceType": source_type,
        "sourceId": source_id,
        "label": _clean(source.get("label")),
        "role": _clean(source.get("role")) or None,
        "measurement": normalize_measurement(
            source.get("measurementSpec") or source.get("measurement"),
            optional=source_type == "ingredient" and source_id == "water",
        ),
    }


def normalize_tutorial_step(step: Any = None, index: int = 0) -> Dict[str, Any]:
    source = _source_dict(step)
    step_id = _canonical_step_id(source.get("stepId") or source.get("id"), index)
    dependencies = source.get("dependsOnStepIds")
    if dependencies is None:
        dependencies = source.get("dependsOn") or []
    if not isinstance(dependencies, list):
        dependencies = []
    object_refs = source.get("objectRefs")
    if not isinstance(object_refs, list):
        object_refs = source.get("items") if isinstance(source.get("items"), list) else []
    return {
        "schemaVersion": SCHEMA_VERSION,
        "id": step_id,
        "legacyId": _clean(source.get("legacyId") or source.get("id")) or step_id,
        "groupId": _clean(source.get("groupId")) or None,
        "order": _number_or(source.get("order"), index + 1),
        "dependsOn": _unique(
            dep for dep in (_canonical_dependency_id(item) for item in dependencies) if dep and dep != step_id
        ),
        "title": _clean(source.get("title") or source.get("label"), f"第 {index + 1} 步"),
        "instructions": _clean(source.get("instructions") or source.get("detail") or source.get("notes")),
        "detail": _clean(source.get("detail") or source.get("instructions") or source.get("notes")),
        "notes": _clean(source.get("notes") or source.get("detail") or source.get("instructions")),
        "doneWhen": _clean(source.get("doneWhen") or source.get("target")),
        "objectRefs": [ref for ref in (_normalize_object_ref(item) for item in object_refs) if ref["objectKey"]],
        "media": _clone(source.get("media")) if isinstance(source.get("media"), list) else [],
        "referenceStepId": _clean(source.get("referenceStepId")) or None,
        "template": _clean(source.get("template") or source.get("type"), "custom"),
        "source": _clean(source.get("source")) or None,
        "cachedAt": _clean(source.get("cachedAt")) or None,
    }


def _number_or(value: Any, fallback: int) -> Any:
    if isinstance(value, bool):
        return fallback
    try:
        number = float(value)
    except (TypeError, ValueError):
        return fallback
    return int(number) if number.is_integer() else number


def normalize_improvement_diff(diff: Any = None) -> Dict[str, Any]:
    source = _source_dict(diff)
    return {
        "schemaVersion": SCHEMA_VERSION,
        "id": _clean(source.get("id")) or None,
        "kind": _clean(source.get("kind"), "text"),
        "targetId": _clean(source.get("targetId") or source.get("stepId") or source.get("objectKey")) or None,
        "field": _clean(source.get("field")) or None,
        "objectKey": _clean(source.get("objectKey")) or None,
        "before": _clone(source.get("before")) if source.get("before") is not None else None,
        "after": _clone(source.get("after")) if source.get("after") is not None else None,
        "summary": _clean(source.get("summary")),
        "confirmed": source.get("confirmed") is not False,
    }


def _map_objects(objects: Any) -> List[Dict[str, Any]]:
    if not isinstance(objects, list):
        return []
    result: List[Dict[str, Any]] = []
    seen = set()
    for item in objects:
        normalized = normalize_recipe_object(item)
        if normalized["objectKey"] and normalized["objectKey"] not in seen:
            seen.add(normalized["objectKey"])
            result.append(normalized)
    return result


def _raw_list_field(source: Mapping[str, Any], *names: str) -> Any:
    """Match the browser adapter's fallback fields without dropping [] values."""

    for name in names:
        if name not in source:
            continue
        value = source.get(name)
        if isinstance(value, list):
            return value
        if value not in (None, "", False, 0):
            return value
    return []


def normalize_tutorial_draft(value: Any = None) -> Dict[str, Any]:
    source = _source_dict(value)
    raw_steps = _raw_list_field(source, "steps", "flowSteps", "savedSteps")
    raw_objects = _raw_list_field(source, "objects", "objectPool")
    steps = [normalize_tutorial_step(item, index) for index, item in enumerate(raw_steps if isinstance(raw_steps, list) else [])]
    diffs = source.get("improvementDiffs") if isinstance(source.get("improvementDiffs"), list) else []
    return {
        "schemaVersion": SCHEMA_VERSION,
        "id": _clean(source.get("id")) or None,
        "tutorialObject": _clean(source.get("tutorialObject") or source.get("dish")) or None,
        "title": _clean(source.get("title") or source.get("tutorialTitle") or source.get("name")),
        "target": _clean(source.get("target")),
        "parentRecipeId": _clean(source.get("parentRecipeId") or source.get("selectedRecipeId")) or None,
        "workflowMode": _clean(source.get("workflowMode") or source.get("mode")) or None,
        "source": _clean(source.get("source") or source.get("workflowSource") or source.get("entrySource")) or None,
        "objects": _map_objects(raw_objects),
        "steps": steps,
        "improvementDiffs": [normalize_improvement_diff(item) for item in diffs],
        "provenance": _clone(source.get("provenance")) if source.get("provenance") is not None else None,
        "status": _clean(source.get("status"), "draft") or "draft",
        "createdAt": _clean(source.get("createdAt")) or None,
        "updatedAt": _clean(source.get("updatedAt")) or _now_iso(),
    }


def _raw_object_items(value: Any) -> List[Any]:
    source = _source_dict(value)
    raw = _raw_list_field(source, "objects", "objectPool")
    return raw if isinstance(raw, list) else []


def _raw_object_keys(value: Any) -> List[str]:
    return [_object_key(item) for item in _raw_object_items(value) if _object_key(item)]


def validate_tutorial_draft(value: Any = None) -> Dict[str, Any]:
    """Normalize and validate a draft, returning ``{ok, errors, draft}``."""

    draft = normalize_tutorial_draft(value)
    errors: List[str] = []
    step_ids = set()
    object_keys = {item["objectKey"] for item in draft["objects"]}

    raw_objects = _raw_object_items(value)
    raw_keys = _raw_object_keys(value)
    errors.extend(
        "对象缺少稳定 objectKey"
        for item in raw_objects
        if not _object_key(item)
    )
    duplicates = sorted({key for key in raw_keys if raw_keys.count(key) > 1})
    errors.extend(f"对象 key 重复：{key}" for key in duplicates)

    raw_source = _source_dict(value)
    raw_steps = _raw_list_field(raw_source, "steps", "flowSteps", "savedSteps")
    if isinstance(raw_steps, list):
        for raw_step in raw_steps:
            step_source = _source_dict(raw_step)
            raw_refs = _raw_list_field(step_source, "objectRefs", "items")
            if isinstance(raw_refs, list):
                errors.extend(
                    "步骤对象引用缺少稳定 objectKey"
                    for ref in raw_refs
                    if not _object_key(ref)
                )

    for step in draft["steps"]:
        if not step["id"]:
            errors.append("步骤缺少稳定 ID")
        if step["id"] in step_ids:
            errors.append(f"步骤 ID 重复：{step['id']}")
        step_ids.add(step["id"])

    for step in draft["steps"]:
        for dependency in step["dependsOn"]:
            if dependency == step["id"]:
                errors.append(f"步骤不能依赖自身：{step['id']}")
            elif dependency not in step_ids:
                errors.append(f"步骤依赖不存在：{step['id']} → {dependency}")
        for ref in step["objectRefs"]:
            if ref["objectKey"] not in object_keys:
                errors.append(f"步骤引用不存在的对象：{ref['objectKey']}")
            measurement = ref["measurement"]
            if measurement["kind"] == "range" and measurement["min"] and measurement["max"]:
                try:
                    minimum = float(measurement["min"])
                    maximum = float(measurement["max"])
                except (TypeError, ValueError):
                    minimum = maximum = None
                if minimum is not None and maximum is not None and minimum > maximum:
                    errors.append(f"范围用量上下限颠倒：{ref['objectKey']}")

    step_by_id = {step["id"]: step for step in draft["steps"]}
    visiting = set()
    visited = set()

    def visit(step_id: str) -> bool:
        if step_id in visiting:
            return True
        if step_id in visited:
            return False
        visiting.add(step_id)
        cycle = any(visit(dep) for dep in step_by_id.get(step_id, {}).get("dependsOn", []) if dep in step_by_id)
        visiting.remove(step_id)
        visited.add(step_id)
        return cycle

    for step in draft["steps"]:
        if visit(step["id"]):
            errors.append(f"步骤依赖形成循环：{step['id']}")

    return {"ok": not errors, "errors": _unique(errors), "draft": draft}


def normalize_personal_meal_record(record: Any = None) -> Dict[str, Any]:
    source = _source_dict(record)
    photo_value = source.get("photo")
    if isinstance(photo_value, Mapping):
        photo_value = photo_value.get("dataUrl")
    now = _now_iso()
    return {
        "schemaVersion": SCHEMA_VERSION,
        "id": _clean(source.get("id")) or None,
        "date": _clean(source.get("date")),
        "mealSlot": _clean(source.get("mealSlot"), "dinner") or "dinner",
        "meal": _clean(source.get("meal")),
        "dish": _clean(source.get("dish")),
        "photo": _clean(photo_value) or None,
        "photoName": _clean(source.get("photoName") or (source.get("photo", {}).get("name") if isinstance(source.get("photo"), Mapping) else "")),
        "createdAt": _clean(source.get("createdAt")) or now,
        "updatedAt": _clean(source.get("updatedAt") or source.get("savedAt")) or now,
    }


def normalize_personal_records_storage(value: Any = None) -> Dict[str, Any]:
    records: Any
    if isinstance(value, list):
        records = value
    elif isinstance(value, Mapping) and isinstance(value.get("records"), list):
        records = value["records"]
    else:
        records = []
    normalized = [normalize_personal_meal_record(item) for item in records]
    normalized = [item for item in normalized if item["date"] and item["dish"]]
    return {"schemaVersion": SCHEMA_VERSION, "records": normalized[:MAX_RECORDS]}


def normalize_external_recipe_draft(recipe: Any = None) -> Dict[str, Any]:
    source = _source_dict(recipe)
    source_entries = source.get("sources") if isinstance(source.get("sources"), list) else ([source.get("sourceUrl")] if source.get("sourceUrl") else [])
    urls: List[str] = []
    for entry in source_entries:
        url = entry if isinstance(entry, str) else (entry.get("url") if isinstance(entry, Mapping) else "")
        if isinstance(url, str) and url.strip() and url.strip() not in urls:
            urls.append(url.strip())
    result = _clone(source)
    result.update({
        "schemaVersion": SCHEMA_VERSION,
        "sourceStatus": "external_draft",
        "confirmationRequired": True,
        "provenance": {
            "kind": "web_search",
            "status": "unverified",
            "urls": urls,
            "retrievedAt": _clean(source.get("retrievedAt") or source.get("discoveredAt")) or _now_iso(),
            "model": _clean(source.get("discoveryModel") or source.get("model")) or None,
        },
    })
    return result


__all__ = [
    "SCHEMA_VERSION",
    "MAX_RECORDS",
    "ContractError",
    "normalize_measurement",
    "normalize_recipe_object",
    "normalize_tutorial_step",
    "normalize_tutorial_draft",
    "validate_tutorial_draft",
    "normalize_improvement_diff",
    "normalize_personal_meal_record",
    "normalize_personal_records_storage",
    "normalize_external_recipe_draft",
]
