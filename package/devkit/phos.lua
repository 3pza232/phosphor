---@meta
-- PHOSPHOR Host API —— 编辑器补全定义（EmmyLua / Lua Language Server）
--
-- 用法（VSCode + Lua 插件）：在卡带工程里引用本文件即可获得补全与参数提示，
-- 例如在 .luarc.json 中：
--   { "workspace.library": ["../devkit/phos.lua"] }
--
-- 本文件只描述类型，不参与运行；实现见 src/api/。
-- 规范文档见 docs/api-reference.md。

---颜色：游戏使用 manifest.colors，主机脚本使用 skin.palette
---@class phos.Color
---@field r integer
---@field g integer
---@field b integer
phos = {}

---@class phos.color
---@field black phos.Color
---@field white phos.Color
---@field gray phos.Color
---@field dark_gray phos.Color
---@field red phos.Color
---@field green phos.Color
---@field blue phos.Color
---@field yellow phos.Color
---@field cyan phos.Color
---@field magenta phos.Color
---@field orange phos.Color
---@field purple phos.Color
---@field background phos.Color
---@field text phos.Color
---@field muted phos.Color
---@field surface phos.Color
---@field accent phos.Color
---@field warning phos.Color
---@field danger phos.Color
phos.color = {}

---在两种颜色间插值，超出范围取端点，非有限权重取第一个颜色。
---@param a phos.Color
---@param b phos.Color
---@param t number 0~1
---@return phos.Color
function phos.color.mix(a, b, t) end

---构造自定义颜色
---@param r integer 0~255
---@param g integer 0~255
---@param b integer 0~255
---@return phos.Color
function phos.color.rgb(r, g, b) end

---API 11。色板内容的二进制比较键，供缓存失效判断。
---@return string
function phos.color.key() end

---@class phos.screen
---@field width integer
---@field height integer
phos.screen = {}

---屏幕网格尺寸（字符格），恒为 80x45。**含侧栏覆盖的部分**：
---画"游戏画面"请用 phos.screen.playfield()，否则右侧会被侧栏挡掉几列
---@return integer w, integer h
function phos.screen.size() end

---可玩区：内容区扣掉侧栏以后的那一块（左上角 + 宽高）。任何"自适应铺满"的排版
---都应该以它为准——侧栏宽度可以随包声明，也能在运行时用 phos.panel.resize() 改，
---所以它是**函数**而不是字段：每次都按当前宽度算
---  local px, py, pw, ph = phos.screen.playfield()
---@return integer x, integer y, integer w, integer h
function phos.screen.playfield() end

---写入单个字符（越界裁到内容区，不会画到侧栏或机身装饰上；省略 bg = 保留该格原有背景）
---@param x integer
---@param y integer
---@param ch string|integer 字符（也可给**码点**整数）
---@param fg phos.Color|nil
---@param bg phos.Color|nil
---@param scale integer|nil 字号倍数：>=2 时是大字号（占 scale 列 x scale 行），上限 3；省略=1
function phos.screen.put(x, y, ch, fg, bg, scale) end

---写一行文本（超出内容区宽度的部分按**显示宽度**截断，汉字算两格；省略 bg = 保留该格原有背景）
---@param x integer
---@param y integer
---@param text string
---@param fg phos.Color|nil
---@param bg phos.Color|nil
---@param scale integer|nil 字号倍数（>=2 时每个字占 scale 列 x scale 行，逐字前进）
function phos.screen.print(x, y, text, fg, bg, scale) end

---填充矩形（**总是写底色**，省略 = 黑）
---@param x integer
---@param y integer
---@param w integer
---@param h integer
---@param ch string|integer 字符（也可给**码点**整数）
---@param fg phos.Color|nil
---@param bg phos.Color|nil
function phos.screen.fill(x, y, w, h, ch, fg, bg) end

---清屏（**总是写底色**，省略 = 黑）
---@param fg phos.Color|nil
---@param bg phos.Color|nil
function phos.screen.clear(fg, bg) end

---读取某格字符（与 `--dump-screen` 是同一份字符屏幕，两者可逐字对照）。
---越界（内容区之外）返回空串

---@param x integer
---@param y integer
---@return string ch, phos.Color fg, phos.Color bg
function phos.screen.get(x, y) end

---一次写多行（每行一条字符串）：地图/画面搬运用，比逐格 put 少一堆调用。
---超出内容区宽度的部分按**显示宽度**截断，不会溢到机身装饰上；**总是写底色**（省略 = 黑）
---@param x integer
---@param y integer
---@param rows string[]
---@param fg phos.Color|nil
---@param bg phos.Color|nil
function phos.screen.blit(x, y, rows, fg, bg) end

---在**同一格**追加一笔（叠加）：不清掉这一格已有的字形与笔迹。
---两笔各自按字形覆盖率混合，"两个东西落在同一格"因此是叠加而不是顶替
---@param x integer
---@param y integer
---@param ch string|integer 字符（也可给**码点**整数）
---@param fg phos.Color|nil
---@return boolean ok false = 越界，或这一格已叠满（3 笔）
function phos.screen.blend(x, y, ch, fg) end

---只写这一格的**底色**：字形与已叠的笔迹都不动。
---"背景比字形宽一格"就在本格之外再 back 一次
---@param x integer
---@param y integer
---@param bg phos.Color|nil 省略 = 黑（与 fill 同组：这是"写底"的调用）
function phos.screen.back(x, y, bg) end

---整块只写底色（与 fill 的分工：fill 连字形一起写）
---@param x integer
---@param y integer
---@param w integer
---@param h integer
---@param bg phos.Color|nil
function phos.screen.back_rect(x, y, w, h, bg) end

---在**子位**上落一笔：一格 = 2x2 子位（(x, y) 是子格坐标）。
---同一格的多次 plot 合并成一个象限字形，位序由引擎定义（左上 / 右上 / 左下 / 右下）
---@param x integer 子格坐标（0 ~ 宽度*2-1）
---@param y integer 子格坐标（0 ~ 高度*2-1）
---@param fg phos.Color|nil
function phos.screen.plot(x, y, fg) end

---API 9。创建可跨帧复用的透明半格画布，坐标原点为内容区左上角。
---@return phos.PixelBatch
function phos.screen.pixels() end

---@class phos.PixelBatch
---@field plot fun(self: phos.PixelBatch, u: integer, v: integer, color: phos.Color)
---@field sprite fun(self: phos.PixelBatch, u: integer, v: integer, rows: string[], colors: table, scale?: integer, flip?: boolean, tint?: phos.Color) 未映射的码点透明。放大 1..8 倍，可逐行水平翻转、统一染色。
---@field clear fun(self: phos.PixelBatch) 丢弃待画内容。
---@field flush fun(self: phos.PixelBatch, target?: string|phos.Region): integer 省略画到内容区。API 10 可传层名或区域。返回被拒绝的笔数。

---@class phos.SpritePose
---@field scale? number 等比缩放，默认 1
---@field sx? number 横向附加倍率
---@field sy? number 纵向附加倍率
---@field flip? boolean 水平镜像
---@field flip_y? boolean 垂直镜像
---@field anchor_x? integer 原尺寸帧内的横向锚点
---@field anchor_y? integer 原尺寸帧内的纵向锚点
---@field pivot_x? number 允许帧外与小数，不与 anchor_x 同时使用
---@field pivot_y? number 允许帧外与小数，不与 anchor_y 同时使用
---@field angle? number 顺时针弧度
---@field tint? phos.Color 替换 RGB，保留源透明度
---@field multiply? phos.Color 乘色
---@field opacity? number 0..1

---@class phos.BlitOptions: phos.SpritePose
---@field x? integer 源矩形左上角，默认 0
---@field y? integer
---@field w? integer 默认源宽
---@field h? integer 默认源高

---@class phos.Image
---@field width integer
---@field height integer
---@field release fun(self: phos.Image)

---@class phos.TextStyle
---@field size? integer 1..128，默认 16
---@field line_height? integer 1..256，默认字号
---@field align? "left"|"center"|"right"
---@field valign? "top"|"middle"|"bottom"|"baseline"
---@field opacity? number
---@field outline? {color:phos.Color, width?:integer, opacity?:number}
---@field shadow? {color:phos.Color, dx?:integer, dy?:integer, opacity?:number}

---@class phos.TextMetrics
---@field width integer
---@field height integer
---@field ascent integer
---@field descent integer
---@field baseline integer
---@field line_height integer
---@field lines integer
---@field ink_bounds {x:integer,y:integer,w:integer,h:integer}
---@field bounds {x:integer,y:integer,w:integer,h:integer}

