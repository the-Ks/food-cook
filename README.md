# Food-Cook

Food-Cook 是一个本地优先的烹饪工作流原型，围绕食材输入、菜谱方向、教程工作台和逐步烹饪展开。

## 目录

- `prototypes/`：可交互的页面原型
- `tools/`：本地视觉代理、数据契约和存储工具
- `second-brain/`：需求、领域模型、决策和验证记录
- `output/`：验证截图与项目素材

## 本地视觉代理

服务端只从进程环境变量读取 `DEEPSEEK_API_KEY`，不会把密钥放进前端或仓库。请参考 `.env.example` 和 `prototypes/p01-eating-path/README.md`，不要提交 `.env`。

## 当前定位

当前仓库保存的是产品原型和本地开发工具，不代表已完成生产环境的账号、支付、云同步或发布配置。
