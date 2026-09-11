# Food-Cook 完整用户流程图

> 当前体验基线：用户先选择“要做什么”，再进入对应路径；“烹饪模式”是三种意图共用的执行层，不是第四种意图。创新、改进和明确的教程制作都在 P-03 教程工作台完成“对象确认 → 单步确认”，创新/改进完成后再回 P-02 做版本复核，不直接把用户丢进一张完整流程图。

> 阅读方式：先看下面的分图。每张图只保留一条用户路径，字号不会因为整张图过宽而被压小；最下方的完整节点图保留作查阅。

## 1. 总览（先看这一张）

```mermaid
flowchart TD
    home[首页 / 菜谱详情 / 草稿恢复] --> purpose{这次要做什么?}
    purpose --> eat[用手边食材做饭]
    purpose --> remix[改良一道已有菜品]
    purpose --> tutorial[制作一份可复做教程]
    eat --> cook[共享烹饪执行层]
    remix --> remixWork[S50 原材料配置 → S51 单步确认]
    remixWork --> remixReview[S42 版本复核]
    remixReview --> cook
    tutorial --> author[S50 → S51 → S52]
    author --> preview[教程预览]
    preview -->|主动试做| cook
    preview -->|发布 / 保留草稿| finish[结束 / 管理内容]
    cook --> finish

    classDef intent fill:#fff4ed,stroke:#d4533a,stroke-width:2px,color:#21170f;
    classDef editing fill:#eef7f0,stroke:#73b891,stroke-width:1.5px,color:#17241b;
    classDef execution fill:#edf3fb,stroke:#6c9ac7,stroke-width:1.5px,color:#172231;
    class eat,remix,tutorial intent;
    class author,preview editing;
    class cook execution;
```

## 2. 分图 A：用手边食材做饭

```mermaid
flowchart TD
    a1[输入食材、调料、厨具\n文字 / 语音 / 拍照] --> a2[AI 识别并结构化]
    a2 --> a3{识别正确?}
    a3 -->|否| a4[修改、补充或删除\n再整理] --> a2
    a3 -->|是| a5{补充口味或限制?}
    a5 -->|是| a6[选择偏好、份量、时间]
    a5 -->|否| a7[生成候选菜谱]
    a6 --> a7
    a7 --> a8[选择一个版本]
    a8 --> a9[共享烹饪执行层\n上下文：eat]
    a9 --> a10[完成烹饪]
    a10 --> a11[显示“已完成”]
    a11 --> a12[可选：拍照 / 上传、保存个人记录、反馈、分享]
```

## 3. 分图 B：创新 / 改进——统一进入教程工作台

```mermaid
flowchart TD
    b1[打开已有菜谱 / 版本] --> b2[创新入口]
    b2 --> b3{选择意图}
    b3 -->|创造新菜品| b4[选择视频 / 成品 / 现在开始]
    b3 -->|改进已有菜品| b5[选择最近改动或菜品]
    b4 --> b6[创建私有分支\n父版本保持不变]
    b5 --> b6
    b6 --> b7[S50 教程工作台\n先确认原材料、调料、厨具]
    b7 --> b8{对象记录正确?}
    b8 -->|否| b9[补充、删除或调整计量] --> b7
    b8 -->|是| b10[S51 只看当前步骤]
    b10 --> b11[直接修改做法与完成标准]
    b11 --> b12{本步如何通过?}
    b12 -->|有改动| b13[保存本步改动] --> b14{还有下一步?}
    b12 -->|不改| b14
    b14 -->|右边缘左滑 / 确认并下一步| b10
    b14 -->|左边缘右滑| b15[返回上一步] --> b10
    b14 -->|最后一步确认完成| b16[S42 版本复核与最后调整]
    b16 --> b17[共享烹饪执行层\n上下文：remix]
    b17 --> b18[记录替换、偏差与结果]
    b18 --> b19{如何保存?}
    b19 -->|仅自己| b20[个人分支]
    b19 -->|邀请协作者| b21[协作分支]
    b19 -->|公开提案| b22[提交审核 / 采纳]
```