---@class phos.Canvas
---@field width integer
---@field height integer
---@field release fun(self: phos.Canvas)
---@field text fun(self: phos.Canvas, x: integer, y: integer, str: string, ink: phos.Color, style?: phos.TextStyle)
---@field mouse fun(self: phos.Canvas): number, number, boolean API 14，画布坐标 x、y 和是否在内容区内
---@field clear fun(self: phos.Canvas, color?: phos.Color, opacity?: number) 重置深度，缺省清成透明
---@field get fun(self: phos.Canvas, x: integer, y: integer): phos.Color, number 颜色与不透明度
---@field plot fun(self: phos.Canvas, x: integer, y: integer, color: phos.Color, opacity?: number)
---@field rect fun(self: phos.Canvas, x: integer, y: integer, w: integer, h: integer, color: phos.Color, opacity?: number)
---@field line fun(self: phos.Canvas, x: integer, y: integer, x2: integer, y2: integer, color: phos.Color, opacity?: number)
---@field disc fun(self: phos.Canvas, x: integer, y: integer, radius: integer, color: phos.Color, opacity?: number)
---@field glow fun(self: phos.Canvas, x: integer, y: integer, radius: integer, color: phos.Color, opacity?: number)
---@field light fun(self: phos.Canvas, grid: phos.Grid, tile: integer, x: integer, y: integer, radius: integer, color: phos.Color, opacity?: number) 网格遮挡的径向光
---@field triangle fun(self: phos.Canvas, x: number, y: number, z: number, x2: number, y2: number, z2: number, x3: number, y3: number, z3: number, color: phos.Color) 屏幕位置和正的相机深度
---@field depth fun(self: phos.Canvas, x: integer, y: integer): number 相机深度，未绘制时为正无穷
---@field indexed fun(self: phos.Canvas, bytes: string, palette: table<integer,phos.Color>) 按行覆盖，未映射字节透明
---@field sprite fun(self: phos.Canvas, x: integer, y: integer, rows: string[], colors: table<string,phos.Color>)
---@field blit fun(self: phos.Canvas, source: phos.Canvas|phos.Image, x: number, y: number, options?: phos.BlitOptions)
---@field present fun(self: phos.Canvas, layer: string) 提交本帧快照到已有图层，画布保留

---@class phos.Camera
---@field x number 世界中心横坐标
---@field y number 世界中心纵坐标
---@field zoom number 正缩放倍数
---@field screen fun(self: phos.Camera, x: number, y: number): number, number
---@field world fun(self: phos.Camera, x: number, y: number): number, number

---@class phos.Mesh
---@field triangle fun(self: phos.Mesh, a: number[], b: number[], c: number[], tint: phos.Color) 双面，顶点为 {x,y,z[,u,v]}
---@field box fun(self: phos.Mesh, x: number, y: number, z: number, w: number, h: number, d: number, front: phos.Color, side?: phos.Color, top?: phos.Color) 中心坐标，全尺寸，封闭盒体

---@class phos.Pose3D
---@field yaw? number 绕 Y 轴，正向从 +Z 转向 +X
---@field pitch? number 绕 X 轴，正向低头
---@field roll? number 绕 Z 轴
---@field sx? number 正缩放，默认 1
---@field sy? number
---@field sz? number
---@field texture? phos.Canvas|phos.Image 归一化 UV，最近邻采样，透明度低于一半的像素镂空

---@class phos.Camera3D
---@field look_at fun(self: phos.Camera3D, x: number, y: number, z: number, tx: number, ty: number, tz: number) 眼睛和目标，世界 +Y 朝上
---@field fog fun(self: phos.Camera3D, color: phos.Color, start: number, finish: number) 按相机深度线性混合
---@field project fun(self: phos.Camera3D, x: number, y: number, z: number): number, number, number, boolean 屏幕 x、y、深度、是否在视锥内
---@field unproject fun(self: phos.Camera3D, x: number, y: number, depth: number): number, number, number 用相机深度还原世界坐标
---@field ray fun(self: phos.Camera3D, x: number, y: number): number, number, number 世界单位方向
---@field draw fun(self: phos.Camera3D, dst: phos.Canvas, model: phos.Mesh, x: number, y: number, z: number, pose?: phos.Pose3D)

---@class phos.Atlas
---@field release fun(self: phos.Atlas)
---@field width integer 单帧宽
---@field height integer 单帧高
---@field count integer
---@field draw fun(self: phos.Atlas, dst: phos.Canvas, frame: integer, x: number, y: number, pose?: phos.SpritePose)

---@class phos.Tilemap
---@field release fun(self: phos.Tilemap)
---@field width integer 列数
---@field height integer 行数
---@field get fun(self: phos.Tilemap, col: integer, row: integer): integer
---@field set fun(self: phos.Tilemap, col: integer, row: integer, frame: integer)
---@field draw fun(self: phos.Tilemap, dst: phos.Canvas, view_x?: integer, view_y?: integer): integer
---@field collision fun(self: phos.Tilemap, solid: integer[]): phos.Grid 网格快照

---@class phos.Keyframe
---@field frame integer 从 1 开始
---@field time number 秒
---@field event? string 离开本帧时触发

---@class phos.Animation
---@field frame integer
---@field paused boolean
---@field finished boolean
---@field update fun(self: phos.Animation, dt: number): string[]
---@field reset fun(self: phos.Animation)

---@class phos.LightStyle
---@field angle? number 弧度
---@field arc? number 光锥全角，0 表示全向
---@field opacity? number
---@field view_x? integer
---@field view_y? integer

---@class phos.Light
---@field draw fun(self: phos.Light, dst: phos.Canvas, x: integer, y: integer, color: phos.Color, style?: phos.LightStyle)

---@class phos.Burst
---@field angle? number
---@field spread? number
---@field speed? number
---@field life? number
---@field gravity? number
---@field radius? integer
---@field trail? number
---@field opacity? number
---@field end_color? phos.Color API 16
---@field end_opacity? number
---@field end_radius? integer
---@field blend? 'normal'|'add'
---@field curve? string

---@class phos.Particles
---@field count integer
---@field emit fun(self: phos.Particles, x: integer, y: integer, count: integer, color: phos.Color, burst?: phos.Burst): integer
---@field emitter fun(self: phos.Particles, x: number, y: number, rate: number, color: phos.Color, burst?: phos.Burst)
---@field stop fun(self: phos.Particles)
---@field update fun(self: phos.Particles, dt: number, x?: number, y?: number)
---@field draw fun(self: phos.Particles, dst: phos.Canvas, view_x?: integer, view_y?: integer)
---@field clear fun(self: phos.Particles)

---@class phos.gfx
phos.gfx = {}

---API 11。包内 PNG 共享只读像素，画布源实时可见。
---@param source string|phos.Canvas|phos.Image
---@param width integer
---@param height integer
---@return phos.Atlas
function phos.gfx.atlas(source, width, height) end

---@class phos.ImageGroup
---@field poll fun(self: phos.ImageGroup): boolean, integer, integer, string 就绪、解码完成数、去重总数、错误
---@field image fun(self: phos.ImageGroup, path: string): phos.Image
---@field release fun(self: phos.ImageGroup)

---API 16。每个脚本同时最多一组待完成。桌面与 Android 后台解码，Web 每次 poll 最多同步解码一张。
---@param paths string[]
---@return phos.ImageGroup
function phos.gfx.preload(paths) end

---API 15。共享只读 PNG，加载失败抛错。
---@param path string
---@return phos.Image
function phos.gfx.image(path) end

---API 15。按像素排版，边框相对绘制锚点。
---@param str string
---@param style? phos.TextStyle
---@return phos.TextMetrics
function phos.gfx.measure_text(str, style) end

---@return {pixels:integer, limit:integer, cached:integer, hits:integer, misses:integer, decodes:integer, peak_pixels:integer, pending_pixels:integer, peak_pending_pixels:integer, collections:integer, failures:integer, color_bytes:integer, depth_bytes:integer, snapshot_bytes:integer}
function phos.gfx.resources() end

---@param atlas phos.Atlas
---@param rows string[]
---@param legend table<string, integer>
---@return phos.Tilemap
function phos.gfx.tilemap(atlas, rows, legend) end

---@param keys phos.Keyframe[]
---@param loop? boolean 默认循环
---@return phos.Animation
function phos.gfx.animation(keys, loop) end

