"""Small SQLite repository for the local Food-Cook persistence boundary.

This is deliberately a local development store, not an account system.  It
stores the canonical v1 DTO as JSON alongside a few query columns so the next
API layer can list records without reconstructing them from page labels.  The
database path defaults to ``tmp/food-cook.sqlite3`` (ignored by the project)
and can be overridden with ``FOOD_COOK_DB_PATH``.
"""

from __future__ import annotations

import datetime as _datetime
import json
import os
import sqlite3
import uuid
from typing import Any, Dict, List, Optional

try:
    from data_contract import (
        SCHEMA_VERSION,
        ContractError,
        normalize_external_recipe_draft,
        normalize_personal_meal_record,
        validate_tutorial_draft,
    )
except ImportError:  # pragma: no cover - useful when imported as tools.*
    from tools.data_contract import (
        SCHEMA_VERSION,
        ContractError,
        normalize_external_recipe_draft,
        normalize_personal_meal_record,
        validate_tutorial_draft,
    )


STORE_SCHEMA_VERSION = SCHEMA_VERSION
DEFAULT_LIMIT = 100


class StoreError(RuntimeError):
    """An expected persistence error safe to expose to the local client."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class StoreConflictError(StoreError):
    """Raised when a caller writes against an older record revision."""

    def __init__(self, message: str, current_revision: int):
        super().__init__("DATA_REVISION_CONFLICT", message)
        self.current_revision = current_revision


def _now_iso() -> str:
    return _datetime.datetime.now(_datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _new_id(prefix: str) -> str:
    return "{}:{}".format(prefix, uuid.uuid4().hex)


def _json(value: Any) -> str:
    try:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    except (TypeError, ValueError) as exc:
        raise StoreError("DATA_NOT_SERIALIZABLE", "数据无法保存为 JSON") from exc


def _decode_payload(value: str) -> Dict[str, Any]:
    try:
        payload = json.loads(value)
    except (TypeError, json.JSONDecodeError) as exc:
        raise StoreError("DATA_STORE_CORRUPT", "本地数据记录无法读取") from exc
    return payload if isinstance(payload, dict) else {}


def _limit(value: Any, default: int = DEFAULT_LIMIT) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        parsed = default
    return max(1, min(parsed, DEFAULT_LIMIT))


class FoodCookStore:
    """Persist canonical DTOs in one local SQLite database."""

    def __init__(self, db_path: Optional[str] = None):
        default_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "tmp",
            "food-cook.sqlite3",
        )
        self.db_path = os.path.abspath(db_path or os.environ.get("FOOD_COOK_DB_PATH") or default_path)
        self.initialize()

    def _connect(self) -> sqlite3.Connection:
        directory = os.path.dirname(self.db_path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        connection = sqlite3.connect(self.db_path, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        return connection

    def initialize(self) -> None:
        try:
            with self._connect() as connection:
                connection.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS tutorial_drafts (
                        id TEXT PRIMARY KEY,
                        tutorial_object TEXT NOT NULL DEFAULT '',
                        title TEXT NOT NULL DEFAULT '',
                        status TEXT NOT NULL DEFAULT 'draft',
                        payload_json TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        revision INTEGER NOT NULL DEFAULT 1
                    );
                    CREATE INDEX IF NOT EXISTS idx_tutorial_drafts_updated
                        ON tutorial_drafts(updated_at DESC);

                    CREATE TABLE IF NOT EXISTS external_recipe_drafts (
                        id TEXT PRIMARY KEY,
                        name TEXT NOT NULL DEFAULT '',
                        source_status TEXT NOT NULL DEFAULT 'external_draft',
                        payload_json TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        revision INTEGER NOT NULL DEFAULT 1
                    );
                    CREATE INDEX IF NOT EXISTS idx_external_recipe_drafts_updated
                        ON external_recipe_drafts(updated_at DESC);

                    CREATE TABLE IF NOT EXISTS personal_meal_records (
                        id TEXT PRIMARY KEY,
                        date TEXT NOT NULL,
                        meal_slot TEXT NOT NULL DEFAULT 'dinner',
                        dish TEXT NOT NULL DEFAULT '',
                        payload_json TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        revision INTEGER NOT NULL DEFAULT 1
                    );
                    CREATE INDEX IF NOT EXISTS idx_personal_meal_records_date
                        ON personal_meal_records(date DESC, updated_at DESC);

                    CREATE TABLE IF NOT EXISTS data_history (
                        entity TEXT NOT NULL,
                        record_id TEXT NOT NULL,
                        revision INTEGER NOT NULL,
                        payload_json TEXT NOT NULL,
                        saved_at TEXT NOT NULL,
                        PRIMARY KEY (entity, record_id, revision)
                    );
                    CREATE INDEX IF NOT EXISTS idx_data_history_record
                        ON data_history(entity, record_id, revision DESC);
                    """
                )
                connection.execute("PRAGMA user_version = 1")
        except sqlite3.Error as exc:
            raise StoreError("DATA_STORE_UNAVAILABLE", "本地数据存储暂时不可用") from exc

    def _load_one(self, table: str, item_id: str) -> Optional[Dict[str, Any]]:
        try:
            with self._connect() as connection:
                row = connection.execute(
                    "SELECT payload_json FROM {} WHERE id = ?".format(table),
                    (item_id,),
                ).fetchone()
        except sqlite3.Error as exc:
            raise StoreError("DATA_STORE_UNAVAILABLE", "本地数据存储暂时不可用") from exc
        return _decode_payload(row["payload_json"]) if row else None

    def _load_many(self, table: str, limit: Any) -> List[Dict[str, Any]]:
        try:
            with self._connect() as connection:
                rows = connection.execute(
                    "SELECT payload_json FROM {} ORDER BY updated_at DESC LIMIT ?".format(table),
                    (_limit(limit),),
                ).fetchall()
        except sqlite3.Error as exc:
            raise StoreError("DATA_STORE_UNAVAILABLE", "本地数据存储暂时不可用") from exc
        return [_decode_payload(row["payload_json"]) for row in rows]

    def save_tutorial_draft(self, value: Any, expected_revision: Optional[int] = None) -> Dict[str, Any]:
        validation = validate_tutorial_draft(value)
        if not validation["ok"]:
            raise ContractError(
                "CONTRACT_VALIDATION_FAILED",
                "教程草稿未通过数据契约校验",
                validation["errors"],
            )
        # Validation already returns the canonical DTO.  Re-normalising here
        # would turn a supplied legacyId into the new id and lose provenance.
        draft = validation["draft"]
        draft["id"] = draft["id"] or _new_id("tutorial")
        now = _now_iso()
        draft["updatedAt"] = now

        try:
            with self._connect() as connection:
                existing = connection.execute(
                    "SELECT created_at, revision FROM tutorial_drafts WHERE id = ?",
                    (draft["id"],),
                ).fetchone()
                current_revision = int(existing["revision"]) if existing else 0
                if expected_revision is not None and expected_revision != current_revision:
                    raise StoreConflictError(
                        "教程草稿已被其他页面更新，请先重新读取再保存",
                        current_revision,
                    )
                created_at = (existing["created_at"] if existing else None) or draft["createdAt"] or now
                revision = current_revision + 1
                draft["createdAt"] = created_at
                payload_json = _json(draft)
                connection.execute(
                    """
                    INSERT INTO tutorial_drafts
                        (id, tutorial_object, title, status, payload_json, created_at, updated_at, revision)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        tutorial_object = excluded.tutorial_object,
                        title = excluded.title,
                        status = excluded.status,
                        payload_json = excluded.payload_json,
                        updated_at = excluded.updated_at,
                        revision = excluded.revision
                    """,
                    (
                        draft["id"],
                        draft["tutorialObject"] or "",
                        draft["title"] or "",
                        draft["status"] or "draft",
                        payload_json,
                        created_at,
                        now,
                        revision,
                    ),
                )
                connection.execute(
                    "INSERT INTO data_history (entity, record_id, revision, payload_json, saved_at) VALUES (?, ?, ?, ?, ?)",
                    ("tutorialDraft", draft["id"], revision, payload_json, now),
                )
        except sqlite3.Error as exc:
            raise StoreError("DATA_STORE_UNAVAILABLE", "本地数据存储暂时不可用") from exc
        return draft

    def get_tutorial_draft(self, item_id: str) -> Optional[Dict[str, Any]]:
        return self._load_one("tutorial_drafts", item_id)

    def list_tutorial_drafts(self, limit: Any = DEFAULT_LIMIT) -> List[Dict[str, Any]]:
        return self._load_many("tutorial_drafts", limit)

    def save_external_recipe_draft(self, value: Any, expected_revision: Optional[int] = None) -> Dict[str, Any]:
        draft = normalize_external_recipe_draft(value)
        draft["id"] = draft.get("id") or _new_id("web-draft")
        now = _now_iso()
        draft["retrievedAt"] = draft.get("retrievedAt") or now
        try:
            with self._connect() as connection:
                existing = connection.execute(
                    "SELECT created_at, revision FROM external_recipe_drafts WHERE id = ?",
                    (draft["id"],),
                ).fetchone()
                current_revision = int(existing["revision"]) if existing else 0
                if expected_revision is not None and expected_revision != current_revision:
                    raise StoreConflictError(
                        "外部菜谱草稿已被其他页面更新，请先重新读取再保存",
                        current_revision,
                    )
                created_at = (existing["created_at"] if existing else None) or draft.get("createdAt") or now
                revision = current_revision + 1
                draft["createdAt"] = created_at
                draft["updatedAt"] = now
                payload_json = _json(draft)
                connection.execute(
                    """
                    INSERT INTO external_recipe_drafts
                        (id, name, source_status, payload_json, created_at, updated_at, revision)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        name = excluded.name,
                        source_status = excluded.source_status,
                        payload_json = excluded.payload_json,
                        updated_at = excluded.updated_at,
                        revision = excluded.revision
                    """,
                    (
                        draft["id"],
                        str(draft.get("name") or draft.get("title") or ""),
                        draft["sourceStatus"],
                        payload_json,
                        created_at,
                        now,
                        revision,
                    ),
                )
                connection.execute(
                    "INSERT INTO data_history (entity, record_id, revision, payload_json, saved_at) VALUES (?, ?, ?, ?, ?)",
                    ("externalRecipeDraft", draft["id"], revision, payload_json, now),
                )
        except sqlite3.Error as exc:
            raise StoreError("DATA_STORE_UNAVAILABLE", "本地数据存储暂时不可用") from exc
        return draft

    def get_external_recipe_draft(self, item_id: str) -> Optional[Dict[str, Any]]:
        return self._load_one("external_recipe_drafts", item_id)

    def list_external_recipe_drafts(self, limit: Any = DEFAULT_LIMIT) -> List[Dict[str, Any]]:
        return self._load_many("external_recipe_drafts", limit)

    def save_personal_meal_record(self, value: Any, expected_revision: Optional[int] = None) -> Dict[str, Any]:
        record = normalize_personal_meal_record(value)
        if not record["date"] or not record["dish"]:
            errors = []
            if not record["date"]:
                errors.append("个人记录缺少日期")
            if not record["dish"]:
                errors.append("个人记录缺少菜名")
            raise ContractError("CONTRACT_VALIDATION_FAILED", "个人记录未通过数据契约校验", errors)
        record["id"] = record["id"] or _new_id("meal")
        now = _now_iso()
        record["updatedAt"] = now
        try:
            with self._connect() as connection:
                existing = connection.execute(
                    "SELECT created_at, revision FROM personal_meal_records WHERE id = ?",
                    (record["id"],),
                ).fetchone()
                current_revision = int(existing["revision"]) if existing else 0
                if expected_revision is not None and expected_revision != current_revision:
                    raise StoreConflictError(
                        "个人用餐记录已被其他页面更新，请先重新读取再保存",
                        current_revision,
                    )
                created_at = (existing["created_at"] if existing else None) or record["createdAt"] or now
                revision = current_revision + 1
                record["createdAt"] = created_at
                payload_json = _json(record)
                connection.execute(
                    """
                    INSERT INTO personal_meal_records
                        (id, date, meal_slot, dish, payload_json, created_at, updated_at, revision)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        date = excluded.date,
                        meal_slot = excluded.meal_slot,
                        dish = excluded.dish,
                        payload_json = excluded.payload_json,
                        updated_at = excluded.updated_at,
                        revision = excluded.revision
                    """,
                    (
                        record["id"],
                        record["date"],
                        record["mealSlot"],
                        record["dish"],
                        payload_json,
                        created_at,
                        now,
                        revision,
                    ),
                )
                connection.execute(
                    "INSERT INTO data_history (entity, record_id, revision, payload_json, saved_at) VALUES (?, ?, ?, ?, ?)",
                    ("personalMealRecord", record["id"], revision, payload_json, now),
                )
        except sqlite3.Error as exc:
            raise StoreError("DATA_STORE_UNAVAILABLE", "本地数据存储暂时不可用") from exc
        return record

    def get_personal_meal_record(self, item_id: str) -> Optional[Dict[str, Any]]:
        return self._load_one("personal_meal_records", item_id)

    def list_personal_meal_records(self, limit: Any = DEFAULT_LIMIT) -> List[Dict[str, Any]]:
        return self._load_many("personal_meal_records", limit)

    def list_entity(self, entity: str, limit: Any = DEFAULT_LIMIT) -> List[Dict[str, Any]]:
        if entity == "tutorialDraft":
            return self.list_tutorial_drafts(limit)
        if entity == "externalRecipeDraft":
            return self.list_external_recipe_drafts(limit)
        if entity == "personalMealRecord":
            return self.list_personal_meal_records(limit)
        raise StoreError("DATA_ENTITY_UNSUPPORTED", "不支持的数据实体：{}".format(entity))

    def get_entity(self, entity: str, item_id: str) -> Optional[Dict[str, Any]]:
        if entity == "tutorialDraft":
            return self.get_tutorial_draft(item_id)
        if entity == "externalRecipeDraft":
            return self.get_external_recipe_draft(item_id)
        if entity == "personalMealRecord":
            return self.get_personal_meal_record(item_id)
        raise StoreError("DATA_ENTITY_UNSUPPORTED", "不支持的数据实体：{}".format(entity))

    def save_entity(self, entity: str, value: Any, expected_revision: Optional[int] = None) -> Dict[str, Any]:
        if entity == "tutorialDraft":
            return self.save_tutorial_draft(value, expected_revision)
        if entity == "externalRecipeDraft":
            return self.save_external_recipe_draft(value, expected_revision)
        if entity == "personalMealRecord":
            return self.save_personal_meal_record(value, expected_revision)
        raise StoreError("DATA_ENTITY_UNSUPPORTED", "不支持的数据实体：{}".format(entity))

    def get_revision(self, entity: str, item_id: str) -> int:
        table = {
            "tutorialDraft": "tutorial_drafts",
            "externalRecipeDraft": "external_recipe_drafts",
            "personalMealRecord": "personal_meal_records",
        }.get(entity)
        if not table:
            raise StoreError("DATA_ENTITY_UNSUPPORTED", "不支持的数据实体：{}".format(entity))
        try:
            with self._connect() as connection:
                row = connection.execute(
                    "SELECT revision FROM {} WHERE id = ?".format(table),
                    (item_id,),
                ).fetchone()
        except sqlite3.Error as exc:
            raise StoreError("DATA_STORE_UNAVAILABLE", "本地数据存储暂时不可用") from exc
        return int(row["revision"]) if row else 0

    def list_history(self, entity: str, item_id: str, limit: Any = DEFAULT_LIMIT) -> List[Dict[str, Any]]:
        if entity not in {"tutorialDraft", "externalRecipeDraft", "personalMealRecord"}:
            raise StoreError("DATA_ENTITY_UNSUPPORTED", "不支持的数据实体：{}".format(entity))
        try:
            with self._connect() as connection:
                rows = connection.execute(
                    """
                    SELECT revision, payload_json, saved_at
                    FROM data_history
                    WHERE entity = ? AND record_id = ?
                    ORDER BY revision DESC
                    LIMIT ?
                    """,
                    (entity, item_id, _limit(limit)),
                ).fetchall()
        except sqlite3.Error as exc:
            raise StoreError("DATA_STORE_UNAVAILABLE", "本地数据存储暂时不可用") from exc
        return [
            {
                "revision": int(row["revision"]),
                "savedAt": row["saved_at"],
                "data": _decode_payload(row["payload_json"]),
            }
            for row in rows
        ]


__all__ = [
    "STORE_SCHEMA_VERSION",
    "DEFAULT_LIMIT",
    "StoreError",
    "StoreConflictError",
    "FoodCookStore",
]
