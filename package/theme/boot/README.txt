[ theme/boot - 启动动画 ]
=========================

每个子文件夹 = 一套开机动画。文件夹名就是设置里显示的名字。
（设置里能看到几项，本目录下就有几个文件夹 —— 出厂默认也在这里。）

现有：
  default       TUBE WARMUP：显像管预热（亮线展开 → 逐行自检 → 稳定）
  persistence   PERSISTENCE：写头扫过显影，笔画先亮后暗，留下余辉
  static-rain   STATIC RAIN：雪花噪点如雨，LOGO 从干扰中浮现
  sweep         CART LOADER：进度条推进 + 校验灯逐块点亮
  waveform      WAVEFORM LOCK：抖动噪声波锁相成稳定方波
  bootlog       BOOT LOG：逐行滚出的开机自检，全 OK 后打出产品名
  spectrum      SPECTRUM：频谱条跳动后收平成一条线，再打出产品名
  pulse         PULSE：同心环从中心扩散收束，产品名在核心处亮起
  ember         EMBER：炉膛火焰跳动、火星升腾，产品名从火中浮出
  stardust      STARDUST：星辰向心汇聚成星滴，坠落水面溅起涟漪，产品名自水面浮起
  helix         HELIX：双螺旋——两条正弦链缠绕、碱基对逐个点亮，合拢后产品名亮起
  circuit       CIRCUIT：电路板通电——正交走线逐段点亮、电流亮点沿线流动、焊盘闪烁
  globe         GLOBE：线框地球——经线随自转流动、陆地扫描、轨道卫星掠过
  sonar         SONAR：深潜——下潜（深度计/气泡/光柱）→ 声呐脉冲 → 生物荧光 → 产品名上浮
  calligraphy   CALLIGRAPHY：翰墨——毛笔逐笔书写产品名，湿墨渐干、落朱砂印
  clockwork     CLOCKWORK：上发条 → 齿轮咬合走时 → 表盘开启露出产品名

入口为 main.lua。纯字符用 phos.screen，像素场景参考 globe，混排参考 waveform。
在 init 中创建图层和画布。在 update(dt) 中推进时间，在 draw 中清空画布、
绘制并 present 到图层。640×360 画布下，一个字符格对应 8×8 像素。
使用 phos.color 跟随主机皮肤。

音效：动画可用 phos.audio.beep/note/perc 自己发声（音频设备在开机动画之前就已就绪，
      所以开机第一秒就有声音）。此外主机还会播放音效包的 boot 事件音
      （在 theme/sound/ 里定义，换音效包即换开机提示音）。

时长与跳过：**时长由动画自己声明**——脚本顶层写 `duration = <秒>`（也可写函数
      `function duration() ... end`），未声明则用出厂 3.2 秒。动画期按 **A 或 Esc** 跳过；
      内置文字自检屏按 Enter 或 Esc 跳过。

怎么做：复制 default 文件夹，改名，编辑 main.lua。构建后在 build 运行
      ./phosphor-shell.exe --check-packs 验证首帧，python ../tools/theme_smoke.py 验证播放。
      脚本接口见 docs/content-packs.md 与 docs/api-reference.md。

兜底：本目录下没有任何动画时，回退主机内置的文字自检动画。