---@class phos.Animator
---@field state string
---@field frame integer
---@field finished boolean
---@field paused boolean
---@field blend number 当前状态权重 0..1
---@field play fun(self: phos.Animator, state: string, seconds?: number, curve?: string, restart?: boolean): boolean
---@field update fun(self: phos.Animator, dt: number): string[]
---@field draw fun(self: phos.Animator, atlas: phos.Atlas, dst: phos.Canvas, x: number, y: number, pose?: phos.SpritePose)

---API 16。独立复制各动画，切换时仅当前状态发出事件。
---@param states table<string,phos.Animation>
---@param initial string
---@return phos.Animator
function phos.gfx.animator(states, initial) end

---@param grid phos.Grid
---@param tile integer 每格像素
---@param radius integer
---@return phos.Light
function phos.gfx.light(grid, tile, radius) end

---创建有容量上限的粒子池。传入固定种子可复现相同的发射序列。
---@param capacity integer
---@param seed? integer
---@return phos.Particles
function phos.gfx.particles(capacity, seed) end

---API 10。独立 RGBA8 画布，主机 1.6 起最大 960 × 540。
---@param width integer
---@param height integer
---@return phos.Canvas
function phos.gfx.canvas(width, height) end

---@param path string 包内 PNG 路径
---@return phos.Canvas|nil
function phos.gfx.png(path) end

---@param width number
---@param height number
---@return phos.Camera
function phos.gfx.camera(width, height) end

---创建可复用的局部坐标模型。API 12。
---@return phos.Mesh
function phos.gfx.mesh() end

---透视相机。画布尺寸须匹配，垂直视场角用弧度。API 12。
---@param width integer
---@param height integer
---@param fov number
---@param near_z number
---@param far_z number
---@return phos.Camera3D
function phos.gfx.camera3d(width, height, fov, near_z, far_z) end

---@param time number 非负秒数
---@param fps number
---@param count integer
---@param loop? boolean 默认循环
---@return integer index 从 1 开始
---@return boolean finished
function phos.gfx.frame(time, fps, count, loop) end

---@class phos.math
phos.math = {}

---@param x number
---@param lo number
---@param hi number
---@return number
function phos.math.clamp(x, lo, hi) end

---@param a number
---@param b number
---@param t number
---@return number
function phos.math.lerp(a, b, t) end

---API 16。进度限制在 0..1。
---@param curve 'linear'|'smooth'|'in_quad'|'out_quad'|'in_out_cubic'
---@param t number
---@return number
function phos.math.ease(curve, t) end

---@param lo number
---@param hi number
---@param value number
---@return number
function phos.math.smoothstep(lo, hi, value) end

---@param x number
---@param y number
---@param u number
---@param v number
---@return number
function phos.math.distance(x, y, u, v) end

---@param x number
---@param y number
---@return number, number
function phos.math.normalize(x, y) end

---@param x number
---@param y number
---@param radians number
---@return number, number
function phos.math.rotate(x, y, radians) end

---@param x number
---@param y number
---@param z number 正深度
---@param focal number 焦距
---@param cx number
---@param cy number
---@return number, number, number
function phos.math.project(x, y, z, focal, cx, cy) end

---@class phos.Grid
---@field blocked fun(self: phos.Grid, x: integer, y: integer): boolean 越界视作墙
---@field cast fun(self: phos.Grid, x: number, y: number, dx: number, dy: number): boolean, number, integer, integer, integer, integer 命中、比例、法线、格坐标

---@class phos.collision
phos.collision = {}

---@class phos.Body
---@field w number
---@field h number
---@field x? number 中心坐标
---@field y? number
---@field angle? number 弧度
---@field vx? number
---@field vy? number
---@field mass? number 默认 1，0 固定
---@field bounce? number 0..1

---@class phos.Contact
---@field a integer
---@field b integer
---@field nx number
---@field ny number
---@field t number

---@class phos.World
---@field add fun(self: phos.World, box: phos.Body): integer
---@field remove fun(self: phos.World, id: integer): boolean
---@field body fun(self: phos.World, id: integer): phos.Body 只读快照
---@field impulse fun(self: phos.World, id: integer, x: number, y: number)
---@field rotate fun(self: phos.World, id: integer, angle: number)
---@field step fun(self: phos.World, dt: number): phos.Contact[], number 接触列表与预算耗尽时未推进的秒数

---API 16。旋转矩形，步内按固定朝向连续检测平移。
---@param options? {gravity?: number, cell?: number}
---@return phos.World
function phos.collision.world(options) end

---@param rows string[] 等宽 ASCII 行
---@param solid? string 墙字符，默认 #
---@return phos.Grid
function phos.collision.grid(rows, solid) end

---@param x number
---@param y number
---@param w number
---@param h number
---@param x2 number
---@param y2 number
---@param w2 number
---@param h2 number
---@return boolean
function phos.collision.boxes(x, y, w, h, x2, y2, w2, h2) end

---@param x number
---@param y number
---@param r number
---@param x2 number
---@param y2 number
---@param r2 number
---@return boolean
function phos.collision.circles(x, y, r, x2, y2, r2) end

---@param x number
---@param y number
---@param dx number
---@param dy number
---@param left number
---@param top number
---@param width number
---@param height number
---@return boolean hit
---@return number t
---@return integer nx
---@return integer ny
function phos.collision.segment_box(x, y, dx, dy, left, top, width, height) end

---位掩码 → 象限字形（1 左上 / 2 右上 / 4 左下 / 8 右下，0 = 空格、15 = 整格）。
---给"已经算好四个子位"的绘制用（地形、地图）：`put` 一次画完一格，比逐子位 plot 省。
---**位序与字形表只有引擎这一份** —— 卡带自己抄一张，迟早把左上与右上写反
---@param bits integer 0~15
---@return string
function phos.screen.quadrant(bits) end

---子格坐标 → **格坐标 + 子位**（位 1/2/4/8）。一格 = 2x2 子格，
---这一步换算是引擎契约：相机、降水、光柱都用它，各处自己写 `floor(u/2)`
---会让同一屏长出两套网格，差半格就是"看着陷进墙里"
---@param x integer 子格坐标
---@param y integer
---@return integer gx, integer gy, integer bit
function phos.screen.cell_of(x, y) end

---侧栏面板（需在 manifest 声明 sidebar）
---@class phos.panel
phos.panel = {}

---返回面板宽度与屏幕高度；宽度为 0 表示本卡带无侧栏
---@return integer w, integer h
function phos.panel.size() end

---运行时改面板宽度（0 = 收起面板，上限 kPanelMaxW=32）；返回钳制后的实际宽度。
---分隔线与面板局部坐标会立即跟着变（主机只认这一个宽度值）
---@param w integer
---@return integer
function phos.panel.resize(w) end

---一次写多行（每行一条字符串）：面板里的地图/表格搬运用。与 screen.blit 同组：
---**恒写底色**（省略 = 黑），不能靠省略 bg 来透出底图
---@param x integer
---@param y integer
---@param rows string[]
---@param fg phos.Color|nil
---@param bg phos.Color|nil
function phos.panel.blit(x, y, rows, fg, bg) end

---在同一格追加一笔（叠加）；返回 false = 越界或这一格已叠满（3 笔）
---@param x integer 面板局部坐标
---@param y integer
---@param ch string|integer 字符（也可给**码点**整数）
---@param fg phos.Color|nil
---@return boolean ok
function phos.panel.blend(x, y, ch, fg) end

---只写底色：字形与已叠的笔迹都不动
---@param x integer 面板局部坐标
---@param y integer
---@param bg phos.Color|nil 省略 = 黑
function phos.panel.back(x, y, bg) end

---整块只写底色
---@param x integer
---@param y integer
---@param w integer
---@param h integer
---@param bg phos.Color|nil
function phos.panel.back_rect(x, y, w, h, bg) end

---子格落笔（(x, y) 是子格坐标：一格 = 2x2 子位）
---@param x integer
---@param y integer
---@param fg phos.Color|nil
function phos.panel.plot(x, y, fg) end

---写一个字符（越界裁到面板内；省略 bg = 保留该格原有背景）
---@param x integer 面板局部坐标
---@param y integer
---@param ch string|integer 字符（也可给**码点**整数）
---@param fg phos.Color|nil
---@param bg phos.Color|nil
---@param scale integer|nil 字号倍数：>=2 时是大字号（占 scale 列 x scale 行），上限 3；省略=1
function phos.panel.put(x, y, ch, fg, bg, scale) end

---写一行文本（超出面板宽度的部分按显示宽度截断；省略 bg = 保留该格原有背景）
---@param x integer
---@param y integer
---@param text string
---@param fg phos.Color|nil
---@param bg phos.Color|nil
---@param scale integer|nil 字号倍数（>=2 时每个字占 scale 列 x scale 行，逐字前进）
function phos.panel.print(x, y, text, fg, bg, scale) end

