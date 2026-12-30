# 内容包：主题 / 皮肤 / 启动动画 / 音效 / 字体 / Mod

安装版请在 `%LOCALAPPDATA%\PHOSPHOR\shell` 下建立本文的 `theme/` 和 `mods/` 目录。安装位置的 `shell/` 仅供读取出厂范例，修复和升级会恢复这些文件。

主机里能看到、听到的东西——机台外壳、配色与显像管质感、启动动画、系统音效、字体——
全部是**内容包**，都可以被替换或新增。卡带之外，万物皆 Pack。
（界面语言是主机内置的中 / 英两套文案，由设置切换，**不是**内容包；见下文「文案约定」。）

这篇讲：有哪几类包、一个包长什么样、怎么做一个自己的包；以及**玩家侧怎么切换它们**
（设置里的那些开关对应哪些文件）。

> 只是想换个外观？在设置里直接改就够了（见 [playing.md](playing.md)）。
> 本文是给"想改文件本身、或做一份自己的包"的人看的。

---

## 一、内容包类型

| 类型 | 目录 | 它控制什么 |
|------|------|-----------|
| `skin` | `theme/skin/<名称>/` | 主题，选择机壳、漆色和系统界面配色 |
| `cabinet` | `theme/cabinet/<id>/` | 独立像素机壳、屏幕开孔和机身动画 |
| `boot` | `theme/boot/<名称>/` | 启动动画（一段每帧作画的 Lua 脚本，能力等同卡带） |
| `shelf` | `theme/shelf/<名称>/` | 卡带架**内容区**的绘制（一段每帧作画的 Lua 脚本：`draw(ctx)`；不处理输入） |
| `palette` | `theme/palette/<名称>/` | 系统色板，决定主机脚本的 `phos.color.*`（由主题的 `palette` 字段引用，见下） |
| `sound` | `theme/sound/<名称>/` | 系统音效：按键声、插卡声、电流声、环境底噪 |
| `font` | `theme/font/<名称>/` | 字体文件（`.ttf` / `.otf` / `.ttc`），见下节"字体链" |

除 `palette` 和 `cabinet` 由主题引用外，每个类型下都可放
任意多个包，并在设置里随时切换。

Shell 在启动时读取 `theme/icon/phosphor-shell.png` 作为窗口图标。Windows 文件图标来自链接时嵌入的 `phosphor-shell.ico`。替换 PNG 后即可重新打开窗口查看，更新 EXE 图标则需重新构建。

独立播放器和游戏导出的默认图标为 `phos_icon.jpg` 与 `phos_icon.ico`。Editor 的图标位于源码仓库 `tools/art/phosphor-editor.png` 和同名 ICO。开发者可运行 `python tools/make_icon.py` 重新生成三套 ICO。

## 二、包的物理结构

**一个包 = 一个文件夹 + 一个主脚本**（外加可选的 `assets/`）：

```
theme/skin/rust-cabinet/
├── skin.lua            # 主脚本（skin 类型）：机壳引用、漆色与系统界面配色
└── assets/             # 该包自带的其他资源（可选）
```

各类型的主脚本文件名固定：`skin.lua`（skin）、`main.lua`（boot）、
`cabinet.lua`（cabinet）、`shelf.lua`（shelf）、`palette.lua`（palette）、`sounds.lua`（sound）、
`font.lua`（font，可选声明）。

**没有 manifest，也没有第二套身份**：

- **显示名就是文件夹名**。设置界面里的 `< rust-cabinet >` 对应 `theme/skin/rust-cabinet/`，
  一眼能找到、改文件夹名即改显示名，不存在"名字与目录对不上"的可能
- 包的身份由路径决定（类型 = 父目录，id = 文件夹名），无需在文件里重复声明
- 风格的说明写在主脚本首行注释里——作者写给自己也写给玩家看

> 为什么不给内容包用 manifest：卡带需要 manifest，因为它携带运行数据
> （`entry` / `screen` / `sidebar` / `save`…）；内容包没有这类数据，
> 再加一个只放"名字"的文件，就产生了第二套命名，两处可能漂移。

### 可选：API 世代声明 `phos_api`

支持版本检查的内容包可在主脚本**顶层**声明 `phos_api = <整数>`：表示"这个包用到的最低主机
API 世代"，语义与卡带 `manifest.lua` 的 `phos_api` 相同。

