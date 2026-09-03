# 领域模型

## 1. 核心对象

| 对象 | 定义 | 关键属性 |
|---|---|---|
| **User** | 使用 Food-Cook 的人。 | 身份、偏好、权限、可见范围 |
| **Recipe** | 一道料理的稳定身份。 | 名称、来源、分类、创建者 |
| **RecipeVersion** | 料理的一个具体版本。 | 父版本、食材、比例、步骤、目标结果、状态 |
| **Branch** | 从某版本开始的独立改良路径。 | 发起者、权限、当前版本 |
| **ExecutionProfile** | 某种厨具或环境下的执行适配。 | 设备、火源、替代步骤、时间差异 |
| **CookSession** | 用户带着一个明确目的开始的一次烹饪任务；烹饪模式只是它的共用执行界面。 | 意图模式、来源类型/来源 ID、角色、记录策略、开始/结束、进度、状态 |
| **PersonalMealRecord** | 用户主动保存的一次个人用餐记录，不等同于教程或公开成果。 | 日期、用餐时段、菜名、可选成品照片、保存时间、可见范围 |
| **ExperimentRun** | 一次实际试做及其过程记录。 | 实际用料、设备、时间、偏差 |
| **StepEvidence** | 与步骤绑定的照片、动图、视频、计时或备注。 | 步骤、证据类型、可见范围 |
| **OutcomeReport** | 试做结束后的结果和原因记录。 | 结果、口感、味道、失败原因、备注 |
| **ChangeProposal** | 等待原作者审核的结构化改动。 | 父版本、改动集合、提案人、状态 |
| **Suggestion** | 基于证据生成的有限原因提示。 | 证据、提示文本、不确定性、状态 |
| **Publication** | 用户主动发布到广场或未来市场的内容。 | 内容类型、来源、可见范围、权限 |
| **TutorialDraft** | 用户明确进入教程模式后形成的、尚未发布的教程草稿。 | 教程对象、名称、目标结果、记录状态 |
| **CookingDirection** | 用户在推荐前选择的料理方向，例如汤或炒菜。 | 推荐筛选条件 |
| **ModuleDefinition** | 步骤卡内可选的工艺模板或对象候选定义。 | 标签、工艺提示、类别 |
| **ModulePlacement** | 某个材料、调料或设备被放入步骤后的实例。 | 所属步骤、顺序、数量、是否可选、来源 |
| **TutorialCapture** | S50 中央“原始记录”及其 AI 整理结果；保留用户原话、未识别片段、候选对象和步骤草稿。 | 原话、候选对象、草稿步骤、确认状态、来源 |
| **ObjectPoolItem** | S50 唯一记录画布中的食材、调料或设备对象；来自 AI 确认或外围抽屉手动补充。对象池是数据模型，不是第二个视觉画布。 | 来源、确认状态、计量、位置 |
| **CanvasGroup** | S51 线性流程中的独立步骤，可按需套用工艺模板。首版模板为备料、组合、腌制、烹调、收尾和自定义。 | 模板类型、顺序、关联对象、说明、完成标准、素材 |
| **CanvasPlacement** | 对象池对象与步骤之间的关联副本；不再作为用户逐步拖放对象的必经实体。 | 来源对象、步骤、顺序、计量快照 |
| **MeasurementSpec** | 作者对某个画布对象的弹性用量或设备数量表达。 | 模式、原始值、比例基准 |

## 2. 关系

```text
User
 ├─ creates → Recipe
 ├─ creates → RecipeVersion / Branch
 ├─ starts → CookSession
 ├─ saves → PersonalMealRecord
 └─ publishes → Publication

Recipe
 └─ has many → RecipeVersion

RecipeVersion
 ├─ has parent → RecipeVersion (except root)
 ├─ has many → ExecutionProfile
 ├─ is used by → CookSession
 ├─ receives → ChangeProposal
 └─ is described by → Publication

ModuleDefinition
 └─ placed as → ModulePlacement
       └─ structures → TutorialDraft / Publication

TutorialCapture
 ├─ confirmed as → ObjectPoolItem
 └─ drafts → CanvasGroup

ObjectPoolItem
 └─ may link → CanvasPlacement
       └─ belongs to → CanvasGroup
             └─ structures → TutorialDraft

TutorialDraft
 └─ may be executed by → CookSession (教程预览/验证)

CookSession
 ├─ may select → CookingDirection
 ├─ may produce → PersonalMealRecord (eat 模式，用户主动保存)
 └─ may produce → ExperimentRun
      ├─ has many → StepEvidence
      └─ produces → OutcomeReport

OutcomeReport + RecipeVersion baseline
 └─ may produce → Suggestion

ChangeProposal
 └─ accepted by owner → new RecipeVersion
```