---填充矩形（省略 bg = 卡带面板色）
---@param x integer
---@param y integer
---@param w integer
---@param h integer
---@param ch string|integer 字符（也可给**码点**整数）
---@param fg phos.Color|nil
---@param bg phos.Color|nil
function phos.panel.fill(x, y, w, h, ch, fg, bg) end

---只清空面板区（省略 bg = 卡带面板色）
---@param fg phos.Color|nil
---@param bg phos.Color|nil
function phos.panel.clear(fg, bg) end

---组件层：边框/浮窗/菜单/进度条/正文/精灵/导航/线·框·圆（与系统界面同一套原语）
---@class phos.ui
phos.ui = {}

---@class phos.PixelEvent
---@field id? string
---@field kind "activate"|"change"|"cancel"
---@field value? number|string|boolean

---@class phos.PixelNode
---@field nav? table<string,string> 移动焦点时指定 left/right/up/down 对应的目标 id
---@field id? string 交互节点必须唯一
---@field kind? "stack"|"panel"|"column"|"row"|"grid"|"scroll"|"text"|"image"|"badge"|"button"|"slider"|"progress"|"switch"|"check"|"choice"|"field"|"rule"|"custom"
---@field children? phos.PixelNode[]
---@field x? number
---@field y? number
---@field w? number|string 像素或百分比
---@field h? number|string
---@field anchorX? number
---@field anchorY? number
---@field grow? number
---@field gap? integer
---@field padding? integer
---@field padX? integer
---@field padY? integer
---@field columns? integer
---@field align? "start"|"center"|"end"
---@field alignSelf? "start"|"center"|"end"
---@field justify? "start"|"center"|"end"|"between"
---@field class? string
---@field clip? boolean
---@field modal? boolean
---@field block? boolean
---@field hidden? boolean
---@field disabled? boolean
---@field focusable? boolean
---@field bg? phos.Color
---@field fg? phos.Color
---@field gradient? phos.Color
---@field border? phos.Color
---@field stroke? integer
---@field accent? phos.Color
---@field hover? phos.Color
---@field pressed? phos.Color
---@field focus? phos.Color
---@field radius? integer
---@field opacity? number
---@field shadow? table
---@field primary? boolean
---@field text? string
---@field textAlign? "left"|"center"|"right"
---@field size? integer
---@field inset? integer
---@field lineHeight? integer
---@field overflow? "visible"|"ellipsis"
---@field outline? table
---@field textShadow? table
---@field placeholder? string
---@field limit? integer
---@field buffer? phos.TextField
---@field image? phos.Image|phos.Canvas
---@field slice? integer 九宫格边距
---@field fit? "contain"|"stretch"
---@field tint? phos.Color
---@field angle? number
---@field value? number|string|boolean
---@field min? number
---@field max? number
---@field step? number
---@field offset? number
---@field speed? number
---@field thickness? integer
---@field items? string[]
---@field paint? fun(canvas:phos.Canvas,x:integer,y:integer,w:integer,h:integer,state:table)

---@class phos.PixelView
---@field screen? string 控制通道中的界面名，默认 pixel
---@field agent? boolean 默认接入原生输入视图。自定义输入可设 true 接入，设 false 退出
---@field canvas phos.Canvas
---@field theme table
---@field set fun(self:phos.PixelView,root:phos.PixelNode):phos.PixelView
---@field update fun(self:phos.PixelView,dt:number,input?:table):phos.PixelEvent[]
---@field draw fun(self:phos.PixelView,layer?:string):phos.Canvas
---@field find fun(self:phos.PixelView,id:string):phos.PixelNode|nil
---@field focus fun(self:phos.PixelView,id?:string):string|nil
---@field rect fun(self:phos.PixelView,id:string):integer,integer,integer,integer
---@field animate fun(self:phos.PixelView,id:string,key:string,target:number,duration:number)
---@field release fun(self:phos.PixelView)

---API 18。每个界面创建一次，update 负责交互，draw 绘制并可提交到图层。
---@param width integer
---@param height integer
---@param theme? table
---@return phos.PixelView
function phos.ui.canvas(width, height, theme) end

---瞬时提示：内容区底边居中浮一条消息，几秒后自动消失。
---不接管输入、不冻结世界；连续调用时只显示最新几条。
---@param text string
---@param seconds? number 显示时长（缺省 1.6）
function phos.ui.toast(text, seconds) end

---带标题的边框（标题嵌在上边框；空标题为普通边框）
---@param x integer
---@param y integer
---@param w integer
---@param h integer
---@param title string|nil
function phos.ui.frame(x, y, w, h, title) end

---居中浮窗；返回布局表，内容由卡带自己画
---@param w integer
---@param h integer
---@param title string|nil
---@return table {x=integer, y=integer, w=integer, h=integer}
function phos.ui.modal(w, h, title) end

---分隔线
---@param x integer
---@param y integer
---@param w integer
function phos.ui.divider(x, y, w) end

---垂直列表菜单（'>' 光标 + 高亮；h 省略时为条目数）
---@param x integer
---@param y integer
---@param w integer
---@param items string[]
---@param selected integer 0-based
---@param h integer|nil
function phos.ui.menu(x, y, w, items, selected, h) end

---百分比进度条
---@param x integer
---@param y integer
---@param w integer
---@param ratio number 0~1
function phos.ui.bar(x, y, w, ratio) end

---自动折行正文
---@param x integer
---@param y integer
---@param w integer
---@param body string
---@param max_lines integer|nil
function phos.ui.text(x, y, w, body, max_lines) end

---居中的单行文本
---@param y integer
---@param text string
function phos.ui.center_text(y, text) end

---直线：Bresenham 光栅化（陡线 / 平线 / 反向都正确），同一格只写一次；屏幕外部分静默裁剪。
---@param x1 integer
---@param y1 integer
---@param x2 integer
---@param y2 integer
---@param ch string|integer|nil 字符（缺省 '-'）
---@param fg phos.Color|nil 缺省 = 激活色板的 white
---@param bg phos.Color|nil 缺省 = 保留该格原有底色（不铺底）
function phos.ui.line(x1, y1, x2, y2, ch, fg, bg) end

---空心矩形：1 格边线；w / h < 2 时退化为单行 / 单列 / 单格。
---@param x integer
---@param y integer
---@param w integer
---@param h integer
---@param ch string|integer|nil 字符（缺省 '-'）
---@param fg phos.Color|nil 缺省 = 激活色板的 white
---@param bg phos.Color|nil 缺省 = 保留该格原有底色
function phos.ui.outline(x, y, w, h, ch, fg, bg) end

---空心圆：midpoint 算法、八向对称；r <= 0 时只在 (cx, cy) 画一格。
---只光栅化屏幕内可能出现的弧段，半径再大也是有限循环。
---@param cx integer
---@param cy integer
---@param r integer
---@param ch string|integer|nil 字符（缺省 'o'）
---@param fg phos.Color|nil 缺省 = 激活色板的 white
---@param bg phos.Color|nil 缺省 = 保留该格原有底色
function phos.ui.circle(cx, cy, r, ch, fg, bg) end

---像素精灵：rows 为字符画，colors 为 字符→颜色 映射（'.' 与空格透明）
---颜色键按 UTF-8 首码点读取：["#"] 与 ["中"]/["→"] 等均可；旧单字节键不变
---@param x integer
---@param y integer
---@param rows string[]
---@param colors table<string, phos.Color|integer[]>
---@param step integer|nil 降采样步长（1 = 逐字符，2 = 每 2 行/列取一格、成品半尺寸；< 1 钳到 1；不是放大倍数）
---@param brightness number|nil 亮度 0..1（缺省 1；非有限按 1，越界钳制）：只缩放前景色/填充色
---@param solid boolean|nil true = 每个非空字符用映射色填格底/前景（不画字形、覆盖原底色）；缺省 false
function phos.ui.sprite(x, y, rows, colors, step, brightness, solid) end

---列表导航：返回新下标（0-based）与动作
---@param count integer
---@param current integer
---@return integer index, string action "none"|"confirm"|"cancel"
function phos.ui.nav(count, current) end

---@alias phos.Align "start"|"center"|"end"|"stretch"
---@alias phos.Insets integer|{x:integer,y:integer}|{l:integer,t:integer,r:integer,b:integer}

