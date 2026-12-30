# 性能验收

每次对比固定构建类型、测试机器、分辨率、种子、采样间隔、玩法和电源模式。用 Release 构建，保存原始 JSON。变化明显时先重复，再定位热点。不要把一次空闲菜单的结果推广到整局。

## 游戏内调试台

在主机按反引号打开，Esc 关闭。面板打开期间，曲线按逻辑帧记录更新、绘制和文字图层合成的 CPU 耗时之和，最多保留 180 帧。窗口反复呈现同一帧不会重复采样。暂停、插卡闪烁时跳过的绘制以及失败帧不计入。拔卡或关闭面板会清空样本。P95 取升序第 `ceil(0.95 × N)` 项。窗口 FPS 包含面板开销，正式测量请使用下面的独立采样工具。

## 卡带逐帧采样

在 `build/` 执行。存档、配置与最近打开记录由测试宿主隔离。

```powershell
New-Item -ItemType Directory -Force tests-out/perf
python ../tools/perf_budget.py --samples 180 --every 1 --json > tests-out/perf/before.json
# 修改、重新构建后，保持相同采样协议
python ../tools/perf_budget.py --samples 180 --every 1 --baseline tests-out/perf/before.json --strict --json > tests-out/perf/after.json
```

- 默认每 3 帧采 1 帧，共 60 个样本。`--every 1` 逐逻辑帧采样。两次预热各 30 帧，期间按各卡带约定尝试进入玩法。`modes` 记录卡带主动暴露的模式，空列表表示没有可识别的字符串模式。
- `total` 是同一帧的 update、draw 与文字图层合成之和。报告给出 P50、P95、P99、最大值和超过 16.67 ms 的帧数。它不包含完整 GPU 呈现、输入传输和显示器延迟。
- `ready_ms` 是启动测试子进程到控制通道可用的墙钟时间，包含轮询等待，不能当作纯游戏加载耗时。`lua_peak_kib` 是采样点的 Lua 内存最大值。Windows 的 `working_set_peak_mib` 是整个宿主进程的峰值工作集，包含共享页和字体，无法单凭此值判断泄漏。
- 测量失败始终以非零退出。`--strict` 会对 total P95 超过半帧（8.33 ms）、相同玩法的任一阶段 P95 增长同时超过 1 ms 和 25%、指定基线不可比返回失败。没指定基线时只检查当前数据。旧报告没有采样协议时只按原默认设置对比。机器负载不同的结果应单独保存。
- 性能报告可在 Editor 工作区里手动打开。观察器不会替你启动测试。

## 桌面窗口

```powershell
./phosphor-player.exe --cart devkit/examples/orbit --profile --frames 211 --cell 12 --offline --mute --save-dir tests-out/perf/saves --report tests-out/perf/window.json
```

仅显式指定 `--profile` 时采样，需要窗口和 `--report`，帧数 32..100000。前 30 帧预热，最后一帧留给截图，示例得到 180 个样本。每次呈现推进一个逻辑步。

| 字段 | 范围 |
|---|---|
| `window_ms.step` | 引擎单步与输入法状态同步 |
| `window_ms.submit` | CPU 提交绘制到交换前，可能含驱动等待 |
| `window_ms.swap` | 交换缓冲调用耗时，可能含垂直同步等待 |
| `window_ms.frame` | 事件轮询前到交换返回后的整段墙钟时间 |

分位数各自计算，不能直接相加。窗口计时没有强制 GPU 同步，也不表示屏幕实际显示的帧率。不同显示器刷新率会影响结果。

## 独立运行库压力测试

在仓库根目录构建 dev 后执行。测试只使用 `build/tests-out/engine-stress/` 下的临时卡带、报告和存档。保留基线时先确认画面符合预期。

```powershell
python tools/engine_stress.py --repeat 5 --json build/tests-out/engine-stress/base.json
python tools/engine_stress.py --repeat 5 --baseline build/tests-out/engine-stress/base.json --json build/tests-out/engine-stress/current.json
```

[负载脚本](../../tests/stress.lua) 分别运行基础帧、六层文字、2048 个粒子和 80 条独立弹道（240 个碰撞盒）。每轮启动独立的 Player，固定种子 1、格边长 8，预热 60 帧后测 240 帧。报告给出每轮逻辑步 P95、峰值和多轮 P95 的中位数。测量包含更新和绘制指令，排除截图、观察回调、按需字符合成与最终显示。

默认回归重复三轮，逐轮核对末帧状态和 PNG 摘要。指定基线后还会核对历史结果，时间差只作提示。不同机器、编译器、字体或脚本版本应分别建立基线。场景参数、画面或状态发生预期变化时先人工审查，不要自动覆盖。

报告的 `player_bytes` 是本次构建的 `phosphor-player.exe` 文件大小，不含字体、游戏内容和外部动态库。带此字段的基线会额外显示体积变化。可用 `--max-player-bytes` 指定同一工具链、构建配置和符号处理方式下的字节预算，超出即失败。不要将开发构建的上限套用到发行版或其他平台。

MinGW 的 Release 构建默认移除 Player、Shell、CLI 和两个启动器的静态符号表。库和测试保留符号。需要按源码行调试时使用 RelWithDebInfo。比较不同版本的程序体积时记录构建配置，移除符号表带来的磁盘节省不能直接折算成运行内存或帧率收益。

## 会话回收

在 Windows 的 `build/` 下执行以下命令。CTest 的 `phosphor-sessions` 只跑 12 轮，长测按需执行。

```powershell
./phosphor-engine-tests.exe --soak ../tests/soak 10000
python ../tools/v16_smoke.py
```

第一条命令复用同一个 Runtime，每轮推进 120 帧，在更新异常、绘制异常和正常结束之间轮换。验证第 0 帧，检查重新加载时的输入、画布和宿主状态。测试卡带在 Lua 终结回调中再次捕获输入、创建图层，用来验证销毁顺序。CSV 在第一轮和每十轮等采样点记录进程私有字节，观察预热后是否持续上升。无窗口加速运行无法覆盖显卡驱动或真实设备的长期行为。

[双宿主回归](../../tools/host_parity_smoke.py)另测 Lua 日志转换异常。Shell 在开启日志时连续打印 512 次，每次先传入 64 KiB 字符串，再传入转换会报错的对象。检查捕获异常后仍能写入完整日志，Windows 上可取得进程统计时还检查峰值工作集增量低于 16 MiB。该指标与会话长测的私有字节口径不同。

第二条命令保留 52 个已释放的预加载句柄，验证未提交的 PNG 批次能及时回收。在可读进程计数器时限制峰值工作集增量。峰值工作集与上面的私有字节口径不同。

## 进一步验证

出厂卡带脚本覆盖固定路线，另需对具体作品验证大量同屏实体、切换场景、长时间运行和反复读档。移动端要在代表性真机上另测触控延迟、后台恢复、内存压力和持续温升。Web 和广告素材还要测下载、首帧可交互时间与 WebView 内存。跨平台不能沿用 Windows 的绝对值。