## 3. 不可破坏的领域约束

1. `RecipeVersion` 创建后不被覆盖；修改必须产生子版本。
2. `ChangeProposal` 被采纳时生成新版本，父版本和提案仍可追溯。
3. `CookSession.intent_mode` 只能是 `eat`、`remix` 或 `tutorial`。
4. `eat` 模式不自动产生教程，也不要求步骤证据。
5. `tutorial` 模式必须由用户主动开始，教程发布前必须经过用户确认。
6. `Suggestion` 必须关联至少一条可展示的证据；没有证据就不输出原因判断。
7. `Publication` 的内容类型不能互相隐式转换：成品展示不是教程，料理版本也不自动成为教程。
8. 步骤卡内的模板提示不是本次料理的实际材料或设备，只有产生 `ModulePlacement` 后才生效。
9. `CookingDirection`（S15）是推荐前的方向条件，不等同于 `ModulePlacement`（S50 教程配置）。
10. 汤、炒菜、简餐等 `CookingDirection` 不作为 S50 的工具栏模块或教程材料。
11. `TutorialDraft` 必须由用户明确进入，可从多个入口创建；入口不同不改变教程模式的含义。
12. 已有料理带入 `TutorialDraft` 的内容只是待确认初稿，确认后才产生对象池对象或步骤关联。
13. `TutorialCapture` 的 AI 候选必须经用户确认才能产生 `ObjectPoolItem`；外围抽屉手动加入的对象可与 AI 结果共存，重新整理不得覆盖。
14. `ObjectPoolItem` 不表达步骤顺序；`CanvasPlacement` 只记录对象与 S51 步骤的关联快照，不要求用户在每一步重复拖放对象。
15. `MeasurementSpec.mode = ratio` 只有在同一 `CanvasGroup` 至少有两个且各自支持比例的材料（原料或调料）时才有效，厨具不参与比例；鸡蛋等完整对象默认使用 `unit`（如 `1个`），番茄可使用 `unit` 或 `gram`，水和液体调味可使用 `ml`，食材/调料可使用 `custom` 保存原始文字或范围（如 `1～3个`），厨具使用 `count` 模式，不得显示材料单位。水的计量可以为空，表示由教程作者在操作中按锅具和口感调整；其他需要明确数量的对象仍需确认。
16. `CanvasGroup.type` 描述可复做的工艺角色，不直接使用“加入、放置”等拖放动作；“腌制”是适用时才添加的具体工艺。
17. `CookSession` 可以回到已走过的向导阶段；仅查看不改变其下游选择。
18. `CookSession` 的食材或 `CookingDirection` 发生实际修改时，依赖它的推荐、选中版本和执行进度必须标记失效并重新计算。
19. `CanvasGroup` 的步骤说明和可选媒体随步骤快照保存；媒体缺失或上传失败不能阻断教程步骤确认。
20. `ObjectPoolItem` 必须支持显式移除；移除对象会同步清理 `CanvasPlacement` 并使最早受影响步骤及其后续快照失效，未归属的悬浮对象不能静默成为教程内容。
21. `CookSession.intent_mode` 仍只能是 `eat`、`remix` 或 `tutorial`；`source` 可以是推荐料理版本、创新分支、教程草稿或已保存教程，烹饪模式不作为新的意图值。
22. 教程预览不产生真实执行记录；教程验证产生独立的 `ExperimentRun`/验证证据，除非用户明确确认，否则不得回写 `TutorialDraft` 或已发布教程。
23. `PersonalMealRecord` 只有在用户主动点击保存后才产生；首版可包含本地日期、早/午/晚饭、菜名和可选照片，不改变 `RecipeVersion`、`TutorialDraft` 或公开内容。

## 4. 版本状态

```text
Draft
  → Tested
  → ProposalSubmitted
  → UnderReview
       ├─ Accepted → PublishedVersion
       ├─ ChangesRequested → Draft
       └─ Rejected → IndependentBranch / PrivateRecord
```

失败不等于删除。失败版本可以保持私有，也可以在用户明确同意后公开为实验记录。

## 5. 记录深度

| 意图模式 | 最低记录 | 可选记录 | 是否生成教程 |
|---|---|---|---|
| `eat` | 料理完成状态 | 成品照片、个人用餐记录、一键反馈 | 否 |
| `remix` | 成功/部分成功/失败 | 详细报告、步骤证据 | 否，除非用户主动转换 |
| `tutorial` | 教程名称、目标结果、至少一个模块、步骤确认 | 全步骤照片、详细报告、语音、环境信息 | 生成草稿 |