- 返回表的主脚本（`skin.lua` / `palette.lua` / `sounds.lua` / `font.lua`）：写在返回表顶层。
- `shelf.lua`：与 `name` / `cols` 一样写**顶层变量**（该脚本的声明是全局，不返回表）。
- `boot/main.lua`：**当前不读取**（启动脚本在完整宿主里执行，包扫描只做结构检查）；
  `--check-packs` 额外执行启动动画首帧的 update 和 draw。
- 缺省 = 不限制（兼容旧包）。`1`..当前主机世代（`kPhosApiVersion`，当前 11）可用；
  **高于主机** → 主机跳过该包并 log warning（附带 requires / 主机版本），`--check-packs`
  报 error；**非法类型或 <1** → 忽略声明并 warning（`--check-packs` 报 warning，
  包仍按"未声明"加载）。

## 三、列表来源与回退顺序

```
设置里可选的内容 = theme/<type>/ 下的每个文件夹（出厂默认也在这里；
palette 由主题声明，不在设置里单列）
        ↓ 该类型一个可用包都没有时
      system/<type>/ 中的固件资源（预留给将来；当前发行版不含此目录）
        ↓ 连它也没有时
      主机内建的硬编码兜底（builtin_skin / builtin_palette / SILENT / 文字自检动画）
```

- 包目录存在但脚本损坏 → 扫描时跳过并写日志；用户选择的包在磁盘上不存在 → 回退到该类型
  列表的第 0 项（第一个可用包；一个都没有时就是内置兜底）。除卡带架样式会 warn 一次外，
  其余类型的"选中项缺失"目前**静默**回退（不留日志）。任何情况下都不会因为内容缺失而开不了机
- 出厂默认包随发行版放在 `theme/<type>/default/`，用户可见、可直接改、可复制成新风格
- 当前发行版**不含** `system/`（字体已并入内容包 `theme/font/`），该目录保留给将来的固件资源；
  "内容被删干净时的兜底区"由各类型内置默认实现（不依赖磁盘）

## 四、激活配置

`config.json`（程序目录下）记录当前激活的包与界面选项：

```json
{
  "theme": {
    "skin": "rust-cabinet",
    "boot": "static-rain",
    "sound": "relay",
    "font": "default",
    "font_size": 0,
    "language": "zh"
  },
  "shelf_style": "window",
  "crt_level": 1,
  "fps": 60,
  "music_volume": 80,
  "sfx_volume": 90,
  "mods_disabled": [],
  "mods_enabled": []
}
```

- `skin`：游戏机主题（外壳 + 它使用的内容色板，见 `skin.lua` 的 `palette`）。色板不再是单独设置项
- `crt_level`：显像管档位 0=OFF 1=WEAK 2=MEDIUM 3=STRONG
  （实现为逐行扫描线 + 孔径格栅 + 辉光）
- `fps`：画面刷新率档位（30 / 60 / 120 / 180）。只改刷新率与 CPU 占用，**不改游戏速度**
- `music_volume` / `sfx_volume`：两路音量各 0~100（界面里分开调）
- `shelf_style`：卡带架样式（`list` 列表 / `window` 藏带室 / 某个 `shelf` 包 id）。
  指向的包不存在时安静回退 `window` 并留日志
- `font`：字体方案（`theme/font/<方案>/` 的目录名；缺字由回退字体兜底）
- `font_size`：字号 = 单元格像素边长（`12`~`24`；`0` = 跟随字体方案声明的 `size`，缺省即 16）。
  整机字符与行距随之缩放（窗口也随格尺寸变大变小）
- `language`：界面语言（`zh` / `en`）—— 主机界面、卡带架简介与启动动画文案都随它切换
- `mods_disabled`：被关掉的**默认开**覆盖层 Mod id 列表（字符串数组，**按 mod-id = 文件夹名**
  记，见「六、Mod 体系」）。空 = 默认开的都生效；在卡带架按 `M` 开关，改动后重启生效
- `mods_enabled`：被打开的**默认关**Mod id 列表（`mod.lua` 里 `default_off = true` 的那些）。
  空 = 所有默认关的都保持关着；同样在 `M` 管理器里开关、改动后重启生效
- 主机设置界面中可视化切换，等价于改写此文件。**全部即时生效并持久化**
  （`mods_disabled` 例外：它需要重启才生效）