---@class phos.Element
---@field kind? "column"|"row"|"box"|"text"|"divider"|"spacer"|"list"|"stat"|"option"|"checkbox"|"field"|"bar"|"button"|"hint"|"table"|"grid"|"scroll"
---@field children? phos.Element[]
---@field bindings? string[][] hint 的虚拟键与说明对，优先于 items（API 10）
---@field items? string[]
---@field columns? string[]
---@field rows? string[][]
---@field widths? integer[]
---@field col_align? phos.Align[]
---@field disabled? integer[]|boolean[]
---@field border? "none"|"single"|"double"|"line"|"rounded"|"heavy"|"corners"
---@field border_color? phos.Color|string|integer[] API 17，覆盖边框颜色
---@field title_color? phos.Color|string|integer[] API 17，标题缺省沿用边框色
---@field title_align? "start"|"center"|"end" API 17
---@field overflow? "ellipsis"|"clip"|"wrap"
---@field filter? "printable"|"ascii"|"digits"|"hex"|"letters"|"any"
---@field ratio? number
---@field width? integer
---@field height? integer
---@field min_w? integer
---@field min_h? integer
---@field max_w? integer
---@field max_h? integer
---@field grow? integer
---@field gap? integer
---@field cols? integer
---@field scroll? integer
---@field scroll_x? integer
---@field scale? integer
---@field lines? integer
---@field indent? integer
---@field text_gap? integer
---@field label_w? integer
---@field max_chars? integer
---@field x? integer
---@field y? integer
---@field scrollbar? boolean
---@field opaque? boolean
---@field dim? boolean
---@field accent? boolean
---@field danger? boolean
---@field enabled? boolean
---@field checked? boolean
---@field absolute? boolean
---@field id? string
---@field title? string
---@field text? string
---@field value? string
---@field align_h? phos.Align
---@field align_v? phos.Align
---@field padding? phos.Insets
---@field margin? phos.Insets
---@field bg? phos.Color|string|integer[]
---@field fg? phos.Color|string|integer[]

---@class phos.UITheme
---@field surface? phos.Color|string|integer[]
---@field text? phos.Color|string|integer[]
---@field text_dim? phos.Color|string|integer[]
---@field accent? phos.Color|string|integer[]
---@field border? phos.Color|string|integer[]
---@field border_focus? phos.Color|string|integer[]
---@field selection_bg? phos.Color|string|integer[]
---@field selection_fg? phos.Color|string|integer[]
---@field highlight_row? boolean
---@field danger? phos.Color|string|integer[]
---@field disabled? phos.Color|string|integer[]

---@class phos.UIScreen: phos.Element
---@field theme? phos.UITheme API 17，仅影响本次 render
---@field surface? "content"|"panel"|"playfield"
---@field rect? {x:integer,y:integer,w:integer,h:integer}
---@field screen? string 状态命名空间
---@field input? boolean 同一帧只有一个界面应消费输入
---@field [integer] phos.Element

---@class phos.UIEvent
---@field kind "activated"|"changed"|"submitted"|"cancelled"
---@field id string
---@field index? integer 从 1 开始
---@field delta? integer
---@field confirm? boolean
---@field checked? boolean
---@field text? string

---在 draw() 提交元素树，下一帧 update() 消费事件。
---@param spec phos.UIScreen
---@return phos.UIEvent[] events
function phos.ui.render(spec) end

---当前焦点控件的 id（agent/自测读界面状态用；无控件时为空串）
---@return string
function phos.ui.focus() end

---读取 checkbox 的勾选态。screen 缺省 = 最近一次负责输入的界面（phos.ui.render 的 screen 字段）
---@param id string
---@param screen string|nil
---@return boolean
function phos.ui.checked(id, screen) end

---设置 checkbox 的勾选态（宿主自己持有真值时用）
---@param id string
---@param value boolean
---@param screen string|nil
function phos.ui.set_checked(id, value, screen) end

---文本域当前内容。screen 缺省 = 最近一次负责输入的界面
---@param id string
---@param screen string|nil
---@return string
function phos.ui.field_text(id, screen) end

---清空界面状态（换屏/换场景时调用，避免旧焦点与滚动串到新界面）
function phos.ui.reset() end

---场景栈：卡带自己的"界面/模态层"。引擎按固定顺序推进（栈顶先 update）、绘制（底→顶），
---栈上有 pause_world 时跳过卡带 update（世界冻结），有 audio_pause 时暂停音频（出栈恢复）。
---输入仍由卡带解释：draw 里通常调用 phos.ui.render，update 里消费事件/按键。
---@class phos.scene
phos.scene = {}

---压入一层场景。spec 字段：id（缺省 "scene"）/ modal / pause_world / audio_pause，
---以及 update(dt) / draw() / on_enter() / on_exit(result) 四个可选函数。
---场景回调内的 push、pop、clear 按顺序延后应用，返回成功只表示入队。每条回调链最多排入 64 项。
---@param spec table
---@return boolean ok, string|nil err 栈满或 on_enter 报错时返回 false
function phos.scene.push(spec) end

---弹出栈顶并执行 on_exit(result)；result 可省略。
---@param result any|nil
---@return boolean ok, string|nil err
function phos.scene.pop(result) end

---清空整栈（不执行退出回调；换场景/重开一局时用）
function phos.scene.clear() end

---栈顶场景 id；空栈返回 nil
---@return string|nil
function phos.scene.top() end

---栈深
---@return integer
function phos.scene.depth() end

---栈上是否有场景要求冻结世界
---@return boolean
function phos.scene.pause_world() end

---栈上是否有场景要求暂停音频
---@return boolean
function phos.scene.audio_pause() end

---栈顶场景是否声明 modal（下层不应再响应输入）
---@return boolean
function phos.scene.modal() end

---音频：合成音 / 音符 / 打击乐 / 音序器音乐 / 采样
---@class phos.audio
phos.audio = {}

---@return boolean
function phos.audio.available() end

---本次会话的主音量。省略参数读取当前值，卸载后恢复宿主设置。
---@param v number|nil 0~1
---@return number
function phos.audio.volume(v) end

---本次会话的音乐音量
---@param v number|nil 0~1
---@return number
function phos.audio.music_volume(v) end

---本次会话的音效音量
---@param v number|nil 0~1
---@return number
function phos.audio.sfx_volume(v) end

---单独控制本次会话的主机事件音量。
---@param v number|nil 0..1，省略时读取当前值
---@return number 当前 UI 音量
function phos.audio.ui_volume(v) end

---临时压低音乐，音效不受影响。
---@param level number 目标倍率 0..1（0 = 静音，1 = 恢复）
---@param seconds number 保持秒数（<=0 取消，最多 3600 秒）
function phos.audio.duck(level, seconds) end

---传 false 只解除脚本请求的暂停。场景和暂停菜单独立生效，省略参数查询。
---@param pause boolean|nil
---@return boolean
function phos.audio.paused(pause) end

---@class phos.audio.Tone
---@field wave string|nil "sine"|"square"|"triangle"|"saw"|"noise"
---@field freq number|nil 起始频率 Hz
---@field sweep number|nil 扫频终点 Hz
---@field pan number|nil 左右声像 -1..1（API 10）
---@field dur number|nil 总时长（秒）
---@field volume number|nil 0~1
---@field attack number|nil
---@field release number|nil
---@field priority integer|nil 池满时的抢占权重：0=氛围（默认）、10=普通音效、20=关键反馈；越大越优先；音乐声部不被抢占

---合成音
---@param freq number Hz
---@param dur number 秒
---@param opts phos.audio.Tone|nil
function phos.audio.beep(freq, dur, opts) end

---单音（音名：C4 / F#3 / Bb2）
---@param note string
---@param opts phos.audio.Tone|nil
function phos.audio.note(note, opts) end

---打击乐
---@param token string "K" 底鼓 | "S" 军鼓 | "H" 踩镲
function phos.audio.perc(token) end

---音序器音乐：单乐段（tracks）或曲式（patterns + order）
---@param tune table
function phos.audio.music(tune) end

---停止音乐播放。
function phos.audio.stop_music() end

---一次读取当前音乐状态。
---@return table { playing:boolean, section:string, section_index:number, section_count:number, loop:boolean }
function phos.audio.music_state() end

---停止全部声音。
function phos.audio.stop_all() end

---加载卡带包内音频文件（wav/mp3/flac），返回句柄（0 = 失败）
---@param path string 例如 "assets/hit.wav"
---@return integer
function phos.audio.sample(path) end

---@param handle integer
---@param opts table|nil { volume = number, loop = boolean, priority = integer, pan = number, pitch = number }
function phos.audio.play_sample(handle, opts) end

---@param handle integer
function phos.audio.stop_sample(handle) end

---输入：虚拟手柄抽象
---@class phos.input
phos.input = {}

