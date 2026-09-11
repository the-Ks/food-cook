# Food-Cook 正式数据契约 v1

> 状态：原型、本地服务端 DTO 校验、SQLite 持久化和本地备份适配器已接入；账号、权限、云同步和生产数据库尚未实现。
> 版本：`schemaVersion = 1`  
> 目的：让 P-01、P-02、P-03 和共用烹饪层在跨页面、跨设备和后续 API 接入时使用同一套领域数据，而不是靠页面文案互相猜测。

## 1. 契约边界

页面内部可以暂时保留旧字段（例如 `measurement.mode/value`、`items` 和画布用的 `group-*` ID），但在页面边界、草稿保存和服务端 API 交互时必须带版本化字段。旧字段只是兼容层，不是新的数据来源。

当前原型的共享适配器是 [`prototypes/shared/data-contract.js`](../prototypes/shared/data-contract.js)，服务端对应实现是 [`tools/data_contract.py`](../tools/data_contract.py)。两端提供同一版规范化和校验函数；正式实现仍需把规则收敛到领域包，并在持久化 API 上复用。

## 2. 实体关系

```text
RecipeVersion / ExternalRecipeDraft
  └─ TutorialDraft
       ├─ objects[]        一份教程的对象池（食材、调料、厨具）
       ├─ steps[]          有顺序和依赖关系的教程步骤
       │    └─ objectRefs[] 引用对象池，不复制对象身份
       └─ improvementDiffs[] 相对父料理版本的结构化改动

PersonalMealRecord       吃饭完成后的个人记录，与教程/版本生命周期独立
```

## 3. 对象与计量

### 3.1 `RecipeObject`

```json
{
  "schemaVersion": 1,
  "objectKey": "ingredient:tomato",
  "id": "object-17",
  "sourceType": "ingredient",
  "sourceId": "tomato",
  "label": "番茄",
  "hint": "蔬菜 / 果菜",
  "measurement": {
    "kind": "range",
    "value": null,
    "min": "1",
    "max": "3",
    "unit": "个",
    "display": "1～3个",
    "original": "1~3个",
    "legacyMode": "custom",
    "manual": true,
    "inferred": false
  },
  "originalText": "番茄 1~3个",
  "confidence": "high",
  "provenance": null
}
```

`objectKey` 是跨页面稳定身份，不能使用展示名称。内置对象使用 `sourceType:sourceId`；用户新增对象使用 `custom:<uuid>`，改名不改变 key。

### 3.2 `MeasurementSpec`

| `kind` | 含义 | 示例 |
|---|---|---|
| `single` | 单一数量，可带单位 | `2个`、`500ml` |
| `range` | 作者明确给出的上下限 | `1～3个` |
| `custom` | 比例、模糊表达或暂无法解析的原话 | `一小撮`、`按口味` |
| `optional` | 本对象可以不填数量 | 水的空量 |

规则：

1. `display` 是当前可读表达；`original` 永远保留作者原话。
2. `1~3个`、`1-3个`、`1至3个` 等只规范显示为 `1～3个`，不能只保存一个端点。
3. `range` 的 `min/max` 只有在可解析时才填写；不能解析时仍保留 `custom + display`。
4. 水可以是 `optional`；这不代表所有液体、调料都可省略。
5. `manual` 表示用户确认/修改过；`inferred` 表示模型或规则推断。重新整理不能覆盖 `manual: true` 的计量。

## 4. 教程草稿

### 4.1 `TutorialDraft`

```json
{
  "schemaVersion": 1,
  "id": "tutorial:tomato-eggs-v1",
  "tutorialObject": "番茄炒蛋",
  "title": "番茄炒蛋 · 可复做教程",
  "target": "鸡蛋嫩、番茄出汁",
  "parentRecipeId": "tomato-eggs-v1",
  "workflowMode": "innovation-improve",
  "source": "p02",
  "objects": [],
  "steps": [],
  "improvementDiffs": [],
  "provenance": { "entrySource": "innovation", "parentRecipeId": "tomato-eggs-v1" },
  "status": "draft",
  "createdAt": null,
  "updatedAt": "2026-09-02T00:00:00.000Z"
}
```

### 4.2 `TutorialStep`