- 版本约定：主机版本号是唯一权威（`phos.sys.version()`）；
  卡带/内容包的 `version` 是作者自己的版本，与主机版本无关；
  内容脚本引用版本通过 API（如 `phos.sys.version()`），不硬编码字符串

## 五、各类型补充约定

### cabinet（像素机壳）

在 `theme/cabinet/<id>/cabinet.lua` 中独立作画。id 使用 1..64 个小写字母、数字或连字符。
机身画布以像素为单位，`aperture` 给出图片中留给显示器的矩形。例子在四周留下不等宽的边框。

```lua
aperture = { x = 21, y = 19, w = 320, h = 180 }
local body
function init()
    phos.layer.create("case")
    body = phos.gfx.canvas(362, 233)
    body:clear(phos.color.rgb(cabinet.r, cabinet.g, cabinet.b))
end
function draw()
    body:present("case")
end
```

- 开孔必须在画布内、宽高比为 16:9、宽和高各至少占整图一半。宿主先绘制机壳，
  再在开孔内呈现完整的游戏或主机界面。外壳不经过扫描线、辉光或屏幕染色。
- `cabinet.r/g/b` 取自皮肤的 `enamel`。`cabinet.glass` 控制玻璃效果，反光和弧面画在开孔外。
  F2 的屏幕外观对应 `theme.bezel`，可选 `auto`、`glass`、`flat`、`none`。最后一项完全跳过机壳。
- `init` 适合生成静态底图。可选的 `update(dt)` 和 `draw()` 以约 12 Hz 刷新，灯光或电流按秒推进。
  保持画布尺寸不变。只提交名为 `case` 的可见像素层，开孔仅在装载时读取。脚本与卡带隔离。
- 从 `theme/cabinet/foundry` 复制一个目录，在 `skin.lua` 引用新 id，按 F5 重载。用 `--check-packs` 检查引用、首帧和开孔。
  机壳缺失或脚本异常时仍可显示内容区。
- 控制通道 `state.query.viewport` 给出逻辑像素 `x,y,w,h` 和整窗 `width,height`。
  用 `tools/phos.py` 的 `screen_crop(image, viewport)` 定位窗口或截图内的网格，兼容高 DPI。

### skin（游戏机主题）

复制 `theme/skin/default/skin.lua`，按需替换这些字段。

```lua
return {
  cabinet = "foundry", enamel = {72, 72, 62}, glass = true,
  palette = "default",
  colors = {
    frame={82,102,82}, accent={230,176,91}, ui_fg={203,222,186},
    ui_bg={10,17,14}, ui_dim={142,167,139}, panel={36,53,41},
  },
}
```

