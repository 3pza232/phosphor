# 发布检查

> 开发门禁是 `tools/run_checks.py`（每次提交跑）；这里是**发布前**的硬检查与人工项。
> 在仓库根执行 `cmake --preset dev`、`cmake --build --preset dev`，再执行 `python tools/release_check.py`。验收后用 `python tools/package_release.py` 打包同一份可执行文件。

打包时只收录源码清单中的内容文件。运行副本若缺失或内容有差异，打包会停止并报告路径。

## 自动检查（release_check.py）

- 构建产物存在（`phosphor-shell.exe`、`phosphor_tests.exe` 均在指定构建目录中）。
- `--version` 可读，且当前版本出现在 `CHANGELOG.md`。
- 工作树干净（`--allow-dirty` 可跳过）。
- 发行清单和离线文档链接、无头门禁、`--check-api`、`--check-packs --root package`、文本基线、像素基线。
- 性能预算只报告（机器负载会影响绝对值，不作为发布门槛）。

## 构建矩阵（人工/CI）

| 配置 | 命令 | 说明 |
|---|---|---|
| Release（发行） | `cmake --preset release && cmake --build --preset release` | 产物在 `build/`，供本地运行，只构建运行目标 |
| Dev（测试） | `cmake --preset dev` | Release，含单测 |
| Sanity（容器断言） | `cmake --preset sanity` | Release + PHOSPHOR_SANITY：容器边界断言/栈保护，慢 |
| 内容同步 | `python tools/package_smoke.py` | 在临时目录检查同步保护、打包过滤、断链与替换失败 |
| Debug（断言） | `cmake --preset debug && cmake --build --preset debug` | `.cache/build/debug/`：NDEBUG 关掉、assert 生效，跑一遍单测/门禁 |

发布目录必须包含：`phosphor-shell.exe`、`carts/ theme/ devkit/ mods/ docs/`、`lib*.dll`（如有）；打包见下节。
发行包根目录的 `README.md` 取自 `package/README.md`，只链接随包文件。许可证和更新记录取自仓库根的 `LICENSE`、`CHANGELOG.md`。
打包和发布检查都会按交付清单核对本地行内链接与标题锚点。仓库门禁另查源码文档链接、API 世代和模块依赖表。
CI 和 release_check 默认使用无头门禁。本地在仓库根运行 `python tools/release_check.py --gui` 可同时检查窗口与 Editor。结果和各阶段日志位于 `build/tests-out/release/`，提交号及工作树在检查前后都要一致。

## 版本与交付

- GitHub Release 的唯一自制附件是 `dist/phosphor-<版本>-win64.zip`。每张出厂卡带以 `carts/<id>/` 目录交付，含清单、Lua 源码和运行资源，不重复附带 `.phos`。单卡导出仅用于独立分享或测试。
- 主机版本取自 `src/core/version.hpp`。新增能力时升次版本，修复版升补丁版本。API 世代用于判断最低主机能力，卡带版本用于标识单个游戏，两者独立于主机版本。
- 将未发行记录归入对应版本，提交后在干净工作树构建并验收。解压核实后用 `v<版本>` 标记同一提交，保留已发布的历史标签和包。旧 ZIP 归档到 `.cache/releases/<版本>/`。
- 在仓库验证单卡时显式指定 `--out build/tests-out/<专项>/<id>.phos`。发行包用户可在解压目录使用默认导出路径。

## 打包（发行 zip）

把 `build/` 里的运行包收成一个可直接分发的 zip（只读收集，不改 `build/`；输出在 `dist/`）：

    python tools/package_release.py                           # dist/phosphor-<version>-win64.zip
    python tools/package_release.py --rehearse               # 仅更新 build/tests-out/release/ 中的演练 ZIP

- 收：`phosphor-shell.exe`、构建目录根的 `*.dll`（如有）、`carts/ theme/ devkit/ mods/ docs/`。
- 不收：`tests/`、`saves/`、`config.json`、`recent.txt`、日志/临时物、`*.a`、CMake 产物、仓库构建脚本。控制客户端 `tools/phos.py` 以 `devkit/phos.py` 交付。白名单收集天然排除，写完 zip 还会再核对一遍。
- zip 根含 `README.txt`（玩法与包内容）与 `MANIFEST.txt`（逐文件字节数 + SHA-256）；脚本打印 zip 总大小与 SHA-256。
- 版本默认读 `src/core/version.hpp`，并跑 `phosphor-shell.exe --version` 对表；不一致直接失败（避免发出旧构建）。
- 默认不覆盖同名 ZIP。临时包在目标所在卷生成，检查文件列表、CRC、字节数和逐文件 SHA-256 全部通过后才发布。显式指定 `--force` 可替换同名包。校验失败保留旧包。
- `dist/` 仅保留当前主机发行 ZIP。Editor、CLI 和独立播放器不随主机打包，卡带目录排除 Git、Agent 指引、MCP 配置、`dev/` 与 `.phosphor/` 等开发文件。旧版包中的程序名以该包说明为准。

发布时把脚本打印的 zip SHA-256 贴进 Release 说明，供下载者核对。

## 人工验收

1. 双击 exe（或从任意目录启动）：卡带架、主题、开机动画、音效/音乐、设置、F1 关于、F2 设置、
   `/` 搜索、F3 存档管理、F12 截图、磁带码、暂停/恢复。
2. 手柄（如接入）：方向/确认/取消/Start 与键盘一致；插拔不卡键。
3. 坏内容包：`--check-packs` 列出 error；删除/改坏 skin/sound 后启动有明确日志与回退，不崩。
4. 存档：v2 读写、槽位、旧 v1 档自动升级 + `.v1`、坏档只读、跨卡带拒绝。
5. 联机：`net_smoke.py` 两进程 + 发现；卡带 LAN 大厅手动一局。
6. 性能：`perf_budget.py` 全部卡带 total P95 在提示线内；高密度塔防/弹幕手动观感。
7. 音质：高音量暂停/恢复/stop、master 突变、ducking、音乐状态查询无爆音/卡顿。

## 当前已知限制（发布说明需保留）

- 音频混音有单元测试，CI 不验证真实音频设备。流式采样及多条渲染路径的统一仍需推进。
- 像素基线在 CI 只报告差异，在本地 `release_check.py` 中会阻止发布。JSON 解析保留宽松容错。
- towerdef 4096 字节/值上限在极后期可能逼近；`mods/towerdef-build-pause` 仍为整文件 fork。
- 设置模板/存档列表在极小屏或大量存档时需要滚动（后续）。
