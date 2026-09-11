"""Food-Cook local development server with a DeepSeek vision proxy.

The server keeps its configured fallback key in the environment.  The app may
also send a user-supplied Bearer key per request; it is used only in memory for
that upstream call and is never logged or persisted.  The same process serves the static
prototype files, POST /api/vision, POST /api/recipe-discovery, the
non-persisting POST /api/contract/validate DTO boundary, and local SQLite
persistence endpoints for canonical drafts and meal records.

Run from the repository root:

    $env:DEEPSEEK_API_KEY = "<new key>"
    python tools/vision_proxy_server.py

Then open http://127.0.0.1:4173/p01-eating-path/?vision=live&visionEndpoint=/api/vision
"""

import argparse
import base64
import datetime
import hashlib
import json
import os
import re
import sys
from email.parser import BytesParser
from email.policy import default as email_default_policy
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib import error as urllib_error
from urllib.parse import parse_qs, unquote, urlparse
from urllib import request as urllib_request

try:
    # Running ``python tools/vision_proxy_server.py`` puts tools/ on sys.path.
    from data_contract import (
        SCHEMA_VERSION as CONTRACT_SCHEMA_VERSION,
        ContractError,
        normalize_external_recipe_draft,
        normalize_measurement,
        normalize_personal_meal_record,
        normalize_personal_records_storage,
        normalize_recipe_object,
        validate_tutorial_draft,
    )
except ImportError:  # pragma: no cover - useful when imported as tools.*
    from tools.data_contract import (
        SCHEMA_VERSION as CONTRACT_SCHEMA_VERSION,
        ContractError,
        normalize_external_recipe_draft,
        normalize_measurement,
        normalize_personal_meal_record,
        normalize_personal_records_storage,
        normalize_recipe_object,
        validate_tutorial_draft,
    )

try:
    from data_store import (
        STORE_SCHEMA_VERSION,
        FoodCookStore,
        StoreConflictError,
        StoreError,
    )
except ImportError:  # pragma: no cover - useful when imported as tools.*
    from tools.data_store import (
        STORE_SCHEMA_VERSION,
        FoodCookStore,
        StoreConflictError,
        StoreError,
    )


REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_ROOT = os.path.join(REPO_ROOT, "prototypes")
DEFAULT_MODEL = "deepseek-v4-flash-vision-exp"
DEFAULT_RECIPE_MODEL = "deepseek-v4-flash"
DEFAULT_BASE_URL = "https://api.deepseek.com"
MAX_IMAGE_BYTES = 32 * 1024 * 1024
MAX_REQUEST_BYTES = 36 * 1024 * 1024
MAX_RECIPE_REQUEST_BYTES = 64 * 1024
MAX_CONTRACT_REQUEST_BYTES = 512 * 1024
MAX_PERSISTENCE_REQUEST_BYTES = 8 * 1024 * 1024
MAX_CANDIDATES = 12
MAX_RECIPE_RESULTS = 3
MAX_RECIPE_STEPS = 8
ALLOWED_MIME_TYPES = {
    "image/jpeg",
    "image/png",
    "image/gif",
    "image/webp",
}

PERSISTENCE_ROUTES = {
    "/api/tutorial-drafts": "tutorialDraft",
    "/api/external-recipe-drafts": "externalRecipeDraft",
    "/api/personal-meal-records": "personalMealRecord",
}
DATA_STORE = None


def get_data_store():
    global DATA_STORE
    if DATA_STORE is None:
        DATA_STORE = FoodCookStore()
    return DATA_STORE


def persistence_route(path):
    """Resolve a collection route and optional single-item id."""
    pathname = urlparse(path).path.rstrip("/") or "/"
    for base, entity in PERSISTENCE_ROUTES.items():
        if pathname == base:
            return entity, None
        prefix = base + "/"
        if pathname.startswith(prefix):
            item_id = unquote(pathname[len(prefix):])
            if item_id and "/" not in item_id:
                return entity, item_id
    return None, None


def persistence_history_route(path):
    """Resolve ``/collection/:id/history`` without treating it as an id."""
    pathname = urlparse(path).path.rstrip("/")
    for base, entity in PERSISTENCE_ROUTES.items():
        prefix = base + "/"
        if not pathname.startswith(prefix) or not pathname.endswith("/history"):
            continue
        item_id = unquote(pathname[len(prefix) : -len("/history")])
        if item_id and "/" not in item_id:
            return entity, item_id
    return None, None


def load_dotenv(path=None):
    """Load simple KEY=VALUE settings without adding a third-party package.

    Existing process environment variables win over .env values, which makes
    one-off test overrides possible while keeping the local key out of code.
    This parser intentionally supports only the small subset needed by the
    prototype: blank lines, comments, optional quotes, and KEY=VALUE pairs.
    """
    env_path = path or os.path.join(REPO_ROOT, ".env")
    if not os.path.isfile(env_path):
        return False
    try:
        with open(env_path, "r", encoding="utf-8-sig") as env_file:
            for raw_line in env_file:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip()
                if not key or key.startswith("#"):
                    continue
                if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
                    value = value[1:-1]
                os.environ.setdefault(key, value)
    except OSError:
        return False
    return True


class VisionProxyError(Exception):
    """An expected client/upstream error with a stable public error code."""

    def __init__(self, code, status=HTTPStatus.BAD_REQUEST, message=None):
        super().__init__(message or code)
        self.code = code
        self.status = status
        self.message = message or code


def request_api_key(handler):
    """Read an optional per-request API key without logging or persisting it."""
    authorization = str(handler.headers.get("Authorization", "")).strip()
    if not authorization.lower().startswith("bearer "):
        return ""
    candidate = authorization[7:].strip()
    return candidate if 1 <= len(candidate) <= 512 else ""


def json_response(handler, status, payload):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(int(status))
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    # The prototype can be previewed from another local port.  Production
    # deployments should replace this with the actual frontend origin.
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
    handler.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
    handler.end_headers()
    handler.wfile.write(body)


