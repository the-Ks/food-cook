# Food-Cook iOS

## 重新生成应用图标

安装 Pillow 后运行 `python tools/generate_ios_icon.py`，从批准的主 Logo 生成 1024×1024、不带透明通道的 RGB 图标。随后运行 `npm run ios:check` 和 `node tools/test_ios_icon.mjs`；不要直接把任意尺寸的主图复制进 AppIcon 目录。

这是由 Capacitor 生成的 iOS 工程，和 Android 共用 `../prototypes/` Web 资源。

## 在 macOS 上运行

```bash
npm ci
npm run ios:sync
npm run ios:check
npx cap open ios
```

在 Xcode 中选择 `App` scheme 和 iPhone 模拟器即可运行。连接真机时，在 Signing & Capabilities 选择自己的 Apple Developer Team；仓库不包含证书、私钥或 provisioning profile。

相机、麦克风和照片权限文案已写入 `App/App/Info.plist`。iOS 暂以浏览器兼容存储运行，业务数据契约与 Android 一致；待真机验证后再决定是否增加 iOS 原生 SQLite 插件。