---API 13。内容区左上为原点，以格为单位。捕获时使用窗口相对位移 dx/dy。按键 mouse1~5。
---@return {x:number,y:number,dx:number,dy:number,wheel:number,inside:boolean,focused:boolean,captured:boolean}
function phos.input.mouse() end

---请求相对移动，暂停或进入菜单时关闭。失焦和系统界面临时释放。
---@param on boolean
function phos.input.capture_mouse(on) end

---@param key string "left"|"right"|"up"|"down"|"a"|"b"|"x"|"y"|"start"|"select"|"space"|"comma"|"period"|"backspace"
---@return boolean
function phos.input.down(key) end

---本逻辑帧刚按下
---@param key string
---@return boolean
function phos.input.pressed(key) end

---本逻辑帧刚松开
---@param key string
---@return boolean
function phos.input.released(key) end

---该按键在键盘上的**主键名**（"A"/"B"/"X"/"Y"/"ENTER"/"SHIFT"/"LEFT"…）
---用它写操作提示，提示才与实际能按的键一致（主机没有手柄）：
---  panel.print(1, 3, phos.input.key_name("a") .. " JUMP")
---@param key string
---@return string
function phos.input.key_name(key) end

---该键已按住的秒数（松开或没按过 = 0）。按逻辑帧累计，重复按下不会重新计时。
---"按住越走越快"这类手感用它，不必自己攒计时
---@param key string
---@return number
function phos.input.duration(key) end

---本帧新按下的键（任意一个），返回虚拟键名或 nil。
---给"让玩家按一个键来完成绑定"用：拿到键名可以存进 phos.save，
---再用 phos.input.key_name() 显示成键盘上真实的键。
---主机保留键（Esc / F2）不在其中——它们永远属于主机。
---@return string|nil
function phos.input.any_pressed() end

---主机见过的所有键名（内置十颗在最前）。写"按任意键改绑定"这类界面时遍历它
---@return string[]
function phos.input.keys() end

---注册 / 替换一个输入动作：把动作名绑定到一组虚拟键（字符串或字符串数组）。
---省略 keys = 只查询，返回当前键列表；未注册的动作默认映射同名虚拟键
---（action_down("left") == down("left")）。非法 name / keys 返回 nil 并写 warning。
---动作表按卡带生命周期存在：插拔 / 重载即清空，不写盘、不跨卡带。
---@param name string
---@param keys string|string[]|nil
---@return string[]|nil
function phos.input.action(name, keys) end

---动作是否按住：任一绑定键按住即真；未注册的动作 = 同名虚拟键
---@param name string
---@return boolean
function phos.input.action_down(name) end

---动作在本逻辑帧是否刚按下：任一绑定键的按下沿即真
---@param name string
---@return boolean
function phos.input.action_pressed(name) end

---动作在本逻辑帧是否刚松开：任一绑定键的松开沿即真
---@param name string
---@return boolean
function phos.input.action_released(name) end

