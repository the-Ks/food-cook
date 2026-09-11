# Food-Cook iOS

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