## 4. 分图 C：制作教程——素材工作台 S50

```mermaid
flowchart TD
    c1[进入“制作教程”] --> c2[S50 同一个记录画布]
    c2 --> c3[一段话或语音输入\n做法、对象、计量、意图]
    c3 --> c4[AI 切分并提取\n食材、调料、厨具、动作、数量]
    c4 --> c5{AI 草稿可接受?}
    c5 -->|否| c6[直接改原文\n重新整理] --> c4
    c5 -->|是| c7[确认对象池\n对象只确认一次]
    c2 --> c8[边缘抽屉搜索 / 点击补充]
    c8 --> c7
    c7 --> c9[对象自动排版\n可手动拖动微调]
    c9 --> c10[对象内联计量\n上下调大小、左右换单位]
    c10 --> c11[右上角确认图标\n保存并关闭]
    c11 --> c9
    c9 --> c12[拖到垃圾桶\n删除误加对象]
    c12 --> c7
    c7 --> c13[确认素材记录] --> next[S51]
```

> S50 的文字输入区和对象区域是一体的记录画布；抽屉只是覆盖在上层的补充入口，打开/关闭不推动正文，也不会把对象名写进文字框。

## 5. 分图 D：制作教程——步骤、保存和试做

```mermaid
flowchart TD
    d1[S51 当前步骤] --> d2[顶部直接改步骤名称]
    d2 --> d3[填写具体操作与完成标准]
    d3 --> d4[可选：媒体、计时、语音备注]
    d4 --> d5{本步确认?}
    d5 -->|左边缘右滑| d6[返回上一步] --> d1
    d5 -->|右边缘左滑 / 确认并下一步| d7[保存本步并进入下一步] --> d1
    d5 -->|最后一步| d8[S52 检查并保存]
    d8 --> d9{对象、顺序、计量、标准正确?}
    d9 -->|否| d1
    d9 -->|是| d10[保存教程草稿]
    d10 --> d11[只读教程预览]
    d11 --> d12{下一步?}
    d12 -->|发布 / 稍后发布| d13[发布或保留私有草稿]
    d12 -->|主动试做验证| d14[共享烹饪执行层\n上下文：tutorial validation]
    d14 --> d15[验证结果回到教程\n可附带证据]
    d15 --> d13
```

## 6. 分图 E：共享烹饪执行层

```mermaid
flowchart TD
    e1[接收来源与上下文\n吃饭 / 改良 / 教程试做] --> e2[只展示当前步骤]
    e2 --> e3[大字操作 + 完成标准]
    e3 --> e4[可选：计时、语音播报、免手操作、媒体]
    e4 --> e5{当前步骤完成?}
    e5 -->|否| e2
    e5 -->|上一步| e6[返回上一步] --> e2
    e5 -->|是且还有下一步| e2
    e5 -->|是且已到最后| e7[结束执行并生成结果]
```

## 附录：完整节点图（查阅用）

<details>
<summary>展开完整节点图（节点较多，建议优先阅读上面的分图）</summary>

