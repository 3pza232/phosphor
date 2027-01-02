# 发布检查

正式交付包含 `dist/PHOSPHOR-Setup-<版本>-x64.exe` 和同名 `.sha256`。便携 SDK ZIP 保留在 `build/tests-out/sdk/`。项目导出的游戏 ZIP、广告包和单卡不放在仓库 `dist/`。

## 开发验证

先在仓库根运行 `cmake --preset dev` 和 `cmake --build --preset dev`，再进入 `build/`。以下命令使用维护环境的 Python。

| 目的 | PowerShell 命令 |
|---|---|
| 日常反馈，覆盖接口、单测、控制通道、双宿主、场景、图形和压力测试 | `venv/Scripts/python.exe ../tools/run_checks.py --quick` |
| 只重跑受影响的检查，例如场景、图层和 UI | `venv/Scripts/python.exe ../tools/run_checks.py --only scene layer ui` |
| 完整无头检查，含出厂卡带、主题、网络和工具 | `venv/Scripts/python.exe ../tools/run_checks.py` |
| 后台验证 Editor 与地图导出 | `venv/Scripts/python.exe ../tools/run_checks.py --background --only editor editor_map` |
| 全部无头与窗口检查，保存结果及各项日志 | `venv/Scripts/python.exe ../tools/run_checks.py --background --json tests-out/local/gates.json` |

加 `--list` 查看本次选中的检查。默认使用一半逻辑处理器，至少 1 个、至多 6 个工作线程。卡带和主题在同一个线程池内分片，合并日志并保留每片的退出码。其余无头任务结束后单独运行选中的 `flagship`，避免多模块冷启动争用磁盘。后台窗口阶段最多同时运行 3 个独立桌面。`--jobs 1` 按登记顺序串行复查。不同轮次请勿共用构建目录并发运行。性能对照单独跑。

后台模式对子进程设置 `PHOS_TEST_AUDIO=null`，音频设备使用空输出后端，继续运行混音与回调。Editor 的 WAV 预览保留计时，跳过系统播放。正式打包的完整回归也走后台模式。检查实机音质和可见窗口时另用 `--gui`。

默认写入 `tests-out/logs/checks/<项目名>.log`。指定 JSON 时日志放在报告旁边，例如 `tests-out/local/gates.logs/`。失败时打印末尾和重跑参数，任一项失败均返回非零。需要完整终端输出时加 `--verbose`。

`--background` 需要 Windows、pywin32 和可用的图形环境。窗口在临时桌面上真实创建，测试结束或超时后回收，不切换当前桌面。环境不支持时会报错，不自动回退到可见窗口。测试用户桌面上的焦点、DWM 旁观、多屏或显示缩放时，另用 `--gui` 和人工验收。发布前保留下方的可见窗口验收。

## 准备

在仓库根创建[维护环境](installation.md)，使用 Inno Setup 7 x64。可将 [Inno Setup](https://jrsoftware.org/isdl.php) 以便携模式安装到 `build/inno`，或将 `ISCC` 设为编译器绝对路径。参考 [Web 和 Android 工具链](export-targets.md) 配置 `build/web` 和 `build/android/<ABI>`。在可使用 Emscripten、NDK、Android SDK、JDK 17 和桌面工具链的终端执行。

```powershell
cmake --preset dev
cmake --build --preset dev -j 6
$py = (Resolve-Path build/venv/Scripts/python.exe).Path
& $py tools/release_check.py --gui
& $py tools/package_release.py --rehearse
```

- `release_check.py` 查版本、CHANGELOG、CLI、工作树、源码清单、离线链接、CTest、便携 SDK 迁移与 MCP、完整门禁、API、内容包、文本和像素基线。性能只报告。`--allow-dirty` 仅用于开发排查。日志在 `build/tests-out/release/`。
- `--rehearse` 允许未提交改动，完成交叉构建刷新、冻结、组装、真实安装和卸载，只更新 `build/tests-out/release/`。加 `--headless` 可跳过 GUI 试运行。Windows CI 使用 MSYS2 UCRT64，验证 CTest、SDK、MCP 与无头门禁，手动触发的工作流增加无头 Setup 演练。
- 开发期间可以单独运行 `tools/stage_product.py` 和 `tools/install_smoke.py <安装树> --android` 排查资源。`--runtime` 复用旧冻结目录只适合调试。演练和正式打包始终重新冻结。

## 正式交付

1. 版本取自 `src/core/version.hpp`。Lua API 世代、主机版本和单卡版本分别维护。更新 CHANGELOG 后提交，确认工作树干净。
2. 执行 `& $py tools/package_release.py`。它重新构建并运行含 GUI 的发布门禁，从白名单组装安装树并核对内容副本、`version.json`、离线链接、逐文件大小和 SHA-256。共享工具只从新冻结目录收集，Android 只收 Java 入口和两个去符号的运行库。
3. 有上一版实装包时，正式打包命令追加 `--upgrade-from dist/PHOSPHOR-Setup-2.1.1-x64.exe`（版本按实际替换）。只指定已信任、支持隔离测试的本地 PHOSPHOR Setup。需要同名 `.exe.sha256`，发行工具复制并校验后才运行。不指定时使用小型升级样本。
4. 通过安装树验收后编译 Setup。使用同一 EXE 做[隔离实装](installation.md#隔离验证)，安装文件与原清单逐项对照。日志保存在 `build/tests-out/setup/logs-*/`。验收期间提交变化、工作树变脏、安装树或 EXE 变化均中断交付。
5. 同卷暂存并验证 SHA-256 后写入 `dist/`。正式同名文件拒绝覆盖。核对 `Get-FileHash` 后才将旧包及校验文件归档到 `.cache/releases/<版本>/`。仅在明确获准打标签时，在打包提交创建 `v<版本>`。已有同名标签先核对并报告差异，不自动移动。打包不会推送或上传文件。

## 人工验收

1. 双击 exe（或从任意目录启动）：卡带架、主题、开机动画、音效/音乐、设置、F1 关于、F2 设置、
   `/` 搜索、F3 存档管理、F12 截图、磁带码、暂停/恢复。
2. 手柄（如接入）：方向/确认/取消/Start 与键盘一致；插拔不卡键。
3. 坏内容包：`--check-packs` 列出 error；删除/改坏 skin/sound 后启动有明确日志与回退，不崩。
4. 存档：v2 读写、槽位、旧 v1 档自动升级 + `.v1`、坏档只读、跨卡带拒绝。
5. 联机：`net_smoke.py` 验证双节点发现、三节点通信与重连。卡带 LAN 大厅另手动一局。
6. 性能：`perf_budget.py` 全部卡带 total P95 在提示线内；高密度塔防/弹幕手动观感。
7. 音质：高音量暂停/恢复/stop、master 突变、ducking、音乐状态查询无爆音/卡顿。

## 当前已知限制（发布说明需保留）

- 音频混音有单元测试，CI 不验证真实音频设备。流式采样及多条渲染路径的统一仍需推进。
- 像素基线在 CI 只报告差异，在本地 `release_check.py` 中会阻止发布。JSON 解析保留宽松容错。
- towerdef 4096 字节/值上限在极后期可能逼近；`mods/towerdef-build-pause` 仍为整文件 fork。
- 设置模板/存档列表在极小屏或大量存档时需要滚动（后续）。