def sniff_image_mime(data):
    """Return a supported MIME type based on the bytes, not just the filename."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    # Do not trust a browser-provided MIME type for arbitrary bytes.  DeepSeek
    # also detects the format from the actual file content.
    return ""


def parse_multipart_image(content_type, body):
    """Extract the image field from a browser FormData request."""
    if not content_type.lower().startswith("multipart/form-data"):
        raise VisionProxyError(
            "VISION_MULTIPART_REQUIRED",
            HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
            "请以 multipart/form-data 上传图片",
        )

    # The email parser understands multipart boundaries and Content-Disposition
    # parameters, while keeping this proxy dependency-free for the prototype.
    envelope = (
        "Content-Type: " + content_type + "\r\n"
        "MIME-Version: 1.0\r\n\r\n"
    ).encode("utf-8") + body
    message = BytesParser(policy=email_default_policy).parsebytes(envelope)
    if not message.is_multipart():
        raise VisionProxyError(
            "VISION_MULTIPART_INVALID",
            HTTPStatus.BAD_REQUEST,
            "无法读取图片上传内容",
        )

    for part in message.iter_parts():
        if part.get_content_disposition() != "form-data":
            continue
        name = part.get_param("name", header="content-disposition")
        if name != "image":
            continue
        image = part.get_payload(decode=True) or b""
        if not image:
            break
        if len(image) > MAX_IMAGE_BYTES:
            raise VisionProxyError(
                "IMAGE_TOO_LARGE",
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                "图片不能超过 32MB",
            )
        mime = sniff_image_mime(image)
        if not mime:
            raise VisionProxyError(
                "IMAGE_FORMAT_UNSUPPORTED",
                HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
                "仅支持 JPEG、PNG、GIF 或 WebP 图片",
            )
        return image, mime, part.get_filename() or "ingredient-image"

    raise VisionProxyError(
        "IMAGE_FILE_REQUIRED",
        HTTPStatus.BAD_REQUEST,
        "请求中没有 image 图片字段",
    )


def clean_candidate(value):
    if isinstance(value, dict):
        value = (
            value.get("name")
            or value.get("label")
            or value.get("ingredient")
            or value.get("food")
            or value.get("title")
        )
    if not isinstance(value, (str, int, float)):
        return ""
    text = str(value).strip()
    if not text or len(text) > 32 or re.search(r"[<>]", text):
        return ""
    return re.sub(r"\s+", " ", text)


def candidate_labels(payload):
    """Normalize the model JSON to the response contract used by the UI."""
    if isinstance(payload, list):
        collections = [payload]
    elif isinstance(payload, dict):
        collections = [
            payload.get("candidates"),
            payload.get("ingredients"),
            payload.get("seasonings"),
            payload.get("condiments"),
            payload.get("foods"),
        ]
    else:
        collections = []

    labels = []
    for collection in collections:
        if not isinstance(collection, list):
            continue
        for item in collection:
            label = clean_candidate(item)
            if label and label not in labels:
                labels.append(label)
            if len(labels) >= MAX_CANDIDATES:
                return labels
    return labels


def parse_model_json(content, error_code="DEEPSEEK_RESPONSE_INVALID", error_message="视觉模型返回格式无法读取"):
    """Parse JSON output, tolerating a fenced JSON block from the model."""
    if isinstance(content, list):
        pieces = []
        for item in content:
            if isinstance(item, str):
                pieces.append(item)
            elif isinstance(item, dict) and item.get("text"):
                pieces.append(str(item["text"]))
        content = "".join(pieces)
    if not isinstance(content, str):
        raise VisionProxyError(
            error_code,
            HTTPStatus.BAD_GATEWAY,
            error_message,
        )

    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Keep the adapter useful if the model adds one short sentence around
        # an otherwise valid JSON object.
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                pass
    raise VisionProxyError(
        error_code,
        HTTPStatus.BAD_GATEWAY,
        error_message,
    )


def extract_message_content(upstream_payload):
    try:
        return upstream_payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise VisionProxyError(
            "DEEPSEEK_RESPONSE_INVALID",
            HTTPStatus.BAD_GATEWAY,
            "视觉模型返回格式无法读取",
        )


def extract_responses_output_text(upstream_payload):
    """Collect visible text from a DeepSeek Responses API response.

    Responses may contain web_search_call items next to the final message. We
    intentionally ignore tool/reasoning content and only parse the model's
    user-visible output text.
    """
    pieces = []
    output = upstream_payload.get("output") if isinstance(upstream_payload, dict) else None
    if isinstance(output, list):
        for item in output:
            if not isinstance(item, dict):
                continue
            if item.get("type") == "output_text" and isinstance(item.get("text"), str):
                pieces.append(item["text"])
                continue
            if item.get("type") != "message":
                continue
            content = item.get("content")
            if isinstance(content, str):
                pieces.append(content)
            elif isinstance(content, dict) and isinstance(content.get("text"), str):
                pieces.append(content["text"])
            elif isinstance(content, list):
                for part in content:
                    if not isinstance(part, dict):
                        continue
                    if (
                        part.get("type") in {"output_text", "text"}
                        or "text" in part
                    ) and isinstance(part.get("text"), str):
                        pieces.append(part["text"])
    if not pieces and isinstance(upstream_payload.get("output_text"), str):
        pieces.append(upstream_payload["output_text"])
    if not pieces:
        raise VisionProxyError(
            "RECIPE_DISCOVERY_RESPONSE_INVALID",
            HTTPStatus.BAD_GATEWAY,
            "菜谱搜索结果无法读取",
        )
    return "\n".join(pieces)


def clean_text(value, max_length=240):
    if not isinstance(value, (str, int, float)):
        return ""
    text = re.sub(r"\s+", " ", str(value).strip())
    if not text or len(text) > max_length or re.search(r"[<>]", text):
        return ""
    return text


def clean_url(value):
    value = clean_text(value, 512)
    if not value:
        return ""
    # Models sometimes leave sentence punctuation after a URL.
    value = value.rstrip("。；，,; )]}>\"")
    try:
        parsed = urlparse(value)
    except ValueError:
        return ""
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return ""
    return value


def first_value(mapping, *keys, default=None):
    """Return the first non-empty field from a model object.

    Search models occasionally translate JSON field names even when the
    prompt asks for the canonical English schema. Keeping the alias handling
    at the proxy boundary lets the browser and storage layers stay stable.
    """
    if not isinstance(mapping, dict):
        return default
    for key in keys:
        value = mapping.get(key)
        if value is not None and value != "":
            return value
    return default


def extract_url(value):
    """Extract one http(s) URL from a source field or source sentence."""
    text = clean_text(value, 512)
    if not text:
        return ""
    direct = clean_url(text)
    if direct:
        return direct
    match = re.search(r"https?://[^\s<>'\"，。；,;）)\]}]+", text, re.IGNORECASE)
    return clean_url(match.group(0)) if match else ""


def clean_string_list(value, max_items=12, max_length=64):
    if isinstance(value, dict):
        values = list(value.keys())
    elif isinstance(value, (list, tuple)):
        values = value
    elif isinstance(value, str):
        values = [item for item in re.split(r"[、,，;；\n]", value) if item.strip()]
    else:
        return []
    result = []
    for item in values:
        if isinstance(item, dict):
            item = first_value(
                item,
                "name", "label", "ingredient", "food", "title",
                "名称", "食材", "原料", "配料",
                default="",
            )
        text = clean_text(item, max_length)
        if text and text not in result:
            result.append(text)
        if len(result) >= max_items:
            break
    return result


def ingredient_name(value):
    """Reduce a quantity-bearing ingredient label to a matching name."""
    text = clean_text(value, 64)
    if not text:
        return ""
    text = re.sub(r"[（(][^（）()]{0,48}[）)]", "", text)
    text = re.sub(
        r"\s*(?:约|大约)?\s*[0-9]+(?:\.[0-9]+)?\s*(?:克|千克|公斤|g|kg|毫升|升|ml|l|个|只|颗|根|片|瓣|把|勺|汤匙|茶匙|包|袋|适量)\s*$",
        "",
        text,
        flags=re.IGNORECASE,
    )
    return text.strip(" ：:，,、")


def normalize_recipe_direction(value, fallback="any"):
    value = clean_text(value, 32).lower()
    aliases = {
        "stirfry": "stirfry", "炒菜": "stirfry", "炒": "stirfry",
        "soup": "soup", "做汤": "soup", "汤": "soup",
        "quick": "quick", "简餐": "quick", "快手": "quick",
        "any": "any", "不限": "any", "其他": "any",
    }
    return aliases.get(value, fallback if fallback in {"stirfry", "soup", "quick", "any"} else "any")


def normalize_recipe_steps(value):
    if isinstance(value, dict):
        value = first_value(
            value,
            "steps", "instructions", "recipeSteps", "步骤", "做法", "烹饪步骤",
            default=[],
        )
    if isinstance(value, str):
        value = [item for item in re.split(r"\n+", value) if item.strip()]
    if not isinstance(value, (list, tuple)):
        return []
    steps = []
    for index, item in enumerate(value):
        if isinstance(item, dict):
            name = clean_text(first_value(
                item,
                "name", "title", "stepName", "label",
                "步骤名", "步骤名称", "标题", "名称",
                default="",
            ), 48)
            action = clean_text(first_value(
                item,
                "action", "instruction", "instructions", "detail", "做法", "操作", "具体操作", "说明",
                default="",
            ), 220)
            completion = clean_text(first_value(
                item,
                "completion", "done", "target", "standard", "标准", "完成标准", "判断标准",
                default="",
            ), 180)
            if not action and len(item) == 1:
                pair = next(iter(item.items()))
                name = clean_text(pair[0], 48)
                action = clean_text(pair[1], 220)
        elif isinstance(item, list):
            name = clean_text(item[0] if len(item) > 0 else "", 48)
            action = clean_text(item[1] if len(item) > 1 else "", 220)
            completion = clean_text(item[2] if len(item) > 2 else "", 180)
        else:
            name = ""
            action = clean_text(item, 220)
            completion = ""
        if not action:
            continue
        steps.append([
            name or "步骤 {}".format(index + 1),
            action,
            completion or "达到个人可接受的状态后再继续。",
        ])
        if len(steps) >= MAX_RECIPE_STEPS:
            break
    return steps


def normalize_recipe_sources(value):
    if isinstance(value, dict):
        value = [value]
    elif isinstance(value, str):
        value = [value]
    if not isinstance(value, (list, tuple)):
        return []
    sources = []
    for item in value:
        if isinstance(item, dict):
            title = clean_text(first_value(
                item,
                "title", "name", "label", "标题", "名称", "来源名称",
                default="公开来源",
            ), 120)
            raw_url = first_value(
                item,
                "url", "link", "href", "source", "来源", "链接",
                default="",
            )
            url = extract_url(raw_url)
            if not url:
                url = extract_url(first_value(item, "text", "description", "说明", default=""))
        else:
            raw_source = clean_text(item, 512)
            title = "公开来源"
            url = extract_url(raw_source)
            if url and raw_source:
                prefix = raw_source.split(url, 1)[0].strip(" ：:|—-，,;；")
                if prefix:
                    title = clean_text(prefix, 120) or title
        if not url:
            continue
        source = {"title": title or "公开来源", "url": url}
        if source not in sources:
            sources.append(source)
        if len(sources) >= 4:
            break
    return sources


def normalize_discovered_recipe(item, index, ingredients, requested_direction):
    if not isinstance(item, dict):
        return None
    name = clean_text(first_value(
        item,
        "name", "title", "dish", "recipeName",
        "菜名", "菜品", "料理", "名称",
    ), 80)
    steps = normalize_recipe_steps(first_value(
        item,
        "steps", "instructions", "recipeSteps", "做法", "步骤", "烹饪步骤",
        default=[],
    ))
    sources = normalize_recipe_sources(first_value(
        item,
        "sources", "references", "source", "reference", "来源", "参考来源",
        default=[],
    ))
    if not name or not steps or not sources:
        return None
    direction = normalize_recipe_direction(first_value(
        item,
        "direction", "category", "type", "方向", "类别", "分类",
        default=requested_direction,
    ), requested_direction)
    # Prefer the explicit required/core field. A generic `ingredients` or
    # `用料` map often includes oil, salt and other optional pantry items; do
    # not make those silently required for a later local recommendation.
    explicit_core = first_value(
        item,
        "coreIngredients", "requiredIngredients", "核心食材", "必备食材",
        default=None,
    )
    missing = []
    if explicit_core is None:
        core = list(ingredients)
    else:
        raw_core = clean_string_list(explicit_core, max_items=12, max_length=32)
        requested = {ingredient_name(value).casefold() for value in ingredients}
        # Models often put pantry basics (oil, salt, starch) or a more
        # specific cut (for example “猪瘦肉”) in a generic core list. The
        # recipe was searched from this exact ingredient set, so use the
        # confirmed query as the stable local matching key and expose the
        # unconfirmed extras separately for the detail view.
        missing = [item for item in raw_core if ingredient_name(item).casefold() not in requested]
        core = list(ingredients)
    if not core:
        core = list(ingredients)
    seed = "{}|{}|{}".format(name, direction, sources[0]["url"])
    recipe_id = "web-" + hashlib.sha1(seed.encode("utf-8")).hexdigest()[:12]
    return {
        "id": recipe_id,
        "name": name,
        "direction": direction,
        "time": clean_text(first_value(
            item,
            "time", "estimatedTime", "耗时", "时间", "预计时间",
            default="时间以实际情况为准",
        ), 48),
        "reason": clean_text(first_value(
            item,
            "reason", "matchReason", "summary", "适配理由", "说明", "匹配",
            default="根据已确认食材整理",
        ), 120),
        "optional": clean_text(first_value(
            item,
            "optional", "optionalIngredients", "extras", "可选", "可选食材", "配料",
            default="可按口味调整",
        ), 140),
        "target": clean_text(first_value(
            item,
            "target", "result", "doneWhen", "目标", "完成标准", "成品标准", "结果",
            default="达到个人可接受的熟度和口感",
        ), 220),
        "coreIngredients": core,
        "missingIngredients": missing,
        "steps": steps,
        "safetyNotes": clean_string_list(first_value(
            item,
            "safetyNotes", "safety", "safetyTips", "安全提醒", "注意事项",
            default=[],
        ), max_items=4, max_length=160),
        "sources": sources,
        "sourceStatus": "external_draft",
        "draftLabel": "AI整理草稿",
        "retrievedAt": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
    }


def call_deepseek_recipe_discovery(ingredients, direction="any", locale="zh-CN", api_key=None):
    api_key = (api_key or os.environ.get("DEEPSEEK_API_KEY", "")).strip()
    if not api_key:
        raise VisionProxyError(
            "DEEPSEEK_API_KEY_MISSING",
            HTTPStatus.SERVICE_UNAVAILABLE,
            "服务端尚未配置 DEEPSEEK_API_KEY",
        )

    model = os.environ.get("DEEPSEEK_RECIPE_MODEL", DEFAULT_RECIPE_MODEL).strip() or DEFAULT_RECIPE_MODEL
    base_url = os.environ.get("DEEPSEEK_BASE_URL", DEFAULT_BASE_URL).strip().rstrip("/")
    direction = normalize_recipe_direction(direction)
    ingredient_text = "、".join(ingredients)
    instructions = (
        "你是 Food-Cook 的菜谱资料整理助手。你必须使用 web_search 搜索公开网页，"
        "只整理与用户已确认食材相关、适合家庭烹饪的菜谱草稿。不要编造来源，不要整段复制网页，"
        "不要把搜索结果直接当成已验证知识。最终只输出 JSON，不要 Markdown 或解释文字。"
        "JSON 字段名必须严格使用 ASCII 英文，不得翻译成中文：recipes、name、direction、time、reason、"
        "optional、target、coreIngredients、steps、safetyNotes、sources；步骤字段必须使用 name、action、completion。"
        "每个菜谱必须提供 3 到 8 个可执行步骤、每步的完成标准，以及至少一个可访问的公开来源 URL。"
        "如果搜索不到可靠来源，返回 {\"recipes\":[]}。"
    )
    output_shape = {
        "recipes": [{
            "name": "",
            "direction": "stirfry|soup|quick|any",
            "time": "",
            "reason": "",
            "optional": "",
            "target": "",
            "coreIngredients": [""],
            "steps": [{"name": "", "action": "", "completion": ""}],
            "safetyNotes": [""],
            "sources": [{"title": "", "url": "https://..."}],
        }],
    }
    input_text = (
        "已确认食材：{}\n料理方向：{}\n语言：{}\n"
        "请返回最多 3 个不同方案。只返回模板中的英文 JSON 字段，不要改名。JSON 格式：{}"
    ).format(ingredient_text, direction, locale, json.dumps(output_shape, ensure_ascii=False))
    request_payload = {
        "model": model,
        "instructions": instructions,
        "input": input_text,
        "tools": [{"type": "web_search"}],
        "tool_choice": {"type": "web_search"},
        "text": {"format": {"type": "json_object"}},
        "reasoning": {"effort": "low"},
        "temperature": 0.2,
        "max_output_tokens": 3600,
    }
    request_body = json.dumps(request_payload, ensure_ascii=False).encode("utf-8")
    request = urllib_request.Request(
        base_url + "/responses",
        data=request_body,
        headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib_request.urlopen(request, timeout=90) as response:
            response_body = response.read()
    except urllib_error.HTTPError as exc:
        raise VisionProxyError(
            "RECIPE_DISCOVERY_UPSTREAM_ERROR",
            HTTPStatus.BAD_GATEWAY,
            "菜谱搜索服务返回错误（HTTP {}）".format(exc.code),
        )
    except (urllib_error.URLError, TimeoutError):
        raise VisionProxyError(
            "RECIPE_DISCOVERY_UPSTREAM_UNAVAILABLE",
            HTTPStatus.BAD_GATEWAY,
            "暂时无法连接菜谱搜索服务",
        )

    try:
        upstream_payload = json.loads(response_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise VisionProxyError(
            "RECIPE_DISCOVERY_RESPONSE_INVALID",
            HTTPStatus.BAD_GATEWAY,
            "菜谱搜索结果无法读取",
        )
    if upstream_payload.get("status") in {"failed", "incomplete"}:
        raise VisionProxyError(
            "RECIPE_DISCOVERY_RESPONSE_INCOMPLETE",
            HTTPStatus.BAD_GATEWAY,
            "菜谱搜索没有完整返回，请稍后重试",
        )
    parsed = parse_model_json(
        extract_responses_output_text(upstream_payload),
        error_code="RECIPE_DISCOVERY_RESPONSE_INVALID",
        error_message="菜谱搜索结果无法读取",
    )
    raw_recipes = first_value(
        parsed,
        "recipes", "results", "items", "方案", "菜谱", "菜品", "结果",
        default=None,
    ) if isinstance(parsed, dict) else parsed
    # Some responses contain one recipe directly instead of wrapping it in a
    # `recipes` array. Treat that as a one-item result rather than discarding
    # an otherwise usable source-backed recipe.
    if raw_recipes is None and isinstance(parsed, dict):
        has_recipe_shape = bool(
            first_value(parsed, "name", "title", "菜名", "菜品", "料理", "名称")
            and first_value(parsed, "steps", "instructions", "做法", "步骤", "烹饪步骤")
        )
        raw_recipes = [parsed] if has_recipe_shape else None
    if isinstance(raw_recipes, dict):
        raw_recipes = [raw_recipes]
    if not isinstance(raw_recipes, list):
        raise VisionProxyError(
            "RECIPE_DISCOVERY_RESPONSE_INVALID",
            HTTPStatus.BAD_GATEWAY,
            "菜谱搜索结果缺少 recipes 数组",
        )
    recipes = []
    for index, item in enumerate(raw_recipes[:MAX_RECIPE_RESULTS]):
        recipe = normalize_discovered_recipe(item, index, ingredients, direction)
        if recipe:
            recipes.append(recipe)
    if not recipes:
        raise VisionProxyError(
            "RECIPE_DISCOVERY_NO_RESULTS",
            HTTPStatus.UNPROCESSABLE_ENTITY,
            "没有找到带可靠来源的可用菜谱",
        )
    return {
        "recipes": recipes,
        "status": "draft",
        "source": "web_search",
        "model": model,
        "query": {"ingredients": ingredients, "direction": direction, "locale": locale},
    }


def call_deepseek(image, mime, locale="zh-CN", api_key=None):
    api_key = (api_key or os.environ.get("DEEPSEEK_API_KEY", "")).strip()
    if not api_key:
        raise VisionProxyError(
            "DEEPSEEK_API_KEY_MISSING",
            HTTPStatus.SERVICE_UNAVAILABLE,
            "服务端尚未配置 DEEPSEEK_API_KEY",
        )

    model = os.environ.get("DEEPSEEK_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    base_url = os.environ.get("DEEPSEEK_BASE_URL", DEFAULT_BASE_URL).strip().rstrip("/")
    data_url = "data:{};base64,{}".format(mime, base64.b64encode(image).decode("ascii"))
    prompt = (
        "请识别这张图片中清晰可见、适合家庭烹饪的食材和调料。"
        "不要猜测图片中看不清或不存在的对象，不要把碗、刀、桌面等厨具和背景列为食材。"
        "只返回 JSON，不要 Markdown 或解释文字。格式必须是："
        '{"ingredients":["食材"],"seasonings":["调料"],"candidates":["所有可确认对象"]}'
        "。候选名称使用简短中文名；无法确认时返回空数组。"
    )
    request_payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt + " 语言：" + locale},
                    {
                        "type": "image_url",
                        "image_url": {"url": data_url, "detail": "low"},
                    },
                ],
            }
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.1,
        "max_tokens": 512,
    }
    request_body = json.dumps(request_payload, ensure_ascii=False).encode("utf-8")
    request = urllib_request.Request(
        base_url + "/chat/completions",
        data=request_body,
        headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )

    try:
        with urllib_request.urlopen(request, timeout=60) as response:
            response_body = response.read()
    except urllib_error.HTTPError as exc:
        # Never include upstream response text: it may contain user content.
        raise VisionProxyError(
            "DEEPSEEK_UPSTREAM_ERROR",
            HTTPStatus.BAD_GATEWAY,
            "DeepSeek 视觉服务返回错误（HTTP {}）".format(exc.code),
        )
    except (urllib_error.URLError, TimeoutError):
        raise VisionProxyError(
            "DEEPSEEK_UPSTREAM_UNAVAILABLE",
            HTTPStatus.BAD_GATEWAY,
            "暂时无法连接 DeepSeek 视觉服务",
        )

    try:
        upstream_payload = json.loads(response_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise VisionProxyError(
            "DEEPSEEK_RESPONSE_INVALID",
            HTTPStatus.BAD_GATEWAY,
            "视觉模型返回格式无法读取",
        )

    parsed = parse_model_json(extract_message_content(upstream_payload))
    labels = candidate_labels(parsed)
    if not labels:
        raise VisionProxyError(
            "VISION_NO_CANDIDATES",
            HTTPStatus.UNPROCESSABLE_ENTITY,
            "没有识别到可确认的食材或调料",
        )
    return {"candidates": labels, "ingredients": labels, "model": model}


class FoodCookHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=STATIC_ROOT, **kwargs)

    def end_headers(self):
        if not self.path.rstrip("/").startswith("/api/"):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def handle_contract_validation(self):
        """Normalize a versioned DTO without persisting it.

        The endpoint is intentionally small and local-only for now.  It gives
        the prototype a real server boundary while leaving authentication,
        ownership, database writes, and media storage for the next layer.
        """
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            content_length = 0
        if content_length <= 0:
            json_response(self, HTTPStatus.LENGTH_REQUIRED, {"error": "REQUEST_BODY_REQUIRED"})
            return
        if content_length > MAX_CONTRACT_REQUEST_BYTES:
            json_response(
                self,
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                {
                    "error": "CONTRACT_REQUEST_TOO_LARGE",
                    "message": "数据契约请求内容过大",
                },
            )
            self.close_connection = True
            return

        try:
            body = self.rfile.read(content_length)
            payload = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            json_response(
                self,
                HTTPStatus.BAD_REQUEST,
                {
                    "error": "CONTRACT_JSON_INVALID",
                    "message": "数据契约请求格式不正确",
                },
            )
            return

        if not isinstance(payload, dict):
            json_response(
                self,
                HTTPStatus.BAD_REQUEST,
                {
                    "error": "CONTRACT_JSON_INVALID",
                    "message": "数据契约请求必须是 JSON 对象",
                },
            )
            return

        entity = str(payload.get("entity") or "tutorialDraft").strip()
        data = payload.get("data")
        if data is None:
            data = payload.get("payload")
        if data is None:
            # Allow callers to post a draft directly, while still supporting
            # the explicit {entity, data} envelope used by future clients.
            data = {key: value for key, value in payload.items() if key != "entity"}

        try:
            if entity in {"tutorialDraft", "tutorial", "draft"}:
                if not isinstance(data, dict):
                    raise ContractError("CONTRACT_DATA_INVALID", "教程草稿数据必须是 JSON 对象")
                validation = validate_tutorial_draft(data)
                response = {
                    "ok": validation["ok"],
                    "schemaVersion": CONTRACT_SCHEMA_VERSION,
                    "entity": "tutorialDraft",
                    "data": validation["draft"],
                    "errors": validation["errors"],
                }
                json_response(self, HTTPStatus.OK if validation["ok"] else HTTPStatus.UNPROCESSABLE_ENTITY, response)
                return

            if entity in {"measurement", "measurementSpec"}:
                response = {
                    "ok": True,
                    "schemaVersion": CONTRACT_SCHEMA_VERSION,
                    "entity": "measurement",
                    "data": normalize_measurement(data),
                    "errors": [],
                }
                json_response(self, HTTPStatus.OK, response)
                return

            if entity in {"recipeObject", "object"}:
                normalized = normalize_recipe_object(data)
                errors = [] if normalized["objectKey"] else ["对象缺少稳定 objectKey"]
                response = {
                    "ok": not errors,
                    "schemaVersion": CONTRACT_SCHEMA_VERSION,
                    "entity": "recipeObject",
                    "data": normalized,
                    "errors": errors,
                }
                json_response(self, HTTPStatus.OK if not errors else HTTPStatus.UNPROCESSABLE_ENTITY, response)
                return

            if entity in {"personalRecords", "personalRecord"}:
                if entity == "personalRecord":
                    normalized = normalize_personal_meal_record(data)
                    errors = []
                    if not normalized["date"]:
                        errors.append("个人记录缺少日期")
                    if not normalized["dish"]:
                        errors.append("个人记录缺少菜名")
                    result = normalized
                else:
                    result = normalize_personal_records_storage(data)
                    errors = []
                    raw_records = data if isinstance(data, list) else (
                        data.get("records") if isinstance(data, dict) and isinstance(data.get("records"), list) else []
                    )
                    for index, record in enumerate(raw_records[:100]):
                        normalized_record = normalize_personal_meal_record(record)
                        if not normalized_record["date"] or not normalized_record["dish"]:
                            errors.append("个人记录第 {} 项缺少日期或菜名".format(index + 1))
                response = {
                    "ok": not errors,
                    "schemaVersion": CONTRACT_SCHEMA_VERSION,
                    "entity": entity,
                    "data": result,
                    "errors": errors,
                }
                json_response(self, HTTPStatus.OK if not errors else HTTPStatus.UNPROCESSABLE_ENTITY, response)
                return

            if entity in {"externalRecipeDraft", "recipeDraft"}:
                if not isinstance(data, dict):
                    raise ContractError("CONTRACT_DATA_INVALID", "外部菜谱草稿数据必须是 JSON 对象")
                response = {
                    "ok": True,
                    "schemaVersion": CONTRACT_SCHEMA_VERSION,
                    "entity": "externalRecipeDraft",
                    "data": normalize_external_recipe_draft(data),
                    "errors": [],
                }
                json_response(self, HTTPStatus.OK, response)
                return

            raise ContractError(
                "CONTRACT_ENTITY_UNSUPPORTED",
                "不支持的数据契约实体：{}".format(entity),
            )
        except ContractError as exc:
            json_response(
                self,
                HTTPStatus.BAD_REQUEST,
                {
                    "error": exc.code,
                    "message": exc.message,
                    "schemaVersion": CONTRACT_SCHEMA_VERSION,
                    "errors": exc.details,
                },
            )
        except Exception:
            print("Unexpected /api/contract/validate error", file=sys.stderr)
            json_response(
                self,
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {
                    "error": "CONTRACT_VALIDATION_INTERNAL_ERROR",
                    "message": "数据契约校验服务内部错误",
                },
            )

    def _read_persistence_json(self):
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            content_length = 0
        if content_length <= 0:
            json_response(self, HTTPStatus.LENGTH_REQUIRED, {"error": "REQUEST_BODY_REQUIRED"})
            return None
        if content_length > MAX_PERSISTENCE_REQUEST_BYTES:
            json_response(
                self,
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                {
                    "error": "DATA_REQUEST_TOO_LARGE",
                    "message": "数据保存请求内容过大",
                },
            )
            self.close_connection = True
            return None
        try:
            body = self.rfile.read(content_length)
            payload = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            json_response(
                self,
                HTTPStatus.BAD_REQUEST,
                {"error": "DATA_JSON_INVALID", "message": "数据保存请求格式不正确"},
            )
            return None
        if not isinstance(payload, dict):
            json_response(
                self,
                HTTPStatus.BAD_REQUEST,
                {"error": "DATA_JSON_INVALID", "message": "数据保存请求必须是 JSON 对象"},
            )
            return None
        return payload

    def handle_persistence_get(self, entity, item_id=None):
        try:
            store = get_data_store()
            if item_id:
                data = store.get_entity(entity, item_id)
                if data is None:
                    json_response(
                        self,
                        HTTPStatus.NOT_FOUND,
                        {"error": "DATA_NOT_FOUND", "message": "未找到对应的数据记录"},
                    )
                    return
                json_response(
                    self,
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "schemaVersion": CONTRACT_SCHEMA_VERSION,
                        "entity": entity,
                        "data": data,
                        "meta": {"revision": store.get_revision(entity, item_id)},
                    },
                )
                return

            query = parse_qs(urlparse(self.path).query)
            limit = query.get("limit", ["100"])[0]
            items = store.list_entity(entity, limit)
            json_response(
                self,
                HTTPStatus.OK,
                {
                    "ok": True,
                    "schemaVersion": CONTRACT_SCHEMA_VERSION,
                    "entity": entity,
                    "items": items,
                    "count": len(items),
                },
            )
        except StoreError as exc:
            json_response(
                self,
                HTTPStatus.SERVICE_UNAVAILABLE if exc.code == "DATA_STORE_UNAVAILABLE" else HTTPStatus.BAD_REQUEST,
                {"error": exc.code, "message": exc.message},
            )
        except Exception:
            print("Unexpected persistence GET error", file=sys.stderr)
            json_response(
                self,
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": "DATA_STORE_INTERNAL_ERROR", "message": "数据读取服务内部错误"},
            )

    def handle_persistence_history_get(self, entity, item_id):
        try:
            store = get_data_store()
            if store.get_entity(entity, item_id) is None:
                json_response(
                    self,
                    HTTPStatus.NOT_FOUND,
                    {"error": "DATA_NOT_FOUND", "message": "未找到对应的数据记录"},
                )
                return
            query = parse_qs(urlparse(self.path).query)
            history = store.list_history(entity, item_id, query.get("limit", ["100"])[0])
            json_response(
                self,
                HTTPStatus.OK,
                {
                    "ok": True,
                    "schemaVersion": CONTRACT_SCHEMA_VERSION,
                    "entity": entity,
                    "id": item_id,
                    "items": history,
                    "count": len(history),
                },
            )
        except StoreError as exc:
            json_response(
                self,
                HTTPStatus.SERVICE_UNAVAILABLE if exc.code == "DATA_STORE_UNAVAILABLE" else HTTPStatus.BAD_REQUEST,
                {"error": exc.code, "message": exc.message},
            )
        except Exception:
            print("Unexpected persistence history GET error", file=sys.stderr)
            json_response(
                self,
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": "DATA_STORE_INTERNAL_ERROR", "message": "数据历史读取服务内部错误"},
            )

    def _expected_revision(self, payload):
        raw = payload.get("expectedRevision")
        if raw is None and isinstance(payload.get("meta"), dict):
            raw = payload["meta"].get("expectedRevision")
        if raw is None:
            raw = self.headers.get("If-Match")
        if raw is None or str(raw).strip() in {"", "*"}:
            return None
        text = str(raw).strip().strip('"')
        try:
            revision = int(text)
        except (TypeError, ValueError) as exc:
            raise ContractError("DATA_REVISION_INVALID", "expectedRevision 必须是非负整数") from exc
        if revision < 0:
            raise ContractError("DATA_REVISION_INVALID", "expectedRevision 必须是非负整数")
        return revision

    def handle_persistence_post(self, entity):
        payload = self._read_persistence_json()
        if payload is None:
            return
        data = payload.get("data") if "data" in payload else payload
        try:
            expected_revision = self._expected_revision(payload)
            store = get_data_store()
            stored = store.save_entity(entity, data, expected_revision)
            revision = store.get_revision(entity, stored["id"])
            json_response(
                self,
                HTTPStatus.CREATED,
                {
                    "ok": True,
                    "schemaVersion": CONTRACT_SCHEMA_VERSION,
                    "entity": entity,
                    "data": stored,
                    "meta": {"revision": revision},
                },
            )
        except StoreConflictError as exc:
            json_response(
                self,
                HTTPStatus.CONFLICT,
                {
                    "ok": False,
                    "error": exc.code,
                    "message": exc.message,
                    "schemaVersion": CONTRACT_SCHEMA_VERSION,
                    "entity": entity,
                    "currentRevision": exc.current_revision,
                },
            )
        except ContractError as exc:
            json_response(
                self,
                HTTPStatus.UNPROCESSABLE_ENTITY,
                {
                    "ok": False,
                    "error": exc.code,
                    "message": exc.message,
                    "schemaVersion": CONTRACT_SCHEMA_VERSION,
                    "entity": entity,
                    "errors": exc.details,
                },
            )
        except StoreError as exc:
            json_response(
                self,
                HTTPStatus.SERVICE_UNAVAILABLE if exc.code == "DATA_STORE_UNAVAILABLE" else HTTPStatus.BAD_REQUEST,
                {"error": exc.code, "message": exc.message},
            )
        except Exception:
            print("Unexpected persistence POST error", file=sys.stderr)
            json_response(
                self,
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": "DATA_STORE_INTERNAL_ERROR", "message": "数据保存服务内部错误"},
            )

    def do_OPTIONS(self):
        path = urlparse(self.path).path.rstrip("/")
        if (
            path in {"/api/vision", "/api/recipe-discovery", "/api/contract/validate"}
            or persistence_route(path)[0]
            or persistence_history_route(path)[0]
        ):
            self.send_response(HTTPStatus.NO_CONTENT)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
            self.end_headers()
            return
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self):
        path = urlparse(self.path).path.rstrip("/")
        history_entity, history_id = persistence_history_route(self.path)
        if history_entity:
            json_response(
                self,
                HTTPStatus.METHOD_NOT_ALLOWED,
                {"error": "DATA_HISTORY_READ_ONLY", "message": "数据历史只支持读取"},
            )
            return
        persistence_entity, persistence_id = persistence_route(self.path)
        if persistence_entity:
            if persistence_id:
                json_response(
                    self,
                    HTTPStatus.METHOD_NOT_ALLOWED,
                    {"error": "DATA_COLLECTION_ONLY", "message": "只能向数据集合地址提交保存请求"},
                )
            else:
                self.handle_persistence_post(persistence_entity)
            return
        if path == "/api/contract/validate":
            self.handle_contract_validation()
            return
        if path == "/api/recipe-discovery":
            self.handle_recipe_discovery()
            return
        if path != "/api/vision":
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            content_length = 0
        if content_length <= 0:
            json_response(self, HTTPStatus.LENGTH_REQUIRED, {"error": "REQUEST_BODY_REQUIRED"})
            return
        if content_length > MAX_REQUEST_BYTES:
            json_response(
                self,
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                {"error": "REQUEST_TOO_LARGE", "message": "上传请求不能超过 36MB"},
            )
            self.close_connection = True
            return

        try:
            body = self.rfile.read(content_length)
            image, mime, _filename = parse_multipart_image(
                self.headers.get("Content-Type", ""), body
            )
            result = call_deepseek(
                image,
                mime,
                self.headers.get("X-Locale", "zh-CN"),
                request_api_key(self),
            )
            json_response(self, HTTPStatus.OK, result)
        except VisionProxyError as exc:
            json_response(
                self,
                exc.status,
                {"error": exc.code, "message": exc.message},
            )
        except Exception:
            # Keep implementation details and credentials out of the browser.
            print("Unexpected /api/vision error", file=sys.stderr)
            json_response(
                self,
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": "VISION_PROXY_INTERNAL_ERROR", "message": "图片识别服务内部错误"},
            )

    def handle_recipe_discovery(self):
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            content_length = 0
        if content_length <= 0:
            json_response(self, HTTPStatus.LENGTH_REQUIRED, {"error": "REQUEST_BODY_REQUIRED"})
            return
        if content_length > MAX_RECIPE_REQUEST_BYTES:
            json_response(
                self,
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                {"error": "RECIPE_DISCOVERY_REQUEST_TOO_LARGE", "message": "菜谱搜索请求内容过大"},
            )
            self.close_connection = True
            return

        try:
            body = self.rfile.read(content_length)
            payload = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            json_response(
                self,
                HTTPStatus.BAD_REQUEST,
                {"error": "RECIPE_DISCOVERY_JSON_INVALID", "message": "菜谱搜索请求格式不正确"},
            )
            return
        if not isinstance(payload, dict):
            json_response(
                self,
                HTTPStatus.BAD_REQUEST,
                {"error": "RECIPE_DISCOVERY_JSON_INVALID", "message": "菜谱搜索请求格式不正确"},
            )
            return

        raw_ingredients = payload.get("ingredients")
        if not isinstance(raw_ingredients, list):
            json_response(
                self,
                HTTPStatus.BAD_REQUEST,
                {"error": "RECIPE_DISCOVERY_INGREDIENTS_REQUIRED", "message": "请先确认至少一种食材"},
            )
            return
        ingredients = []
        for value in raw_ingredients[:20]:
            clean_value = clean_text(value, 32)
            if clean_value and clean_value not in ingredients:
                ingredients.append(clean_value)
        if not ingredients:
            json_response(
                self,
                HTTPStatus.BAD_REQUEST,
                {"error": "RECIPE_DISCOVERY_INGREDIENTS_REQUIRED", "message": "请先确认至少一种食材"},
            )
            return
        direction = normalize_recipe_direction(payload.get("direction"), "any")
        locale = clean_text(payload.get("locale") or "zh-CN", 16) or "zh-CN"
        try:
            result = call_deepseek_recipe_discovery(
                ingredients,
                direction,
                locale,
                request_api_key(self),
            )
            json_response(self, HTTPStatus.OK, result)
        except VisionProxyError as exc:
            json_response(
                self,
                exc.status,
                {"error": exc.code, "message": exc.message},
            )
        except Exception:
            print("Unexpected /api/recipe-discovery error", file=sys.stderr)
            json_response(
                self,
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": "RECIPE_DISCOVERY_INTERNAL_ERROR", "message": "菜谱搜索服务内部错误"},
            )

    def do_GET(self):
        path = urlparse(self.path).path.rstrip("/")
        if path == "/health":
            json_response(
                self,
                HTTPStatus.OK,
                {
                    "ok": True,
                    "visionConfigured": bool(os.environ.get("DEEPSEEK_API_KEY", "").strip()),
                    "model": os.environ.get("DEEPSEEK_MODEL", DEFAULT_MODEL),
                    "recipeDiscoveryConfigured": bool(os.environ.get("DEEPSEEK_API_KEY", "").strip()),
                    "recipeModel": os.environ.get("DEEPSEEK_RECIPE_MODEL", DEFAULT_RECIPE_MODEL),
                    "contractConfigured": True,
                    "contractSchemaVersion": CONTRACT_SCHEMA_VERSION,
                    "storageConfigured": True,
                    "storageBackend": "sqlite",
                    "storageSchemaVersion": STORE_SCHEMA_VERSION,
                },
            )
            return
        history_entity, history_id = persistence_history_route(self.path)
        if history_entity:
            self.handle_persistence_history_get(history_entity, history_id)
            return
        persistence_entity, persistence_id = persistence_route(self.path)
        if persistence_entity:
            self.handle_persistence_get(persistence_entity, persistence_id)
            return
        super().do_GET()

    def log_message(self, format_string, *args):
        # Keep normal request logs, but never log request bodies or headers.
        super().log_message(format_string, *args)


def main():
    parser = argparse.ArgumentParser(description="Food-Cook prototype + DeepSeek vision proxy")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=4173)
    args = parser.parse_args()
    load_dotenv()
    if not os.path.isdir(STATIC_ROOT):
        raise SystemExit("找不到 prototypes 目录：{}".format(STATIC_ROOT))
    get_data_store()
    server = ThreadingHTTPServer((args.host, args.port), FoodCookHandler)
    print("Food-Cook server: http://{}:{}/".format(args.host, args.port))
    print("Vision endpoint:  POST /api/vision")
    print("Recipe endpoint:  POST /api/recipe-discovery")
    print("Contract endpoint: POST /api/contract/validate")
    print("Storage endpoints: /api/tutorial-drafts, /api/external-recipe-drafts, /api/personal-meal-records")
    print("DeepSeek model:   {}".format(os.environ.get("DEEPSEEK_MODEL", DEFAULT_MODEL)))
    print("Recipe model:     {}".format(os.environ.get("DEEPSEEK_RECIPE_MODEL", DEFAULT_RECIPE_MODEL)))
    print("Vision configured: {}".format(bool(os.environ.get("DEEPSEEK_API_KEY", "").strip())))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Food-Cook server")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
