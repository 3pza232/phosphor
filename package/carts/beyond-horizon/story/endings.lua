-- story/endings.lua —— 4 个真结局 + 2 个失败结算。纯数据（STORY_SCHEMA v1）。
-- 场景顺序即 ordinal：e_leave=54, e_stay=55, e_cross=56, e_signal=57, f_suffocate=58, f_hull=59。
return {
  schema  = 1,
  endings = {
    { id = "E1", scene = "e_leave",  title = { zh = "把灯留着", en = "KEEP THE LIGHTS ON" } },
    { id = "E2", scene = "e_stay",   title = { zh = "留守",       en = "STAYING BEHIND" } },
    { id = "E3", scene = "e_cross",  title = { zh = "视界线外", en = "BEYOND THE HORIZON" } },
    { id = "E4", scene = "e_signal", title = { zh = "第十二路", en = "CHANNEL TWELVE" } },
  },
  failures = {
    { id = "F1", scene = "f_suffocate", title = { zh = "缺氧", en = "ASPHYXIA" } },
    { id = "F2", scene = "f_hull",      title = { zh = "解体", en = "HULL LOSS" } },
  },
  scenes = {
    {
      id = "e_leave", chapter = 8, room = "airlock", art = "ending_e1",
      no_skip = true,
      lines = {
        { speaker = "narrator", text = { zh = "伊莎拽着你的安全带，把你拉进船舱。她腾出手，在离站表上填了你的名字。" } },
        { speaker = "isha", text = { zh = "回去以后，调查组会问你，为什么同一个人能签两个栏。" } },
        { speaker = "ye", text = { zh = "那张表是我签的。把录音也放给他们听。" } },
        { speaker = "isha", text = { zh = "医疗数据还在传。我让值班员盯着。" }, if_ = { flag = "crew_cryo_alive" } },
        { speaker = "narrator", text = { zh = "零号舱的监测已经中断。你把时间补在交接表上。" }, if_ = { flag = "crew_cryo_alive", is = false } },
        { speaker = "narrator", text = { zh = "伊莎把笔递给你。你从第一页开始读，读完才签了字。" }, no_skip = true },
      },
      on_exit = { { ending = "E1" } },
    },
    {
      id = "e_stay", chapter = 8, room = "bridge", art = "ending_e2",
      no_skip = true,
      lines = {
        { speaker = "narrator", text = { zh = "渡鸦号松开挂钩。控制台上，外接电源那一栏变成了灰色。" } },
        { speaker = "hestia", text = { zh = "我来管配电。还是按你给我的权限。" }, if_ = { flag = "hestia_trusted" } },
        { speaker = "hestia", text = { zh = "我把配电切到了手动。你可以随时查看。" }, if_ = { flag = "hestia_trusted", is = false } },
        { speaker = "ada", text = { zh = "你去拿工具。我来报床号。" }, if_ = { flag = "ada_awake" } },
        { speaker = "narrator", text = { zh = "支架又断了一处。你把工具和氧气瓶一起移进零号舱。" }, if_ = { all = { { flag = "crew_cryo_alive", is = false }, { res = "str", op = "<", v = 45 } } } },
        { speaker = "ye", text = { zh = "赫斯提亚，新建一份交班记录。" } },
        { speaker = "hestia", text = { zh = "下一班填谁？" } },
        { speaker = "ye", text = { zh = "先空着。第一项，检查每张床的供氧。" } },
      },
      on_exit = { { ending = "E2" } },
    },
    {
      id = "e_cross", chapter = 8, room = "pod", art = "ending_e3",
      no_skip = true,
      lines = {
        { speaker = "narrator", text = { zh = "舷窗外，长望站缩成一个亮点。信标每隔一秒报一次位置。" } },
        { speaker = "isha", text = { zh = "收到第八十六组数据。下一组等一下，我这边还在写盘。" } },
        { speaker = "narrator", text = { zh = "另外两路信标也收到了回执。" }, if_ = { flag = "left_lights_on" } },
        { speaker = "ye", text = { zh = "八十七组，已发送。" } },
        { speaker = "narrator", text = { zh = "你等了三十三秒。耳机里传来伊莎刚才那句话，连中间的停顿都一样。" } },
        { speaker = "narrator", text = { zh = "第八十七组旁边，回执栏一直空着。" }, no_skip = true },
      },
      on_exit = { { ending = "E3" } },
    },
    {
      id = "e_signal", chapter = 8, room = "array", art = "ending_e4",
      no_skip = true,
      lines = {
        { speaker = "narrator", text = { zh = "同步完成。屏幕上列出十二路输入，最后一路写着叶翎。" } },
        { speaker = "narrator", text = { zh = "你听见厨房的水龙头在滴水。有人把杯子挪到了水槽里。" } },
        { speaker = "voice", text = { zh = "灯修好了？" } },
        { speaker = "ye", text = { zh = "还没。把椅子扶一下。" } },
        { speaker = "narrator", text = { zh = "三十三秒后，渡鸦号收到了这段对话。" } },
        { speaker = "narrator", text = { zh = "通信员关掉重播，耳机里又响了一遍。这次，多了一声椅子腿擦过地板的响动。" }, if_ = { counter = "communion", op = ">=", v = 2 } },
      },
      on_exit = { { ending = "E4" } },
    },
    {
      id = "f_suffocate", art = "fail_suffocate",
      no_skip = true,
      lines = {
        { speaker = "narrator", text = { zh = "面罩里的供氧停了。你伸手去够备用接头，手指碰到了柜门。" } },
        { speaker = "hestia", text = { zh = "叶翎，听见请按一下手环。" } },
        { speaker = "narrator", text = { zh = "呼叫又重复了两次。手环没有收到按键。" } },
      },
      on_exit = { { failure = "F1" } },
    },
    {
      id = "f_hull", art = "fail_hull",
      no_skip = true,
      lines = {
        { speaker = "narrator", text = { zh = "主桁架断裂，连接舰桥的通道失压。" } },
        { speaker = "hestia", text = { zh = "正在关闭隔离门。" } },
        { speaker = "narrator", text = { zh = "门只合到一半就卡住了。监控画面停在了那扇门上。" } },
      },
      on_exit = { { failure = "F2" } },
    },
  },
}