```json
{
  "schemaVersion": 1,
  "id": "step-group-2",
  "legacyId": "step-group-2",
  "groupId": "group-2",
  "order": 2,
  "dependsOn": ["step-group-1"],
  "title": "炒鸡蛋",
  "instructions": "锅中加入食用油，倒入蛋液并推动成块。",
  "doneWhen": "鸡蛋凝固但仍保持柔软。",
  "objectRefs": [
    {
      "objectKey": "ingredient:egg",
      "sourceType": "ingredient",
      "sourceId": "egg",
      "label": "鸡蛋",
      "role": null,
      "measurement": { "kind": "single", "value": "2", "unit": "个", "display": "2个", "original": "2个" }
    }
  ],
  "media": [],
  "referenceStepId": "reference-step-2",
  "template": "custom",
  "source": "innovation-seed"
}
```

步骤通过 `objectRefs[].objectKey` 引用对象池；不再把“番茄”这种展示名称当成关系。`dependsOn` 只使用 `step-*` ID，画布的 `group-*` 只留在兼容字段中。需要并行时，一个步骤可以依赖多个前置步骤。

## 5. 改进差异

```json
{
  "schemaVersion": 1,
  "id": null,
  "kind": "text",
  "targetId": "step-group-2",
  "field": "detail",
  "objectKey": null,
  "before": "锅中加入食用油，倒入蛋液并推动成块。",
  "after": "锅中加入食用油，撒入少量盐，倒入蛋液并推动成块。",
  "summary": "具体操作已调整",
  "confirmed": true
}
```

允许的 `kind`：`text`、`measurement`、`step_added`、`step_removed`、`step_reordered`。`changeNote` 仍可作为展示兜底，但正式版本的事实来源必须是 `improvementDiffs[]`；这样新增盐、修改数量、删步骤和调顺序不会互相覆盖。

## 6. 外部菜品草稿

网页搜索结果只能是未验证草稿：

```json
{
  "schemaVersion": 1,
  "sourceStatus": "external_draft",
  "confirmationRequired": true,
  "provenance": {
    "kind": "web_search",
    "status": "unverified",
    "urls": ["https://example.com/recipe"],
    "retrievedAt": "2026-09-02T00:00:00.000Z",
    "model": "deepseek-v4-flash"
  }
}
```

搜索结果整理完成后即可写入当前设备的本机草稿区，并保留一条“联网菜品记录”；但外部草稿必须先由用户查看来源并确认，才能进入执行。自动保存的草稿后续可作为本机推荐来源，但不能静默升级为已验证菜品或覆盖本地版本。草稿可附带 `missingIngredients`，用于提示模型整理出的未确认配料。

## 7. 个人用餐记录

```json
{
  "schemaVersion": 1,
  "id": "meal-1720000000000-a1b2c3",
  "date": "2026-09-02",
  "mealSlot": "dinner",
  "meal": "晚饭",
  "dish": "番茄炒蛋",
  "photo": "data:image/jpeg;base64,...",
  "photoName": "finished.jpg",
  "createdAt": "2026-09-02T10:00:00.000Z",
  "updatedAt": "2026-09-02T10:05:00.000Z"
}
```

当前共用烹饪页把旧的本机数组读成统一结构，并以 `{schemaVersion, records[]}` 保存，最多保留 100 条。日期、早/午/晚饭和菜名是记录主字段；照片可选。账号同步、冲突策略和媒体对象存储暂不在本轮契约内。

## 7.1 本地备份 envelope

原型使用 [`prototypes/shared/local-backup.js`](../prototypes/shared/local-backup.js) 和独立的本地数据页提供设备迁移入口。备份只收集以下持久化 key：

- `food-cook:recipe-drafts`：外部菜品草稿列表。
- `food-cook:recipe-discovery-history`：每次联网整理的批次记录（最多 100 批）。
- `food-cook:personal-records`：个人用餐记录（导入时合并并保留较新的同条记录）。
- `food-cook:p03:draft:*`：按料理名称分组的教程草稿。
- `food-cook:voice-preference`：本机语音偏好，不影响领域数据。

导出的格式为：

```json
{
  "format": "food-cook-local-backup",
  "version": 1,
  "schemaVersion": 1,
  "app": "Food-Cook",
  "exportedAt": "2026-09-03T00:00:00.000Z",
  "entries": [{ "key": "food-cook:personal-records", "value": { "records": [] } }]
}
```