```mermaid
flowchart TD
    start([进入 Food-Cook]) --> entry{选择当前目的}

    subgraph ENTRY[入口与恢复]
        home[首页 / 菜谱详情 / 已完成菜品 / 版本页]
        recover[恢复未完成草稿]
        home --> entry
        recover --> entry
    end

    entry -->|用手边食材做饭| eatStart
    entry -->|改良一道已有菜品| remixStart
    entry -->|制作一份可复做教程| tutorialStart

    subgraph EAT[意图一：用手边食材做饭]
        eatStart[输入食材、调料、厨具\n文字 / 语音 / 拍照] --> eatRecognize[AI 识别与结构化]
        eatRecognize --> eatReview{识别结果是否正确?}
        eatReview -->|否| eatFix[修改、补充或删除\n可重新识别] --> eatRecognize
        eatReview -->|是| eatDirection{是否补充口味/限制?}
        eatDirection -->|补充| eatS15[选择偏好、份量、时间等方向]
        eatDirection -->|跳过| eatRecommend
        eatS15 --> eatRecommend[生成候选菜谱 / 推荐版本]
        eatRecommend --> eatChoose[查看并选择一个版本]
        eatChoose --> cookEat[进入共享烹饪执行层\n上下文：eat]
        cookEat --> eatFinish[完成烹饪]
        eatFinish --> eatOutcome[显示“已完成”]
        eatOutcome --> eatRecord[可选：拍照 / 上传并保存个人记录]
        eatRecord --> eatFeedback[可选：评分、笔记、分享]
        eatFeedback --> endEat([结束 / 回到首页])
    end

    subgraph REMIX[意图二：改良一道已有菜品]
        remixStart[打开已有菜谱或版本] --> remixEntry[创新入口]
        remixEntry --> remixChoice{从哪里开始?}
        remixChoice -->|新菜品| remixSource[选择参考版本 / 输入想法]
        remixChoice -->|改进已有菜品| remixSource
        remixSource --> remixBranch[创建私有改良分支\n保留父版本不变]
        remixBranch --> remixObjects[S50 教程工作台\n确认原材料、调料、厨具与计量]
        remixObjects --> remixObjectReview{对象记录正确?}
        remixObjectReview -->|否| remixObjectFix[补充、删除或调整计量] --> remixObjects
        remixObjectReview -->|是| remixStep[S51 当前步骤]
        remixStep --> remixEdit[直接编辑做法与完成标准]
        remixEdit --> remixStepConfirm{本步是否改动?}
        remixStepConfirm -->|有改动| remixRecord[保存本步改动] --> remixStepNext{还有下一步?}
        remixStepConfirm -->|不改| remixStepNext
        remixStepNext -->|右滑 / 确认并下一步| remixStep
        remixStepNext -->|左滑| remixStepPrev[返回上一步] --> remixStep
        remixStepNext -->|最后一步确认完成| remixReview[S42 版本复核与最后调整]
        remixReview --> cookRemix[进入共享烹饪执行层\n上下文：remix]
        cookRemix --> remixResult[记录与原版的偏差、替换和结果]
        remixResult --> remixPrivacy{如何保存?}
        remixPrivacy -->|仅自己| remixSave[保存为个人分支]
        remixPrivacy -->|邀请协作者| remixInvite[邀请指定协作者后保存]
        remixPrivacy -->|公开提案| remixProposal[提交改良提案\n等待审核 / 采纳]
        remixSave --> endRemix([结束 / 继续迭代])
        remixInvite --> endRemix
        remixProposal --> endRemix
    end

    subgraph TUTORIAL[Tutorial authoring：意图三：制作可复做教程]
        tutorialStart[明确进入“制作教程”] --> s50[S50 教程素材工作台\n同一个记录画布]

        s50 --> capture[一次性输入做法、对象、计量和意图\n文字 / 语音]
        capture --> parse[AI 切分文本\n提取食材、调料、厨具、动作、数量]
        parse --> parseReview{AI 草稿是否可接受?}
        parseReview -->|否| captureFix[直接改原文、补充或重新整理]
        captureFix --> parse
        parseReview -->|是| objectPool[确认对象池\n对象只在此处确认一次]

        s50 --> manualAdd[从边缘抽屉搜索或点击补充对象]
        manualAdd --> objectPool
        objectPool --> layout[对象自动排版\n用户可拖动微调]
        layout --> measure[对象内联计量\n上下调大小、左右换单位]
        measure --> measureSave[右上角确认并关闭]
        measureSave --> layout
        layout --> delete[拖到垃圾桶删除]
        delete --> objectPool

        objectPool --> s50Next[确认素材记录]
        s50Next --> s51[S51 步骤编辑\n一次只展示当前步骤]

        s51 --> stepWrite[顶部直接改步骤名称\n填写具体操作与完成标准]
        stepWrite --> stepOptional[可选：媒体、计时、语音备注]
        stepOptional --> stepNav{继续编辑哪一步?}
        stepNav -->|左划| prevStep[上一步]
        prevStep --> s51
        stepNav -->|右划| nextStep[下一步]
        nextStep --> s51
        stepNav -->|到最后一步| s52[S52 检查并保存]

        s52 --> check{对象、顺序、计量和完成标准正确?}
        check -->|否| s51
        check -->|是| saveTutorial[保存教程草稿]
        saveTutorial --> tutorialPreview[只读教程预览]
        tutorialPreview --> previewChoice{下一步做什么?}
        previewChoice -->|先发布 / 稍后发布| tutorialPublish[发布或保留私有草稿]
        previewChoice -->|试做验证| validation[进入共享烹饪执行层\n上下文：tutorial validation]
        validation --> validationResult[完成后回到教程\n可附带验证记录]
        validationResult --> tutorialPublish
        tutorialPublish --> endTutorial([结束 / 管理教程])
    end

    subgraph COOK[共享烹饪执行层：不是第四种意图]
        cookContext[接收来源与上下文\n当前版本 / 改良分支 / 教程草稿 / 已发布教程]
        cookContext --> current[只显示当前步骤\n大字操作 + 完成标准]
        current --> assist[可选：计时器、语音播报、免手操作、媒体]
        assist --> done{完成当前步骤?}
        done -->|否| current
        done -->|上一步| previous[回到上一步]
        previous --> current
        done -->|是| next{还有下一步?}
        next -->|有| current
        next -->|没有| cookDone[结束执行并生成结果]
    end

    cookEat -.执行上下文.-> cookContext
    cookRemix -.执行上下文.-> cookContext
    validation -.执行上下文.-> cookContext
    cookDone -.返回 eat.-> eatFinish
    cookDone -.返回 remix.-> remixResult
    cookDone -.返回 tutorial validation.-> validationResult

    classDef intent fill:#fff4ed,stroke:#d4533a,stroke-width:2px,color:#21170f;
    classDef editing fill:#eef7f0,stroke:#73b891,stroke-width:1.5px,color:#17241b;
    classDef decision fill:#fffaf2,stroke:#c79a4a,stroke-width:1.5px,color:#2b2117;
    classDef execution fill:#edf3fb,stroke:#6c9ac7,stroke-width:1.5px,color:#172231;
    classDef exit fill:#f4f1ed,stroke:#8c8176,stroke-width:1.2px,color:#302a25;

    class eatStart,remixStart,tutorialStart intent;
    class s50,capture,parse,objectPool,layout,measure,measureSave,delete,s51,stepWrite,stepOptional,s52,saveTutorial,tutorialPreview,tutorialPublish,validationResult,remixObjects,remixObjectFix,remixStep,remixEdit,remixRecord,remixReview editing;
    class entry,eatReview,eatDirection,remixChoice,remixObjectReview,remixStepConfirm,remixStepNext,remixPrivacy,parseReview,stepNav,check,previewChoice,done,next decision;
    class cookEat,cookRemix,validation,cookContext,current,assist,previous,cookDone execution;
    class endEat,endRemix,endTutorial exit;
```

