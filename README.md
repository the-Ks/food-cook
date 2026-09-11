# Food-Cook

Food-Cook 是一个本地优先的烹饪工作流原型，围绕食材输入、菜谱方向、教程工作台和逐步烹饪展开。

## 目录

- `prototypes/`：可交互的页面原型（含首页、记录和免登录本机个人空间）
- `tools/`：本地视觉代理、数据契约和存储工具
- `second-brain/`：需求、领域模型、决策和验证记录
- `output/`：验证截图与项目素材

## 本地视觉代理

本地代理默认从进程环境变量读取 `DEEPSEEK_API_KEY`，不会把项目方密钥放进前端或仓库。个人页的“AI 配置”支持填写 `https://api.deepseek.com` 直连，也支持用户自己的兼容服务地址；访问密钥只保存在当前设备的本地存储，不进入本地备份，请勿写入反馈。请参考 `.env.example` 和 `prototypes/p01-eating-path/README.md`，不要提交 `.env`。

AI 配置不是登录或使用前置条件。P-01 会优先使用页面参数/环境变量，其次使用个人页保存的地址，HTTP 开发页才回退到同源代理；未配置时仍可手动输入食材、查看本地菜谱、执行教程并保存记录。填写 DeepSeek 官方地址时，图片识别使用 `/chat/completions`，菜谱发现使用 `/responses` + `web_search`；其他地址按 Food-Cook 兼容代理的 `/health`、`/api/vision` 和 `/api/recipe-discovery` 处理。真实手机需要可访问的 HTTPS 服务，Android 分发包已启用原生 HTTP 通道。

## 当前定位

当前仓库保存的是产品原型和本地开发工具，不代表已完成生产环境的账号、支付、云同步或发布配置。

## Android 首发验证（Capacitor）

当前首发验证目标是先把现有原型封装成 Android App，不接入支付，也不把 AI Key 放进 App。

```powershell
npm install
npm run mobile:check
npm run mobile:add       # 只需执行一次，生成 android/ 工程
npm run mobile:sync
npm run mobile:build:debug
```

`mobile:build:debug` 需要本机安装 Android Studio、Android SDK、JDK 21 和可用的 Gradle
环境（Android Studio 自带的 JDK 版本过新时，请为 Gradle 单独指定 JDK 21）。App 启动后从
P-01 吃饭路径开始；其它原型目录作为同一套本地 Web 资源随包提供。

本机已完成首轮虚拟设备验证：Android Studio 使用用户目录 ZIP 安装，SDK/API 36 与 Pixel 7
AVD 位于 `D:\Android`。需要在模拟器联调本机图片识别和联网菜谱时，先启动开发服务，再运行：

```powershell
python tools/vision_proxy_server.py
# 在另一个终端运行；Android 模拟器用 10.0.2.2 访问电脑的 4173 端口
npm run mobile:run:emulator
```

`mobile:run:emulator` 只为 `emulator-5554` 临时设置实时加载地址，结束后会恢复 Android
生成资源。`mobile:build:debug` 生成的普通 APK 不包含 `10.0.2.2`、本机服务地址或 AI Key；
真实安卓手机可在个人页填写自己的 DeepSeek 地址和访问密钥直接使用 AI；也可以留空继续手动使用。兼容服务仍需是手机可访问的 HTTPS/BYOK 端点。