- `cabinet="none"` 只显示屏幕。省略 `cabinet` 兼容旧式 `screen/top/bottom/left/right/lamps` 字符外框。旧式外框连同内容区宽高各限 256 格，`screen.y` 应使内容区完整落在网格内。像素机壳不使用这组偏移。
- `palette` 引用系统色板，`colors` 是主机界面角色，游戏的颜色定义见 [卡带格式](cart-format.md#游戏色板)。
- `ui` 可选，供主机控件覆盖字形和间距。
  - `ui.glyphs`：`h / v / tl / tr / bl / br / cursor / bullet / scroll_thumb / scroll_track / table_rule`。
    值必须是**恰好一个非控制字符**的字符串（如 `"─"`、`"▶"`；空串/多字符/控制字符会被忽略并 warning）。
  - `ui.metrics`：`pad_x / pad_y / gap / label_w / indent`，整数。间距类允许 0..16，`label_w` 允许 1..80；
    另有 `repeat_delay`（方向键按住后首次重复前的等待帧数，1..120，默认 18 ≈ 300ms@60Hz）与
    `repeat_interval`（重复间隔帧数，1..30，默认 3 ≈ 50ms@60Hz）。超出范围或非整数会被忽略并 warning。
  - 缺省/非法字段回退出厂字形与度量；`--check-packs` 会把这些软错误列在 skin 的 warning 里。
- 内容区尺寸由主机固定为 80x45（所有皮肤共享）；整机网格大小由皮肤几何（上下装饰行数、左右留白）决定

`inkstone` 演示浅色机壳与深色文字，`graphite` 演示平面玻璃，`bare` 演示无边框。

### boot（启动动画）

设置界面可随时切换，选择持久化。**设置里能看到几项，本目录下就有几个文件夹。**

- 文件：只需 `main.lua`
- 脚本与卡带同构：`update(dt)` / `draw()`，可用 `phos.screen` / `phos.color` /
  `phos.ui` / `phos.sys` / `phos.audio`。像素绘制见 运行目录的 `theme/boot/globe/main.lua`，
  字符与像素混排见 `theme/boot/waveform/main.lua`。在 init 里创建图层和画布，
  每帧 clear、绘制、present。开机动画和机台外壳分开绘制，动画不需要计算外框尺寸。
- **时长由动画自己决定**：脚本顶层可写 `duration = <秒>`（或 `function duration()`），
  未声明用出厂 3.2 秒；按 A 或 Esc 跳过
- **动画可以自带音效**：音频设备在开机动画之前就已就绪，
  所以 `phos.audio.beep / note / perc` 从第一帧起就能发声
  （例如 STATIC RAIN 的沙沙噪声、CART LOADER 的读写头咔哒）
- 此外主机还会播放音效包的 `boot` 事件音（换音效包即换开机提示音）
- 动画作者拥有与游戏作者同等的画面自由度——这是刻意的
- 一个可用包都没有时，回退主机内置的文字自检动画

出厂与随包动画（名字即文件夹名）：

| 文件夹 | 动效 |
|--------|------|
| `default` | TUBE WARMUP：中央亮线展开 + 冲击波 → 自检打字机 + 扫描头左右移动 → 末段电压抖动 |
| `static-rain` | STATIC RAIN：全屏雪花噪点雨 → LOGO 扫描式揭露 → 余噪干扰线（附沙沙噪声） |
| `sweep` | CART LOADER：进度条推进 + 闪烁读写头 + 逐块校验灯点亮（附启动扫频与完成音） |
| `persistence` | PERSISTENCE：写头扫过让字样"显影"，笔画按余辉先亮后暗（两遍扫描 + 就绪报字） |
| `waveform` | WAVEFORM LOCK：示波器栅格上的噪声波逐渐锁相成稳定波形（半格精度曲线 + 读数） |
| `bootlog` | BOOT LOG：逐行滚出的 POST 自检（每行一声轻响）→ 全部 OK 后打出产品名 |
| `spectrum` | SPECTRUM：电平柱跳动 + 峰值保持 + 倒影 + 扫描光标 → 收平成基线 → 锁定音 + 产品名 |
| `pulse` | PULSE：同心环扩散/收束 + 雷达扫描线 + 火花 + 同步率 HUD → 产品名在核心处亮起 |
| `ember` | EMBER：底部一排炉火跳动 + 火星升腾 → 产品名从火中浮出 |
| `stardust` | STARDUST：星辰向心汇聚成星滴 → 坠落水面溅起涟漪 → 产品名自水面浮起 |
| `helix` | HELIX：双螺旋——两条正弦链缠绕 + 碱基对逐个点亮 → 合拢后产品名亮起 |
| `circuit` | CIRCUIT：电路板通电——正交走线逐段点亮 + 电流亮点流动 + 焊盘闪烁 |
| `globe` | GLOBE：线框地球——经线随自转流动 + 陆地扫描 + 轨道卫星掠过 |
| `sonar` | SONAR：深潜下潜（深度计/气泡/光柱）→ 声呐 ping 同心环外扩、回声响点连成海底与机台轮廓 → 生物荧光 → 产品名自深处上浮 |
| `calligraphy` | CALLIGRAPHY：卷轴展开 + 墨点入砚晕开 → 毛笔**逐笔**写产品名（湿墨渐干 + 洇晕）→ 朱砂阴文印章 |
| `clockwork` | CLOCKWORK：上发条 → **等模数齿轮真咬合**转动 → 指针加速扫过表盘并锁定 → 中央开启露出铭牌 |

> **文案约定**：出厂默认字体方案已带中文字体（`theme/font/default/font-cn.otf` 作回退），
> 中文与 ASCII 都能显示。但一个包要在**任何**字体方案下都不缺字，只能用 ASCII 写文案
> ——用户可以自己做一个只含 ASCII 的字体方案（缺字以 `?` 占位）。
>
> **语言**：启动动画是以卡带形式运行的 Lua 脚本，面向玩家的文字按语言给两列、
> 取值用 `phos.lang.dict`（整张表）或 `phos.lang.pick`（单条），缺 en 会自动回落中文；
> 按显示宽度居中的用 `phos.text.width`；`#str` 是字节数不是列数。
> **皮肤（skin）里的字不参与本地化**：那是机台装饰（铭牌、贴纸、铭文），
> 写成 **ASCII 字符画**。
> 皮肤脚本也拿不到语言 API（内容包沙箱只有 `phos.text.width` / `truncate`）。

### shelf（卡带架样式）

决定**卡带架内容区长什么样**：选中哪张卡带、卡片怎么排、怎么高亮。设置界面"卡带架样式"
一行可随时切换，选择持久化。`list` 为内置列表，`window` 对应默认像素包，缺失时回退到内置轮播。除此之外，
这里每多一个文件夹，设置里的候选就多一项。

- 文件：只需 `shelf.lua`。文件夹名是稳定标识（`config.json` 的 `shelf_style` 用 id）；
  **显示名**由脚本顶层声明（见下），没声明才回落文件夹名
- 脚本与开机动画同构的一段 Lua：**必须有 `function draw(ctx)`**，`update(dt)` 可选
  （每逻辑帧先调 `update`、再调 `draw`）
- **只读绘制，不处理输入**：上下移动光标、搜索、Enter 插卡、Esc 一律仍归主机。
  包只负责把内容区画出来——它拿不到输入，也不该有交互逻辑
- 启动动画和卡带架均可用 `phos.gfx.canvas` 及 `phos.layer` 在开孔内绘制像素画面。
  把文字用 `phos.ui.region(...,{layer="层名"})` 放在同层的像素之上。每帧重新提交。
  卡带架使用图层时自行绘制页脚，搜索框和搜索提示由主机叠加。参考 `theme/shelf/window`。
- **空列表**（一张卡带都没有）由主机自己画"无卡带"提示，不会调用包

**顶层声明**（写在 `shelf.lua` 最外层，主机在扫描时读；它们不进入 `ctx`）：

```lua
name = { zh = "卡片墙", en = "GRID" }  -- 设置里显示的名字（也可是字符串，如 name = "GRID"）
cols = 4                               -- 每行个数：主机据此把上下键映射为逐行移动
```

- `name`：本地化显示名。缺 `en` 回落 `zh`，两者都没写回落文件夹名。设置界面里"卡带架样式"
  一行显示它（`列表`/`橱窗` 两个内置项不变）。坏包 / 读不到声明时静默回落文件夹名
- `cols`：给主机做**二维导航**用。声明了正整数 `cols` 的内容包，方向键按网格移动——
  上/下 = ∓`cols`、左/右 = ∓1，越过一端从另一端**环绕**回来；
  `cols` 缺省/0 时上下至少也按 ∓1 动（不会"按了没反应"）。内置 `list`（上下 ∓1）与
  `window`（左右 ∓1）行为同此。无论哪种，移动都在**搜索过滤后的命中集**里进行

`draw(ctx)` 收到的 `ctx` 是一张**只读表**：

| 字段 | 含义 |
|------|------|
| `ctx.carts` | 当前架上的卡带（**已按搜索过滤**）。每项含 `id`、`version`、`name`（本地化名）、`desc`（本地化简介）、`icon_rows`（字符画行）、`icon_colors`（`["#"]={r,g,b}`）、`broken`（损坏标记） |
| `ctx.cursor` | 当前选中项（**1 基**，对应 `carts` 下标） |
| `ctx.count` | 卡带数量（= `#ctx.carts`） |
| `ctx.content` | 内容区矩形 `{x, y, w=80, h=45}`（相对整屏；`phos.screen` 用的是它的局部坐标） |
| `ctx.lang` | 当前界面语言 `"zh"` / `"en"` |
| `ctx.colors` | 界面配色 `{fg, accent, frame, dim, bg, panel}`，每项 `{r,g,b}`——随主题/色板走，**别写死 rgb** |
| `ctx.time` | 卡带架自己的时钟（秒），供动画用 |

- 找包 / 回退顺序与其它内容包一致（见"三、列表来源与回退顺序"）：`theme/shelf/` 优先，
  其次 `system/shelf/`；`config.json` 里的 `shelf_style` 指向的包不存在 → 回退 `window`
- **包脚本加载失败 / 运行报错 → 安静回退内置样式 + 日志告警**，绝不因此开不了机或卡住
  （与开机动画同一道看门狗）

随包样式（文件夹名 / 声明的显示名）：

| 文件夹 | 显示名 | 构图 |
|--------|--------|------|
| `grid` | 卡片墙 / GRID | 卡带墙：网格排布卡带图标（`cols = 4`），当前项 accent 高亮（带轻微呼吸）、其余变暗，跨屏滚动时内容平滑上下滑动，行数多于一屏时右侧滚动条，底部一行名称 + 简介 |

### palette（内容色板）

色板 = 主机内置项 `NONE (RAW)`（原色原样：黑底白字，不加扫描线与色调）+ `theme/palette/` 下的每个文件夹。
**它不再是一个单独设置项**：每个 `skin.lua` 用 `palette = "<名称>"` 声明自己用哪套色板
（缺省 `default`；找不到就回落 `NONE (RAW)`）。游戏颜色始终由卡带提供。

`palette.lua` 返回配色表与 CRT 参数，所有字段可缺省（回退默认）。其中
`black` 是主机脚本的**清屏底色**、`white` 是默认**前景/文字色**：浅色主题（如配 `paper` 色板）
就是"浅底深字"：

```lua
return {
  scan = 0.08,                    -- 扫描线强度 0~1（设置界面的开关是总闸）
  tint = { 235, 255, 235 },       -- 显像管整体色调（乘算，含外壳界面）
  colors = {                      -- 12 色槽位，对应 phos.color.* 常量
    black = {0,0,0}, white = {230,255,230}, gray = {140,160,140},
    dark_gray = {60,80,60}, red = {255,80,80}, green = {80,255,120},
    blue = {90,140,255}, yellow = {255,230,90}, cyan = {90,230,230},
    magenta = {230,90,230}, orange = {255,160,60}, purple = {160,100,255},
  },
}
```

- 切换即时生效：CRT 参数作用于全部画面，色槽热更新到运行中的卡带
- **色板不是单独的设置项**：它随 `skin.lua` 的 `palette` 字段生效；主题选择持久化在
  `config.json`，重启后保持
- 可选 `crt.frag`：完全自定义后处理 shader，高级用户入口 **[未实装]**

随包色板（名字即文件夹名）：`default`（荧光绿）、`amber`（琥珀）、`ice-blue`（冰蓝）、
`slate`（灰白）、`paper`（纸面深墨）、`crimson`（血橙红，配 `crimson-arcade`）、
`eva`（初号机紫/绿/橙，配 `eva-unit01`）、`abyss`（深海蓝青，配 `abyssal`）、
`inkwash`（宣纸墨朱，**浅底深字**，配 `inkstone`）、`verdigris`（黄铜铜绿，配 `brasswork`）。

### sound（音效包）

主机事件音的来源。默认全部为**合成音**（无需二进制素材，契合字符机气质）。

- 文件：只需 `sounds.lua`
- 事件名：`boot`（开机）/ `insert`（插卡）/ `eject`（拔卡）/ `key`（按键）/
  `confirm`（确认）/ `error`（故障）
- 缺失的事件静默跳过，主机不报错

```lua
return {
  boot    = { wave = "square", freq = 220, sweep = 880, dur = 0.45, volume = 0.30 },
  insert  = { wave = "noise",  dur = 0.16, volume = 0.35 },
  key     = { perc = "K" },             -- 也可用打击乐记号
  eject   = { wave = "square", freq = 520, sweep = 90, dur = 0.24 },
  error   = { file = "assets/fault.wav" },  -- 或指向包内音频文件（优先）
}
```

随包音效包（名字即文件夹名）：

| 文件夹 | 风格 |
|--------|------|
| `default` | P-1：机械触点、插槽弹簧和机箱共振采样（出厂默认） |
| `soft` | SOFT TONES：正弦波，起振 / 释放较慢，音量较低 |
| `relay` | RELAY CLACK：噪声与低频咔哒，机电继电器质感 |
| `chip` | CHIP BEEP：8 位芯片音，方波短促跳脱 |
| `deep` | DEEP HULL：低频厚重，机箱共振的沉响 |
| `glass` | GLASS BELL：清脆玻璃钟，正弦高频余音长 |
| `muted` | MUTED：轻柔极简，正弦极短低音量 |
| （主机选项） | SILENT：不播放任何主机事件音（卡带的音乐音效不受影响） |

> **卡带的音乐与音效不在这里**——它们随卡带分发（见 `api-reference.md` 的 `phos.audio`），
> 因此每张卡带的听感可以完全不同。

### font（字体方案）

字体包就是一套**字体方案**（与其它内容包一样，**文件夹名即方案名**），可在设置里切换；
出厂默认方案是 `default`，随发行版提供：

```
theme/font/default/
    font.ttf        角色 font    —— 主字体：ASCII 与整机字形风格
    font-cn.otf     角色 font-cn —— 回退：补齐主字体缺的码位（中文）
```

- 扩展名 `.ttf` / `.otf` / `.ttc` 均可（TTC 取第 0 号字体）
- **取字规则**：主字体 `font.*` 排最前，其余 `font-*` 回退按名称排序在后，
  依次取第一个含该字形的字体；都没有则显示 `?` 占位
- **方案声明（可选）** `theme/font/<方案>/font.lua`：不写就按上面的文件名规则；写了可显式声明
  字号范围与回退顺序，不必靠文件名表达意图：

  ```lua
  return {
    size = 16,                     -- 方案默认字号 = 单元格像素边长（行距随之变）
    min = 12,                      -- 设置界面可调范围下限
    max = 24,                      -- 上限（硬上限 32；Mod 覆盖本文件可抬高）
    order = { "font", "font-cn" }, -- 回退顺序，按 stem 或文件名；首个为主字体
  }
  ```

  `order` 里没列到的字体文件按文件名规则**附在其后**（绝不静默丢字）；`size` 是方案声明的默认字号。
  `min`/`max` 是**设置界面"字号"行的可调范围**——抬高 `max` 就是"允许更大的字"，
  且**可用 Mod 覆盖**（由 `mod.lua` 的 `overrides` 声明，例如
  `["default/font.lua"] = "font.lua"`；不改原文件，见「六、Mod 体系」）。
- 坏字体文件被跳过并告警；方案缺失或装不出字体时退回 `default` 方案并告警
  —— 绝不因此开不了机
- 更换中文观感：复制 `default/` 成新目录（如 `theme/font/hei/`），换掉字形文件，
  再切到该方案；打开任一带中文的卡带（如 `carts/snake`）可确认覆盖情况
- 纯 ASCII 的像素英文观感：建一个只放 `font.ttf` 的方案，中文显示为 `?` 占位

切换入口：`SETTINGS` → `FONT SCHEME` / `FONT SIZE` 两行（左右键切换，立即生效并写回 `config.json`）。
`FONT SIZE` 是**字号 = 单元格像素边长**（范围由字体方案的 `min`/`max` 声明，缺省 12~24，默认 16）：
整机字符与行距随之缩放（窗口也随格尺寸变大变小）。下面有一个**字形预览框**实时显示当前方案与
字号下的各类字形样本。

> 出厂默认方案里的中文字体体积大、**授权由使用者承担**，
> 随仓库分发前需确认授权。

**全角字符占两格**：CJK 字符在网格里占 2 列、UTF-8 占 3 字节。
卡带排版一律用 `phos.text.width(str)` 取列数（`#str` 是字节数）。

## 六、Mod 体系

### 覆盖层 Mod（Resource Override）——已实装

**`mods/` 下每个文件夹就是一个独立 mod**：文件夹名 = mod 名。里面直接放这个 mod 独有的
内容（扁平，文件名自由），再由它自己的 `mod.lua` 清单**声明这些内容覆盖到哪里**：

```
mods/<mod-id>/                 一个 mod（文件夹名 = mod 名，如 font-resize）
├── mod.lua                    必需清单（见下）
└── <任意文件名>                该 mod 独有的内容（扁平；也可放子目录，如 files/x.lua）
```

- **覆盖键**仍是 `<目标id>/<包内路径>`（`mod_override(target_id, rel_path)` 的查询接口不变）
- 目标 id：内容包的文件夹名、字体方案名，或卡带 id（目录名；`.phos` 单文件取文件名去后缀）
- 「包内路径」与包内一致（`font.lua` / `skin.lua` / `panel.lua` / `assets/…`）
- 一个 mod 可注册多条 overrides（多目标 / 多文件）
- 查找顺序：命中的 mod 覆盖优先，否则包内本体兜底；**mods 无需修改原包**，删除即还原
- 顺序与冲突：按 **mod-id 字典序**叠加，两个 mod 注册同一键时后者覆盖前者并写日志告警
- 未启用的 mod（见下「默认开关」）**整份不进表**，但仍列在管理器里
- 覆盖层只替换"内容"，不改变"身份"

**`mod.lua`（必需清单）**：一个**纯返回表**的 Lua（不调用任何 API）：

```lua
return {
  name = { zh = "字体放大", en = "Font Resize" },   -- 显示名；缺省 = 文件夹名
  desc = { zh = "字号上限 24 → 28", en = "…" },     -- 说明（可空）
  default_off = true,                               -- 可选：出厂默认关闭（缺省 false）
  overrides = {                                     -- 覆盖注册（必需）
    ["default/font.lua"] = "font.lua",              -- 键 = "<目标id>/<包内路径>"
  },                                                -- 值 = 本 mod 目录内的相对文件
}
```

`name` 也可直接给字符串（中英同值）；只写一种语言时互补，都不写则显示文件夹名。
`overrides` 的值指向**本 mod 目录内的文件**（相对该文件夹；允许子目录）。
**没有 `mod.lua`、读不出表、或没有 `overrides` 表**的文件夹不算 mod——`log::warn` 后跳过；
`overrides` 为空表 = 只登记、不覆盖任何东西。键非法（缺 `<目标id>/<路径>` 形态）、
值指向的文件不存在等条目跳过并告警。

**默认开关（`default_off` / `mods_disabled` / `mods_enabled`）**：每个 mod 有一个**默认**
启用态——不带 `default_off` 的**默认开**（放进去即生效），带 `default_off = true` 的**默认关**
（出厂附带但玩家要显式打开，如「塔防建造暂停」）。是否**生效**由默认态 + `config.json`
的两个列表决定：

```
生效 = default_off ? (mod-id ∈ mods_enabled) : (mod-id ∉ mods_disabled)
```

- `mods_disabled`：被关掉的**默认开** mod（缺省/空 = 默认开的都生效）
- `mods_enabled`：被打开的**默认关** mod（缺省/空 = 默认关的都保持关着）
- 两个列表都按 **mod-id** 记，各自是一个字符串数组，互不干涉

卡带架上按 **`M`** 打开 MODS 浮窗，逐条勾选要生效的 mod（没有 mod 时页脚不显示 `[M] MODS`、
也不响应此键）。列表里显示的是 **mod 的显示名**（`mod.lua` 的 `name`，本地化；缺省即文件夹名），
勾选态 = **有效启用态**。确认后：

- 按每个 mod 的 `default_off` 把新状态写回两个列表：默认关的**打开**→写进 `mods_enabled`、
  **关闭**→从 `mods_enabled` 移除；默认开的**关闭**→写进 `mods_disabled`、**打开**→从
  `mods_disabled` 移除（即：回到各自默认态就不在表里）
- **改动后需要重启主机才生效**：覆盖层是启动时扫描进表的，主机确认后会立即重启
  （让"改了没生效"不会发生）
- "有没有变化"按**有效启用集**比较：关掉又开回 = 没变，只关窗、不重启

**唯一例外：卡带的 `manifest.lua` 不可被覆盖。** 身份
（`id` / `entry` / `save` 等）必须稳定，从而扫描、打包与运行时
对同一张卡带保持一致认知。

> 主机这边只有一处实现：`core/mods.cpp` 是纯查询表（`mod_override` / `set_overrides`，
> 并据两个配置列表 + `default_off` 回答"某 mod 是否生效"，不碰 Lua），`pack/pack.cpp` 的
> `scan_mods` 负责读各 `mod.lua`、按启用集过滤、按 mod-id 字典序叠加成表，App 在内容扫描前
> 喂给 core。**不硬编码任何具体 mod**——引擎提供的是"覆盖任意内容文件"这条通用能力，
> 具体改什么由 mod 自己决定。

### 脚本插件 Mod（Lua Plugin）——第二世代预留

主机级 Lua 插件：修改开机流程、在系统菜单加页、给所有卡带挂作弊层。
架构上已通过"API 注册表开放注册"预留接口，**当前世代不实现**。

## 七、常见改动对照（速查）

1. 想换机器外观 → 做 `skin` 包，放 `theme/skin/`
2. 想改开机仪式感 → 做 `boot` 包，写 Lua 动画
3. 想换卡带架样式 → 做 `shelf` 包，放 `theme/shelf/`，实现 `draw(ctx)`
4. 想换卡带配色 → 编辑卡带 `manifest.lua` 的 `colors`
5. 想改某张卡带 → 不动原卡带，在 `mods/` 里做覆盖层
6. 包损坏或缺失 → 删掉它，机器自动回退默认
