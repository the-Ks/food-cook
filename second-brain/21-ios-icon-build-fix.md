# iOS AppIcon 构建失败修复

- 证据：用户提供的 `logs_93646554124.zip` 中，`CompileAssetCatalogVariant` 失败，actool 报 AppIcon 无可用内容；实际图片为 1254×1254，目录声明为 1024×1024。
- 纠正：之前根据 exit code 65 推断签名或依赖问题缺乏证据；此次日志证明是图标资产尺寸问题。
- 修改：由 `tools/generate_ios_icon.py` 将批准的主 Logo 等比生成 1024×1024 RGB PNG，浅色不透明背景；不修改主 Logo 或 Android 图标。
- 防回归：`ios:check` 读取实际 PNG 的尺寸、位深、颜色类型和透明块；`tools/test_ios_icon.mjs` 验证正常图、错误尺寸、alpha、截断输入，CI 同步执行。
- 验证：先用旧图复现宽度 1254 的失败，再生成新图通过本地检查和视觉检查。云端 Xcode 编译尚待本次提交触发后的实际运行结果，不声称 iOS 编译或签名发布已经完成。
