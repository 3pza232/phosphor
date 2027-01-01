#pragma once

namespace phos {

/// 发行工具从此处提取版本。变更记录见 CHANGELOG.md。
inline constexpr const char* kVersion = "2.1.3";
inline constexpr const char* kProductName = "PHOSPHOR";

/// 卡带声明更高世代时，加载前拒绝。各代能力向下兼容。
///   2 = 可选图层（phos.layer）与 phos.text.ink_box / phos.input.duration /
///       phos.input.keys / phos.sys.frame
///   3 = 墨迹叠加（phos.screen.blend）、半格绘制（plot / quadrant / cell_of）与
///       独立底色（back / back_rect，及各自的区域版）
///   4 = 局域网联机（phos.net：开房/加入/收发/发现）
///   5 = 色板槽位。主机 1.6 起卡带独立取色，系统脚本仍使用主题色板。
///   6 = 同屏多字号：`put`/`print` 增加可选 `scale`（>=2 时那一个字占 scale 列 x scale 行）
///   7 = 声明式界面（`phos.ui.render` 与 focus / checked / set_checked / field_text / reset）：
///       布局、焦点、滚动、勾选、文本域由引擎负责，卡带只声明元素树；
///       以及场景栈（`phos.scene`）：压栈的界面层可冻结世界、暂停音频、接管更新与绘制
///   8 = 语义色与 phos.color.mix
///   9 = phos.screen.pixels 透明多色半格批绘
///  10 = 独立 RGBA 画布、半格绘制目标、几何查询
///  11 = 图集、关键帧、瓦片地图、粒子池和缓存光源
///  12 = 透视相机、网格实例、视锥裁剪、贴图与距离雾
///  13 = 鼠标、滚轮与相对移动
///  14 = 画布鼠标坐标与存档值大小查询
///  15 = RGBA 精灵变换、像素文字、共享只读图像和资源生命周期
///  16 = 后台贴图组、动画状态机、连续碰撞与粒子发射器
///  17 = 声明式界面主题、面板线型、标题对齐与配色
///  18 = 像素界面树、交互状态与自定义绘制
inline constexpr int kPhosApiVersion = 18;

} // namespace phos