</details>

## 7. 页面和动作对应关系

| 页面 / 层 | 用户此处要完成什么 | 下一步 | 可以返回哪里 |
|---|---|---|---|
| 首页、菜谱详情、完成页、版本页 | 首页/完成/版本页选择“做饭 / 改良 / 制作教程”；详情页确认料理或进入创新 | 进入对应意图 | 回首页或上一个来源页；详情页从左边缘右滑回推荐 |
| P-02 S40～S41 创新入口 | 选择创造/改进及起点，不在此处一次性编排完整流程 | 进入 P-03 教程工作台 | 回创新入口或上一个来源页 |
| S50 教程素材工作台 | 用一段话或语音说清楚；确认对象、补充对象、调整计量 | 确认素材记录，进入 S51 | 原文、抽屉、对象计量都可继续改 |
| S51 步骤编辑 | 只编辑当前步骤：顶部改名称，填写操作和完成标准；每一步明确确认 | 右边缘左滑或点击“确认并下一步”；最后一步确认完成 | 左边缘右滑上一步；本步和之前修改均保留 |
| P-02 S42 版本复核 | 查看工作台返回的步骤，做最后的版本调整并确认可执行 | 开始试做 | 回 P-03 继续补对象或步骤 |
| S52 检查并保存 | 检查对象、顺序、计量、完成标准 | 保存为教程草稿 | 回到对应 S51 步骤 |
| 教程只读预览 | 确认最终阅读效果 | 发布，或进入试做验证 | 回 S52 / 继续编辑 |
| 共享烹饪执行层 | 按当前步骤做，必要时计时、语音辅助并确认完成 | 下一步或结束 | 上一步；结束后回来源上下文 |
| 吃饭完成页 | 看到“已完成”；需要时添加成品图并保存日期 · 早/午/晚饭 · 菜名 | 结束 / 回首页 | 返回来源上下文 |

