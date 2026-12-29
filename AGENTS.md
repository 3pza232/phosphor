# 卡带开发入口

在仓库开发卡带时，源码位于 `package/carts/<id>/`。
构建时同步到运行目录，直接修改运行副本会让同步工具跳过该目录。

外观包位于 `package/theme/`，入口见 [内容包指南](docs/content-packs.md#cabinet像素机壳)。
像素机壳与游戏网格独立，截图用 `state.query.viewport` 和 `phos.screen_crop` 定位屏幕。

## 独立游戏项目

开发独立游戏时可在仓库根执行 `cmake --preset dev` 和 `cmake --build build --target phosphor-sdk`。
用 `python tools/project_sdk.py --project <已有父目录> new --id mygame` 新建，进入项目后按其 `AGENTS.md` 使用 `python dev/phos.py`。
共享工具和 MCP 无需 Shell 或 Editor，见[独立项目指南](docs/devkit.md#独立项目与-mcp)。仓库出厂卡带仍按下节操作。

## 新建与运行

日常开发、运行和验收使用唯一的 `build/`。从仓库根执行
`cmake --preset dev` 和 `cmake --build --preset dev`，启动 `build/phosphor-shell.exe`。
发行只用 `python tools/package_release.py`，不要复制整个运行目录。

- `dist/` 只保留当前 Windows Setup 与同名 `.sha256`。出厂卡带以 `shell/carts/<id>/` 源码目录交付。
  单卡试包用 `--out build/tests-out/<专项>/<id>.phos`，不要在仓库的 dist/ 另放单卡。
  实装验收通过后把旧发行包归档到 `.cache/releases/<版本>/`。正式发布前更新主机版本和 CHANGELOG，标签指向打包提交。
- 截图、日志和临时验证脚本放 `build/tests-out/<专项>/`，玩家存档用 `build/saves/`。
  清理前运行 `python tools/clean.py` 预览，退出测试后加 `--apply`。不要整体删除 tests-out，旧环境下可能有工具链和模拟器。
  测试通过 `--save-dir` 和 `--recent` 隔离，避免污染玩家数据。
- `.cache/` 中的历史副本不参与构建和搜索。不要将它们当作源码或运行入口。
  回归基线仅在核实预期变化后更新。

新卡带用未占用的英文小写 id，已有卡带跳过生成步骤。

```powershell
./build/phosphor-shell.exe --new package/carts/mygame
cmake --build build
Set-Location build
./phosphor-shell.exe --cart carts/mygame
./phosphor-shell.exe --check-cart carts/mygame
python ../tools/cart_verify.py --cart mygame --keys right a --expect play
```

## 最小可玩闭环

- 阅读 [开发指南](docs/devkit.md)、[格式](docs/cart-format.md) 与
  [接口注解](package/devkit/phos.lua)。从 [潮汐邮差](package/carts/tidepost/) 可看到完整的小型回合制范例。
- 规则模块只接收状态和动作。输入、音频、存档放入口，渲染只读状态。
  随机事件用宿主提供的随机源，动画按 dt 推进。
- `cart_verify.py` 直接验证源码与临时打包版本。按键与预期模式按玩法调整，模板回归用 `--template`。
- 透视相机和街区贴图见 `package/carts/leviathan/`（API 12）。每帧清理画布深度，再提交网格和 HUD。
- 像素卷轴、瓦片遮挡、动画事件和粒子见 `package/devkit/examples/relay`（API 11）。
- 多色半格精灵用 API 9 的 `phos.screen.pixels()`，创建一次，逐帧提交。
- 独立像素层用 API 10 的 `phos.gfx.canvas()`，参考 `package/devkit/examples/prism/`。
  在 build 下用 `python ../tools/graphics_smoke.py` 验证截图，加 `--gl` 验证窗口。
- 在 `manifest.lua` 的 `colors` 定义游戏色板，用 `phos.color` 取色。语义色与混色需要 API 8。按键名从 `phos.input.key_name` 获取。
  检查默认主题和 inkstone 下游戏区像素一致性、中英文长标签、失败与重开界面。
- 用 `phos.observe` 暴露可断言的局面、目标和结果。用真实输入验证至少一次完整对局。
  [控制通道示例](tools/tidepost_smoke.py) 演示隔离存档、按键、重载与断言。
  不连续的数字键序列化后可能变成字符串，跳关存档用显式字符串键。
- 新增卡带会改变卡带架。先跑 `python ../tools/shell_golden.py`，确认差异后再
  用 `--write` 更新并审查 diff。单卡验证后执行 `python ../tools/run_checks.py`。
