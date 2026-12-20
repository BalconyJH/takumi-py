# 支持矩阵

## 运行时 { #runtime }

| 组件 | 支持范围 |
| --- | --- |
| Python | 3.11+ |
| ABI | CPython abi3，最低 cp311 |
| Linux wheel | x86_64 与 aarch64，manylinux2014（glibc 2.17+）和 musllinux_1_2（musl 1.2+，例如 Alpine） |
| macOS wheel | Apple Silicon，macOS 11+；Intel，macOS 10.12+ |
| Windows wheel | x64 与 arm64 |

其他平台可以从源码分发包构建，但不在已发布的 wheel 矩阵之内。[^sdist]

## 版本与弃用 { #versioning-and-deprecations }

在 takumi-py 处于 0.x 期间，版本号的含义如下：

- 补丁版本（例如 0.4.1）只修复缺陷，保持公共 API 不变。
- 次版本（例如 0.5.0）可能修改或移除公共 API。changelog 会列出每项变更，较大的变更另有
  [迁移指南](../migration/index.md)。
- 弃用的 API 至少在下一个次版本中继续可用，并发出 `DeprecationWarning`。它最早在弃用它的
  版本之后的第二个次版本中移除，警告会写明该版本。

| 已弃用 | 起始版本 | 移除版本 | 替代方式 |
| --- | --- | --- | --- |
| `FontResource.subset_of` | 0.4.0 | 0.6.0 | `name` 搭配 `unicode_range` |
| `dithering="floyd-steinberg"` | 0.4.0 | 0.6.0 | `dithering="ordered-bayer"` |

## 输入与输出 { #inputs-and-outputs }

| 类别 | 支持范围 |
| --- | --- |
| 输入 | 节点树、原始 RGBA 像素、HTML、Jinja 模板、已编译节点 |
| 位图 | PNG、JPEG、WebP、ICO、原始 RGBA |
| 矢量 | SVG |
| 动画 | WebP 与 APNG 最高 90 fps，GIF 最高 50 fps |
| 布局 | 对节点、HTML 和已编译节点进行测量 |

## 资源模型 { #resource-model }

- 扩展中编译进了一个拉丁文字的 Geist 最后回退字体。
- 其他所有字体和图片字节均由调用方提供。字体按渲染器注册，可以拆分为 `unicode_range`
  子集，也可以再次释放，或者交给有预算的缓存持有，由其释放最久未使用的字体。
- `resource_urls()` 在不访问网络的情况下发现 URL。
- 图片接受单次渲染的缓存提示；绑定不提供 HTTP 客户端。
- 每个渲染器的图片与字形共享[缓存预算](../guides/resources.md#cache-budgets)。
  通过 `cache_font` 缓存的字体使用单独的预算。

## 明确排除 { #explicit-exclusions }

- Playwright 或浏览器回退
- 远程资源抓取
- `AbortSignal` 或异步取消协议
- data URL 便捷 API
- Node.js 旁路进程
- 对 Takumi 内部布局、缓存或字形实现类型的直接映射

!!! info "在应用边界组合基础设施"

    这些排除项让绑定的职责与 Takumi 核心保持一致。远程抓取、持久缓存或任务取消应当在
    应用中组合实现，而不是深入渲染器内部。

[^sdist]: 源码构建需要 Rust 1.91 或更高版本、Python 开发环境以及目标平台的原生依赖。

*[ABI]: 应用二进制接口（Application Binary Interface）