导入默认采用合并策略，不删除本机数据；会拒绝非 Food-Cook 格式、未知版本和不支持的 key。会话回传、URL 参数、API Key 和其他站点存储不进入备份。正式 App 仍需补充加密/敏感媒体策略、版本迁移和真机重装验证。

## 8. 校验不变量

1. 所有实体带 `schemaVersion`；升级必须提供迁移函数，不能直接覆盖旧数据。
2. 步骤 ID 唯一；依赖必须指向存在的步骤，不能自依赖或形成循环。
3. 对象 key 唯一；步骤引用的对象必须存在于 `objects[]`。
4. 数量范围不能出现可解析的 `min > max`；范围不得降级成单值。
5. 用户已确认的手动计量、步骤文字和差异不能被 AI 重新整理静默清空。
6. `parentRecipeId` 只读引用父版本；保存教程/创新版本生成新实体，不修改父版本。
7. 外部来源必须保留 URL、检索时间、模型和未验证状态；无来源的 AI 文本不能伪装成已验证内容。
8. 个人用餐记录与教程/料理版本解耦，普通吃饭不因契约存在而变成强制记录。

## 9. 原型接入与待补强点

| 边界 | 现在的接入 |
|---|---|
| P-03 暂存步骤 | 保留旧 `items/dependsOn`，同时写入 `objectRefs/dependsOnStepIds/schemaVersion` |
| P-03 → P-02 | 回传 `objects`、规范化 `steps`、`improvementDiffs` 和完整 `tutorialDraft`；P-02 兼容旧 `objectLabels` |
| P-01 外部草稿 | 保存时写入来源和 `confirmationRequired`，加载同时兼容旧数组 |
| 共用烹饪 → 个人记录 | 读取旧数组或新 envelope，保存为版本化 `{records[]}` |
| 本地数据管理页 | `local-backup.js` 以 `food-cook-local-backup v1` 导出/合并导入持久化 key |
| 服务端 DTO 边界 | `POST /api/contract/validate` 接收 `{entity, data}`，只规范化/校验，不写入数据库 |
| 服务端本地持久化 | SQLite 原型仓储接收教程草稿、外部菜谱草稿和个人记录，先过 DTO 校验再写入 `tmp/food-cook.sqlite3` |

仍需在服务端补齐：账号归属和权限、生产数据库 schema/迁移、版本历史/并发冲突、媒体上传地址、草稿升级为已验证菜品的审核状态，以及 `objectKey` 的跨设备生成策略。P-02 现在优先渲染 `improvementDiffs[]`，`changeNote` 仅作为旧 payload 的展示兜底，避免自由文本成为事实来源。

## 10. 本地持久化 API（原型）

`tools/vision_proxy_server.py` 在本地提供以下接口；写入接口先调用 `tools/data_store.py` 的契约校验和规范化，再以 canonical DTO JSON 保存。默认数据库位于被忽略的 `tmp/food-cook.sqlite3`，可用 `FOOD_COOK_DB_PATH` 指定路径。

| 方法 | 路径 | 作用 |
|---|---|---|
| `POST` | `/api/tutorial-drafts` | 保存/更新教程草稿，返回 201 和 canonical `data` |
| `GET` | `/api/tutorial-drafts?limit=100` | 按更新时间读取教程草稿列表 |
| `GET` | `/api/tutorial-drafts/:id` | 读取单份教程草稿，返回 `meta.revision` |
| `GET` | `/api/tutorial-drafts/:id/history` | 读取该草稿的版本快照历史 |
| `POST` | `/api/external-recipe-drafts` | 保存外部搜索草稿，强制 `external_draft + confirmationRequired` |
| `GET` | `/api/external-recipe-drafts` | 读取外部菜谱草稿列表 |
| `POST` | `/api/personal-meal-records` | 保存个人用餐记录，日期和菜名为必填 |
| `GET` | `/api/personal-meal-records` | 读取个人用餐记录列表 |

更新已有记录时可在 body 传 `expectedRevision`，或使用 `If-Match` 请求头；版本不一致返回 409，并保留旧版本快照。当前接口没有账号认证、所有权隔离、删除/回滚、媒体对象存储或云同步能力，只用于本地原型验证；部署到服务器前必须替换本地身份和数据库策略。