## 8. 三种意图和共享烹饪层

| 意图 | 进入时已有的上下文 | 烹饪时记录什么 | 完成后的默认动作 |
|---|---|---|---|
| 用手边食材做饭 | 用户输入的食材和 AI 推荐版本 | 少量过程记录，重点是完成这顿饭 | 显示“已完成”；个人记录、反馈和分享均可选，不自动变成教程 |
| 改良一道已有菜品 | 父版本 + 私有改良分支，带入工作台对象与步骤 | 每一步的替换、调整、偏差和结果 | 保存个人分支、邀请协作或提交提案 |
| 制作一份教程 | 已确认的对象池 + 步骤草稿 | 试做是否能复现、哪里需要修订 | 发布或保留草稿；试做验证可选 |

## 9. 当前必须保持的不重复规则

1. 素材对象只在 S50 确认一次；进入 S51 后步骤自动关联，不再要求用户逐步重新选食材。
2. S50 的“对象池”是同一个记录画布里的数据，不再另设一块让用户重复拖拽的画布；边缘抽屉只是补充入口，打开和关闭不推动正文。
3. “保存教程”和“开始做饭”是两个动作：保存先得到可复用教程，试做验证由用户主动选择。
4. 烹饪模式是共享执行层，随着 eat / remix / tutorial validation 的上下文变化，不单列为第四种模式。
5. 改良和试做都不覆盖父版本；任何过程记录都作为分支、验证记录或结果反馈保存。
6. S51 采用线性步骤浏览：左边缘右滑上一步、右边缘左滑或点击“确认并下一步”会先保存本步，中间区域横滑不触发；不展示步骤总览卡片，不让用户在同一屏同时编辑多个步骤。
7. 创新/改进从 P-02 进入 P-03 工作台，返回后才进入 P-02 S42 版本复核；P-02 仍是版本不覆盖、试做和保存范围的归属页。

## 10. 关键异常与恢复路径

- AI 识别不准确：回到原文直接修改，再次整理；原文始终可见、可恢复。
- 对象缺失：从边缘抽屉搜索或点击补充；放入后自动排版，用户可手动微调。
- 对象误加：拖到垃圾桶删除；不会把对象名写进文字输入框。
- 计量不合适：打开对象内联计量，垂直调整数值、水平切换单位；确认图标保存并关闭。
- 步骤写错：从左边缘向右滑回上一步修改；草稿自动保存，返回不会丢内容。
- 试做发现问题：从验证结果回到对应教程步骤修订，不改写来源菜谱或父版本。