---本帧输入的文本（UTF-8，无输入时为空串）
---语义是"本帧"：每帧清空，所以在 update 里读到的就是这一帧新敲的字符。
---可含中文等多字节字符；退格以 '\b'（U+0008）送达，需自行处理。
---  local s = phos.input.text()
---  while #s > 0 do                      -- 按码点切，不能按字节切
---    local ch = utf8.char(utf8.codepoint(s))
---    s = s:sub(#ch + 1)
---    if ch == "\b" then name = name:sub(1, -2) else name = name .. ch end
---  end
---@return string
function phos.input.text() end

---创建一个**文本输入框缓冲**：过滤、按码点退格、限长都在主机侧完成
---（与主机界面的磁带码输入是同一套实现），卡带只管每帧 feed() 一次、然后读 value。
---用于命名 / 密码 / 输入磁带码等长按输入场景，比自己拼字符串稳。
---@param cfg table|nil filter = "any"|"printable"|"ascii"|"digits"|"hex"|"letters"|function(cp)->bool；max = 码点数上限（0=不限）；ime = true 才收中文（默认关；仅 Windows）
---@return phos.TextField
function phos.input.field(cfg) end

---文本输入框（由 phos.input.field 创建）。usertype：注解不配 `= {}`，
---与 phos.Color / phos.audio.Tone 同一套写法（--check-api 因此不校验其成员）。
---@class phos.TextField
---@field value string 当前文本（UTF-8，永远是完整的码点序列）
---@field count integer 已录入的**码点**数（中文与半角同样算 1）
---@field feed fun(self: phos.TextField) 消费"本帧"输入（每帧一次；同一帧重复调用幂等）
---@field clear fun(self: phos.TextField) 清空缓冲

---可选图层：世界照旧写底层（phos.screen），这里只声明"叠在它上面的缓冲"。
---不调用 create 的卡带完全不受影响 —— 主机连一次合成都不会做，
---既有实现也不需要改写成"分层"的写法
---@class phos.layer
phos.layer = {}

---建层（重名幂等：同名再取一次还是那层）。z 越大越靠上；层数有上限（6），超出报错
---@param name string 层名（只在本卡带内有意义）
---@param opts table|nil { z = integer }（缺省 0；z 越大越靠上）
---@return phos.Layer
function phos.layer.create(name, opts) end

---层序（z 升序，同 z 保持注册先后）→ 名字数组
---@return string[]
function phos.layer.order() end

---注销一层。之后写到它的绘制区域会回落到内容区，并留一次日志
---@param name string
---@return boolean
function phos.layer.remove(name) end

---图层句柄（由 phos.layer.create 返回）。usertype：注解不配 `= {}`，
---与 phos.TextField 同一套写法（--check-api 因此不校验其成员）
---@class phos.Layer
---@field name string 层名
---@field visible boolean 整层显隐（不可见的层在合成时跳过）
---@field z integer 层序（越大越靠上）
---@field clear fun(self: phos.Layer) 整层清成透明：上层每帧"从空开始"的写法

---创建一个**绘制区域**：带裁剪的矩形，坐标一律相对区域左上角，越界不画。
---两种用法同源：
---  * **非浮动分区**：侧栏某块放小地图、游戏区某块放状态条
---  * **浮动窗口**：卡带自己的设置/暂停/背包面板
---本机每帧清屏、卡带每帧重画，所以**层级就是调用顺序**：先画底图、再画窗口；
---窗口关闭时不再画它，底图自然就在。
---构造时会与表层可用范围求交，所以 x/y/w/h 字段给的就是实际可画范围。
---  local map = phos.ui.region(0, 0, 20, 10, { surface = "panel" })
---  local win = phos.ui.region(20, 5, 40, 12)   -- 画面中间
---@param x integer
---@param y integer
---@param w integer
---@param h integer
---@param opts table|nil surface = "screen"（默认，内容区）| "panel"（侧栏面板）；layer = 层名（锚定到该图层，坐标原点仍是内容区左上角）
---@return phos.Region
function phos.ui.region(x, y, w, h, opts) end

---@class phos.Region
---@field x integer 实际左上角 x（已与表层求交）
---@field y integer 实际左上角 y
---@field w integer 实际宽度
---@field h integer 实际高度
---@field surface string 锚定面："screen"（内容区）/ "panel"（侧栏）/ 层名
---@field clear fun(self: phos.Region, fg: phos.Color|nil, bg: phos.Color|nil) 省略 bg = 保留该格原有背景
---@field put fun(self: phos.Region, x: integer, y: integer, ch: any, fg: phos.Color|nil, bg: phos.Color|nil, scale: integer|nil) 省略 bg = 保留该格原有背景；scale>=2 = 大字号
---@field print fun(self: phos.Region, x: integer, y: integer, text: string, fg: phos.Color|nil, bg: phos.Color|nil, scale: integer|nil) 省略 bg = 保留该格原有背景；scale>=2 = 大字号
---@field fill fun(self: phos.Region, x: integer, y: integer, w: integer, h: integer, ch: any, fg: phos.Color|nil, bg: phos.Color|nil) 省略 bg = 保留该格原有背景
---@field blit fun(self: phos.Region, x: integer, y: integer, rows: string[], fg: phos.Color|nil, bg: phos.Color|nil) 一次写多行；省略 bg = 保留该格原有背景
---@field blend fun(self: phos.Region, x: integer, y: integer, ch: any, fg: phos.Color|nil) 同一格追加一笔（叠加）；返回是否画上
---@field back fun(self: phos.Region, x: integer, y: integer, bg: phos.Color|nil) 只写底色：字形与已叠的笔迹都不动
---@field back_rect fun(self: phos.Region, x: integer, y: integer, w: integer, h: integer, bg: phos.Color|nil) 整块只写底色
---@field plot fun(self: phos.Region, x: integer, y: integer, fg: phos.Color|nil) 子格落笔（坐标是子格：一格 = 2x2）
---@field frame fun(self: phos.Region, title: string|nil)
---@field divider fun(self: phos.Region, y: integer)
---@field bar fun(self: phos.Region, x: integer, y: integer, w: integer, ratio: number)
---@field menu fun(self: phos.Region, x: integer, y: integer, w: integer, items: string[], selected: integer, h: integer|nil)
---@field body fun(self: phos.Region, x: integer, y: integer, w: integer, text: string, max_lines: integer|nil)
---@field sprite fun(self: phos.Region, x: integer, y: integer, rows: string[], colors: table, step: integer|nil, brightness: number|nil, solid: boolean|nil) 降采样步长 / 亮度 0..1 / solid 实心色块
---@field line fun(self: phos.Region, x1: integer, y1: integer, x2: integer, y2: integer, ch: string|integer|nil, fg: phos.Color|nil, bg: phos.Color|nil) 直线；坐标相对区域，自动裁在区域内
---@field outline fun(self: phos.Region, x: integer, y: integer, w: integer, h: integer, ch: string|integer|nil, fg: phos.Color|nil, bg: phos.Color|nil) 空心矩形；自动裁在区域内
---@field circle fun(self: phos.Region, cx: integer, cy: integer, r: integer, ch: string|integer|nil, fg: phos.Color|nil, bg: phos.Color|nil) 空心圆；自动裁在区域内

---文本度量：全角字符（CJK 等）占两格，排版请用它而不是 #str（那是字节数）
---@class phos.text
phos.text = {}

---字符串的显示宽度（列数；全角字符算 2，控制字符算 0）
---@param text string
---@return integer
function phos.text.width(text) end

---字形在**格内**的墨迹框（像素，相对格左缘）。字体是比例字体，墨迹通常比一整格窄 ——
---要"底板/装饰贴住字身"就得按它算，而不是按整格猜。
---拿不到字体度量时（无头运行、字体未就绪）返回整格宽并置 approx = true
---@param ch string
---@return integer xoff, integer width, boolean approx
function phos.text.ink_box(ch) end

---按显示宽度截断，绝不切出半个全角字符
---@param text string
---@param columns integer
---@return string
function phos.text.truncate(text, columns) end

---定宽裁剪：超宽时截断并补省略号（"…"），没超就原样返回。
---侧栏、状态条这类**位置固定**的文案都用它——主机在右侧是硬切，
---会留下"[↑/A] 跳：按住更"这种半句话，玩家只能猜
---@param text string
---@param columns integer
---@return string
function phos.text.fit(text, columns) end

---按显示宽度**右补空格**（不足才补，超了原样返回）。定宽排版的对齐用它，
---不要用 string.format 的 %-Ns：那个按字节数补，"队友交给 AI" 这类中英混排会整列歪
---@param text string
---@param columns integer
---@return string
function phos.text.pad(text, columns) end

---按显示宽度**左补空格**（数字/取值右对齐时用）
---@param text string
---@param columns integer
---@return string
function phos.text.pad_left(text, columns) end

---数值展示：千分位（31200 → "31,200"）
---@param value number|integer
---@return string
function phos.text.score(value) end

---计时：754 → "12:34"；3661 → "1:01:01"；负数按 0
---@param seconds number|integer
---@return string
function phos.text.clock(seconds) end

---百分比：0.4567 → "45.7%"；digits 0..2（缺省 1）
---@param ratio number
---@param digits integer|nil
---@return string
function phos.text.percent(ratio, digits) end

---多语言取值：文案属于卡带内容（主机不替卡带翻译），这里只提供"取当前语言那一条"
---的机制。缺项一律回落中文，卡带不必为漏翻写防御代码。
---@class phos.lang
phos.lang = {}

---从 `{ zh = "普通炮弹", en = "SHELL" }` 里取当前语言那一条；缺项回落中文
---@param fields table zh / en 两条
---@return string
function phos.lang.pick(fields) end

---从 `{ zh = {…}, en = {…} }` 里取当前语言的**那张表**（返回引用，不拷贝）。
---用法：`local Text = { zh = {...}, en = {...} }`，每帧 `local t = phos.lang.dict(Text)` ——
---每帧取一次就能跟着设置里的语言切换即时变，不必自己缓存
---@param fields table zh / en 两张表
---@return table
function phos.lang.dict(fields) end

---共享词表：score/best/level/lives/paused/resume/... 取当前语言那一列。
---每帧重取会新建表；建议 init 取一次、语言切换后按需重取。
---@return table<string, string>
function phos.lang.shared() end

---包内资源读取（路径相对包根；覆盖层 Mod 生效时读到替换后的内容）
---@class phos.assets
phos.assets = {}

---读取文本资源全文；不存在返回 nil
---@param path string 例如 "assets/map.txt"
---@return string|nil
function phos.assets.text(path) end

---按行读取（1 基数组；保留空行与行首空格）；不存在返回 nil
---@param path string
---@return string[]|nil
function phos.assets.rows(path) end

---@param path string
---@return boolean
function phos.assets.exists(path) end

---@param path string
---@return integer 字节数（不存在返回 0）
function phos.assets.size(path) end

---列出包内文件（可按前缀过滤，如 "assets/"）
---@param prefix string|nil
---@return string[]
function phos.assets.list(prefix) end

---存档（需 manifest 声明 save = true）
---@class phos.save
phos.save = {}

---@return boolean
function phos.save.available() end

---API 14。当前槽位的可写状态和容量，不能预测磁盘写入是否成功。
---@return {available:boolean,writable:boolean,entries:integer,limit:integer,value_limit:integer}
function phos.save.status() end

---API 14。按实际写入规则测量单值，不写盘。共享子表按展开后的总长度计费。
---@param value any
---@return integer bytes 无法序列化时为 -1
---@return integer limit 单值字节上限
function phos.save.measure(value) end

---@param key string UTF-8，长度 ≤64 字节
---@param value string|number|boolean|table 文本和嵌套键须为 UTF-8。文本或结构化值 ≤4096 字节
---@return boolean
function phos.save.write(key, value) end

---同一槽内批量写入，任一项非法或落盘失败均保留原存档。
---@param changes table<string, string|number|boolean|table>
---@return boolean
function phos.save.write_many(changes) end

---@param key string
---@return string|number|boolean|table|nil 写入时的类型
function phos.save.read(key) end

---API 18。一次提交删除多个键，重复键、空列表、冲突或写入失败时返回 false。
---@param keys string[] 连续数组
---@return boolean
function phos.save.erase_many(keys) end

---删除键。键不存在时仍检查当前槽的快照。
---@param key string
---@return boolean 是否写入成功
function phos.save.erase(key) end

---切换存档槽（0 = 默认档，1..9 = 独立槽位）。切换后 read/write/erase 作用于该槽；
---同一卡带可以有多份进度。返回是否成功打开（未声明 save / 槽位越界时 false）。
---@param slot integer
---@return boolean
function phos.save.slot(slot) end

---当前存档槽（0 = 默认）
---@return integer
function phos.save.slot_index() end

---导出为可复制的磁带码文本
---@return string
function phos.save.export() end

---从磁带码恢复（整份替换现有存档）；码非法时不做改动并返回 false
---@param code string
---@return boolean
function phos.save.import(code) end

---系统信息与工具
---@class phos.sys
phos.sys = {}

---卡带运行秒数
---@return number
function phos.sys.time() end

---Shell 窗口模式返回画面帧率。无头 Shell 与独立 Runtime 返回逻辑帧率 60。
---@return integer
function phos.sys.fps() end

---宿主逻辑帧号。Shell 换卡不归零，独立 Runtime 加载时归零。局内计时请在 update 推进。
---@return integer
function phos.sys.frame() end

---确定性随机整数 [lo, hi]
---@param lo integer
---@param hi integer
---@return integer
function phos.sys.random(lo, hi) end

---重设随机种子
---@param seed integer
function phos.sys.seed(seed) end

---写主机日志（开发期利器）
---@param message string
function phos.sys.log(message) end

---主机版本（唯一权威，形如 x.y.z）
---@return string
function phos.sys.version() end

---产品名（"PHOSPHOR"）
---@return string
function phos.sys.product() end

---当前界面语言（"zh" 或 "en"）。卡带文案属于卡带自己，按它选一套文案即可；
---每帧读取可让文案跟着设置里的切换即时变化
---@return string
function phos.sys.language() end

---卡带接管 Esc：true 时主机不再把 Esc 当"暂停/返回"，而是把它当**普通键**交给卡带
---（用 phos.input.pressed("escape") 读）。默认 false（Esc 仍是主机保留键）。
---典型用途：联机对局**不能暂停**，卡带要自己用 Esc 弹一个"非暂停"的浮层
---@param on boolean
---@return boolean 生效后的值
function phos.sys.capture_escape(on) end

---排行榜：TOP N 分数，写进当前卡带的存档（键可自定义；存档不可用时只在内存里工作）
---@class phos.Score
---@field available fun(self: phos.Score): boolean 当前存档是否可写，不能保证实际写入成功
---@field capacity fun(self: phos.Score): integer
---@field best fun(self: phos.Score): integer
---@field list fun(self: phos.Score): integer[]
---@field add fun(self: phos.Score, value: integer): integer 同分先到优先。名次从 1 开始，未入榜返回 0
---@field clear fun(self: phos.Score)
---@field key fun(self: phos.Score): string

---@class phos.score
phos.score = {}

---创建排行榜（构造时自动从存档装载）
---@param opts table|nil { max?: integer 1..20（缺省 5）, key?: string 存档键（缺省 "scores"） }
---@return phos.Score
function phos.score.new(opts) end

---只读地取某个榜的前 N 名（不写盘）
---@param count integer|nil
---@param key string|nil
---@return integer[]
function phos.score.top(count, key) end

---@class phos.CartInfo
---@field id string 卡带 id
---@field name string 卡带架与侧栏显示的标题
---@field version string 作者自己的版本号（与主机版本无关）
---@field author string 作者
---@field desc string 简介（按当前界面语言取；英文缺失时回落中文）

---@class phos.cart
phos.cart = {}

---当前卡带的身份。标题画面 / 关于页用它，别在 Lua 里再抄一份字符串——
---那样改了 manifest 就会留下对不上的旧文案。
---每次调用都会建一张新表，取一次存起来即可；未插卡（主机脚本）时各项为空串
---@return phos.CartInfo
function phos.cart.info() end

-- ─────────────────────────────────────────────────────────────────────────
-- phos.debug —— 把可调参数交给 `~` 调试台做实时微调
--
-- 写玩法时常数满屏（移动速度、生命值、武器参数……）。把它们注册进"篮子"，
-- 就能在**运行中**用 `~` 面板拖滑条实时改，不必反复改代码重启。
-- get 读当前值、set 写回；都是卡带自己的函数，于是嵌套数据（如 weapons[i].radius）
-- 也照样能调。注册随卡带生命周期，拔卡即清；未插卡时安全无效。
-- ─────────────────────────────────────────────────────────────────────────

---声明式观测。直接读取表中实际存在的字段，单份 JSON 超过 256 KiB 时只返回 {__truncated=true}。
---每个字段可以是值，也可以是函数——引擎在 state.query 时求值，观测因此永远与真实状态一致。
---例：phos.observe{ score = function() return score end, hp = function() return hp end }
---@param spec table
function phos.observe(spec) end

---@class phos.debug
phos.debug = {}

---注册一个可实时调的**数值**参数。
---@param name string|table 面板上显示的名字；写 `{ zh = …, en = … }` 可随界面语言切换（只写一种也认）
---@param get fun():number 读当前值（面板打开或 state.query 时被调用——不必每帧执行）
---@param set fun(value:number) 写回
---@param opts table|nil min / max（滑条范围）、step（拖动步长）、
---       group = 折叠分组：字符串或 `{ zh =, en = }`（单层），或数组（多层，每项又是标签）。
---       分组在面板里是**默认关闭**的折叠节点，将来新增的组 / 参数自动出现
function phos.debug.number(name, get, set, opts) end

---注册一个可实时调的**整数**参数（滑条取整——弹药数 / 弹丸数之类）。
---@param name string|table 名称或双语标签
---@param get fun():integer 读当前值
---@param set fun(value:integer) 写回
---@param opts table|nil 分组同 phos.debug.number，min / max / step 按整数给
function phos.debug.integer(name, get, set, opts) end

---注册一个可实时调的**布尔**参数（复选框）。
---@param name string|table 同上
---@param get fun():boolean 读当前值
---@param set fun(value:boolean) 写回
function phos.debug.toggle(name, get, set) end

-- ─────────────────────────────────────────────────────────────────────────
-- phos.net —— 局域网联机（第四代接口）
--
-- 只做**传输**：开房 / 加入 / 收发消息 / 局域网发现。同步模型（锁步 / 行动中继 /
-- 主机权威）由卡带自己在 send / poll 上实现。见 docs/engine/networking.md。
-- 未调用 host / join 时完全休眠（不占端口、不起线程）。
-- ─────────────────────────────────────────────────────────────────────────

---@class phos.net
phos.net = {}

---开房（主机）。opts 可省，字段：port(默认 7770)、name、max_peers(默认 8)、
---discovery_port(默认 45454)、discoverable(默认 true)。成功返回 true
---@param opts? table
---@return boolean
function phos.net.host(opts) end

---加入主机。opts 支持 port(默认 7770)、name、session(可选，来自发现结果)。true 表示 TCP 已建立，握手结果见事件。
---@param address string
---@param opts? table
---@return boolean
function phos.net.join(address, opts) end

---异步加入主机：只发起连接，**不阻塞主线程**（update() 里用这个）。
---opts 同 join。握手成功收到 connected，失败收到 connect_failed（带 reason）。
---@param address string
---@param opts? table
---@return boolean 是否成功发起（"net is busy" 时为 false）
function phos.net.join_async(address, opts) end

---离开 / 关房（可重复调用）
function phos.net.stop() end

---状态："off" | "hosting" | "connecting" | "connected" | "error"
---@return string
function phos.net.status() end

---最近一次错误串（无则 ""）
---@return string
function phos.net.error() end

---角色："none" | "host" | "client"
---@return string
function phos.net.role() end

---自己的对端 id（未联机 0）
---@return integer
function phos.net.self_id() end

---主机对端 id（未联机 0）
---@return integer
function phos.net.host_id() end

---游戏 TCP 端口（未联机 0）
---@return integer
function phos.net.port() end

---本机在局域网里的 IPv4 地址（提示用）
---@return string
function phos.net.local_ip() end

---是否已连上（主机 = 已开房；客人 = 已连上主机）
---@return boolean
function phos.net.connected() end

---对端列表（不含自己）：{ { id, name, address, rtt_ms }, ... }
---@return table
function phos.net.peers() end

---发给对端 to（0 = 广播给其他所有人）。data 编码上限 16128 字节，消息超限返回 false。
---@param to integer
---@param kind string
---@param data? table
---@return boolean
function phos.net.send(to, kind, data) end

---等价 send(0, kind, data)：广播给其他所有人
---@param kind string
---@param data? table
---@return boolean
function phos.net.broadcast(kind, data) end

---取本帧收到的消息：{ { from, kind, data }, ... }（每次调用清空）
---@return table
function phos.net.poll() end

---取连接变化事件：{ { type = "connected"|"disconnected"|"connect_failed", peer, name, reason? }, ... }
---（每次调用清空）
---@return table
function phos.net.events() end

---@class phos.NetRoom
---@field name string
---@field address string
---@field port integer
---@field players integer
---@field open boolean 房主是否还接受加入
---@field session string 每次开房生成的会话标识
---@field cart_id string
---@field version string 卡带版本
---@field protocol integer 联机协议版本

---广播查询同卡带、同版本及同协议的房间（有界阻塞，默认 0.5 秒）。
---@param seconds? number
---@return phos.NetRoom[]
function phos.net.discover(seconds) end

---异步发现：后台广播查询，**不阻塞主线程**（update() 里用这个）。
---同一时刻只允许一次在途；已有在途时返回 false。
---@param seconds? number 扫描时长（默认 0.6）
---@return boolean 是否成功发起
function phos.net.discover_async(seconds) end

---取异步发现的结果：
---  * nil = 还没完成（继续等）
---  * 空表 = 找到 0 个房间
---  * 非空 = 与 discover 相同的房间列表
---取走即清空（每次扫描只交付一次）。
---@return phos.NetRoom[]|nil
function phos.net.discover_poll() end

---是否有异步发现在途
---@return boolean
function phos.net.discovering() end

---更新房间对外广播的信息（供局域网发现应答）：主机开局后 set_room({ open = false })，
---搜索方就会在列表里看到"游戏中"并据此拒绝加入
---@param opts table { name? = string, open? = boolean }
function phos.net.set_room(opts) end
