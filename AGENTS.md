# takumi-py 开发指南

本文面向维护者和编码代理。用户安装与 API 用法见 [中文 README](README.zh-CN.md)
和 [使用指南](docs/zh/)。修改开发命令、目录结构或测试约定时，同步更新本文。

## 仓库边界

| 路径 | 职责 |
| --- | --- |
| `python/takumi_py/` | 对外 API、类型和输入校验。`document.py` 管理文档与资源快照，`renderer.py` 组织编译、测量和渲染。 |
| `python/takumi_py/math/` | 可选公式排版、SVG 校验和工作进程管理。打包资源由 `tools/mathjax/` 的构建脚本生成。 |
| `src/` | PyO3 扩展。`lib.rs` 注册导出，`renderer.rs` 处理 Python 调用，`pipeline.rs` 对接原生渲染。 |
| `takumilib/` | 固定到特定提交的上游 Takumi 子模块。日常绑定改动留在本仓库。 |
| `tests/`、`examples/` | pytest 回归测试和可运行示例。 |
| `docs/en/`、`docs/zh/` | 英文与中文文档。页面路径、标题锚点和示例保持对应。 |
| `.github/scripts/`、`.github/workflows/` | 分发包校验、隔离安装回归、CI 和发布流程。 |

## 本地开发

先用 `git status -sb` 和 `git worktree list` 确认工作目录和分支。首次检出时初始化
子模块。已有工作树若包含待提交的子模块升级，先核对 `git diff --submodule`，避免把
子模块切回旧版本。

项目支持 CPython 3.11 及以上版本，使用 uv、Maturin 和 `rust-toolchain.toml`
指定的 Rust 工具链。以下命令在仓库根目录执行。

```sh
# 首次检出
git submodule update --init --recursive
uv sync --locked --all-groups --all-extras

# 修改 Rust、Cargo 依赖或子模块后，先重建扩展
make develop

# 迭代时只运行相关用例
uv run --group test --extra math pytest -q --no-cov tests/test_render_node.py

# 完整检查和双语文档
make check
make docs-build
```

- `make check` 依次覆盖 Ruff 格式与 lint、Pyrefly、原生扩展构建、并行 pytest、
  Rustfmt 和 Clippy。仅改 Python 时可先运行 `make ruff-format-check ruff-check typecheck`。
- `make typecheck` 使用严格模式，检查包、存根、测试、示例，并显式传入
  `.github/scripts/*.py`。Python 使用 4 空格、双引号和 88 字符行宽，规则见
  [pyproject.toml](pyproject.toml)。Ruff 的 `ANN` 规则检查函数参数和返回值。
  对外暴露的结构化字典使用 `TypedDict`，只依赖部分方法的对象可用 `Protocol` 描述。
  需要新版本的类型特性时，给旧版 Python 提供 `typing_extensions` 回退。
  避免宽泛的类型忽略或为通过检查而放宽公共类型。
- 更新依赖后同步 `uv.lock` 或 `Cargo.lock`。保持 Ruff 的锁定版本与 `prek.toml`
  中的 hook 一致。

## 绑定与测试

- Python 负责整理参数、保存资源和映射异常。原生调用在持有 GIL 时读取 Python 对象，
  在释放 GIL 后使用拥有所有权的数据执行渲染。检查新增选项在文档、节点、模板、
  SVG、测量和动画入口的默认值、继承与显式覆盖。
- 修改原生导出、签名或返回值时，同步 `python/takumi_py/_core.pyi`、公共导出和
  `tests/test_typing_surface.py`。用 `typing.assert_type` 检查重要的类型契约，
  用 pytest 验证运行时行为。公共注解应能由 `typing.get_type_hints()` 解析；
  安装包回归也会在隔离环境中运行这组测试。
- 只用 pytest。异常和警告用 `pytest.raises` 与 `pytest.warns`，替身和调用观测用
  `pytest-mock` 的 `mocker`，临时目录与环境变量使用 `tmp_path` 和 `monkeypatch`。
  Ruff 禁止导入 `unittest`。优先模拟进程、时钟等外部边界，保留待测逻辑。
- 每个测试验证一个可观察的仓库契约。同类边界值使用参数化，优先复用现有测试。
  只测试本仓库的代码，避免遍历上游样例、验证第三方算法或比较整张图片的编码字节。
- `make test` 通过 pytest-xdist 并行执行。用例不得依赖顺序或共享输出文件；
  修改全局状态后恢复，子进程和线程要收尾。排查并发问题时用 `-n 0` 串行复现。
  pytest-cov 仅统计 `takumi_py` 的语句和分支，原生路径通过 Python 调用验证。
- 公式测试使用 `--extra math`。保留可选依赖的延迟加载、进程超时和清理逻辑。
  调整内置 MathJax 资源时按 [构建说明](tools/mathjax/README.md) 更新 bundle 和 manifest。

## 文档与分发

公共 API 或兼容性变化应更新中英文文档和 `CHANGELOG.md` 的 Unreleased 段。
调整打包内容、原生依赖或许可证时，检查 `pyproject.toml`、`THIRD_PARTY_NOTICES.md`
和 `.github/scripts/check-distributions.py`。用独立目录构建，避免覆盖已有产物。

```sh
out=$(mktemp -d)
make build-artifacts DIST_DIR="$out"
uv run python .github/scripts/test-wheel.py "$out" --junit-xml "$out/regressions.xml"
```

安装包回归在隔离环境中执行，禁用 pytest 插件自动加载。新增插件时同步检查
`.github/scripts/test-wheel.py` 的安装清单与加载参数。分支开发与版本发布分开进行，
正式发版按 [发布指南](docs/zh/maintainers/releasing.md) 执行。
