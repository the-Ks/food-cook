# Food-Cook 第二大脑

这是 Food-Cook 的产品知识库。它不是一份会被写完的文档，而是一套持续记录“我们知道什么、为什么这样决定、还不知道什么”的工作系统。

## 资料分工

| 文件 | 用途 | 可信度 |
|---|---|---|
| [00-dashboard.md](00-dashboard.md) | 当前全局状态和入口 | 导航页 |
| [01-requirements-map.md](01-requirements-map.md) | 需求分层、编号和验收方向 | 需求基准 |
| [02-domain-model.md](02-domain-model.md) | 领域对象、关系和生命周期 | 领域基准 |
| [03-experience-flows.md](03-experience-flows.md) | 三种意图模式和共创流程 | 体验基准 |
| [04-decisions.md](04-decisions.md) | 已确认决策及其原因 | 决策记录 |
| [05-assumptions-risks.md](05-assumptions-risks.md) | 假设、风险和应对方式 | 验证输入 |
| [06-validation-backlog.md](06-validation-backlog.md) | 下一步要验证的实验 | 行动清单 |
| [07-ai-and-content-guardrails.md](07-ai-and-content-guardrails.md) | AI、内容、版权和安全边界 | 约束基准 |
| [08-roadmap.md](08-roadmap.md) | 从概念验证到后续版本 | 规划参考 |
| [09-case-study-tomato-eggs.md](09-case-study-tomato-eggs.md) | 番茄炒蛋三模式端到端样例 | 当前走查基准 |
| [10-low-fi-flow-tomato-eggs.md](10-low-fi-flow-tomato-eggs.md) | 番茄炒蛋低保真页面流程 | 原型前的交互基准 |
| [11-module-workbench.md](11-module-workbench.md) | S50 教程素材工作台架构草案 | 新增架构层 |
| [12-architecture-baseline.md](12-architecture-baseline.md) | 产品主干、页面边界与不变量 | 当前架构基线 |
| [13-requirements-traceability.md](13-requirements-traceability.md) | 需求、页面与验收场景的对应关系 | 验收基准 |
| [14-parking-lot.md](14-parking-lot.md) | 已发现但暂不处理的问题 | 待议清单 |
| [15-persona-flow-walkthrough.md](15-persona-flow-walkthrough.md) | 多身份流程走查与烹饪执行层检验 | 设计验证输入 |
| [16-complete-flowchart.md](16-complete-flowchart.md) | 三种意图、教程制作与共享烹饪执行层的完整流程图 | 当前流程基线 |
| [17-usability-walkthrough.md](17-usability-walkthrough.md) | 三身份逐屏走查结果与问题优先级 | 当前验证记录 |
| [18-competition-application-draft.md](18-competition-application-draft.md) | 比赛报名字段、项目概述与计划书初稿 | 申报准备记录 |
| [19-data-contract.md](19-data-contract.md) | 跨页面对象、教程步骤、改进差异、外部草稿与个人记录的数据契约 | 数据基准 |
| [20-release-and-commercialization.md](20-release-and-commercialization.md) | 本地 App 首发、一次性买断、可选 AI 与低维护支持边界 | 发布基线 |
| [../prototypes/p01-eating-path/README.md](../prototypes/p01-eating-path/README.md) | P-01 最短吃饭路径可操作原型 | 待用户评审 |
| [../PRD-food-cook.md](../PRD-food-cook.md) | 综合产品需求草案 | 当前主文档 |
| [../UBIQUITOUS_LANGUAGE.md](../UBIQUITOUS_LANGUAGE.md) | 领域统一语言 | 术语基准 |

## 状态标签

- `[已确认]`：用户已经明确认可的产品原则。
- `[假设]`：目前合理但尚未验证的判断。
- `[待验证]`：需要访谈、原型或试点来确认。
- `[暂不做]`：明确排除在当前阶段之外。
- `[冲突]`：不同想法之间存在未解决的矛盾。

## 更新规则

1. 新想法先放入需求地图或待验证清单，不要直接当成既定需求。
2. 用户确认后的原则写入决策记录，并同步到领域词汇表和相关流程。
3. 每个需求尽量关联一个用户结果和一个验证方法。
4. 新功能如果改变“吃饭、改良、教程”三种模式的边界，必须更新体验流程。
5. 任何 AI 能力都要写清楚输入证据、输出范围和不能做什么。
6. 发布、收费、账号、隐私和支持边界发生变化时，先更新 20 号发布基线，再同步决策、路线图和验证清单。
