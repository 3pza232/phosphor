#pragma once

#include "core/crt.hpp"
#include "core/cabinet.hpp"
#include "core/screen.hpp"

#include <cstddef>
#include <optional>
#include <string>
#include "core/layered_screen.hpp"

#include <vector>


namespace phos {

/// 离屏截图的渲染参数
struct ScreenImageOptions {
    class FontChain* font = nullptr;
    int cell_w = 16;  // 单元格像素边长（= 字号）
    int cell_h = 16;
    CabinetFrame cabinet;
    CrtParams crt{};  // 后处理参数（色调 / 扫描线 / 孔径格栅 / 辉光 / 亮度补偿）
};

/// RGBA8 离屏图像
struct ScreenImage {
    int width = 0;
    int height = 0;
    std::vector<unsigned char> rgba;  // width * height * 4
};

/// 借用的可写 RGBA8，按从上到下的行排列。容量和行距均以字节计。
struct RgbaBuffer {
    unsigned char* data;
    std::size_t bytes;
    std::size_t stride;
};

/// 把字符网格光栅化为图像。**CPU 光栅化，不需要 GL 上下文**，因此无头模式同样可用。
/// 后处理与窗口渲染同一套公式（细扫描线 + 孔径格栅 + 辉光 + 亮度补偿 + 色调），
/// 但像素精度（格栅相位、渐层）与显卡实现允许存在细微差异。
///
/// font_files 为字体链（首个为主字体，其余为回退）：全角字符由链上第一个
/// 含该字形的字体提供，字形比半角宽一倍，自然跨两格。
///
/// 失败返回 nullopt 并填 error。
/// layers 非空时，按 z 升序把各图层叠画在 screen 之上（像素级合成，与窗口那条路同规则）：
/// 只有给过底色的格才铺底，字形只画笔画，笔画之外透出下层。origin 是内容区在屏幕里的
/// 字符格偏移。**不传 layers 就是纯底图**（不经过层合成这一步）。
/// overlay 非空时再压一层主机 chrome（侧栏分隔线，对应 GL 的 draw_overlay），
/// 使截图与窗口一致（有图层的卡带，分隔线不在 base 里）
std::optional<ScreenImage> render_screen_image(const Screen& screen,
                                               const std::vector<std::string>& font_files,
                                               const ScreenImageOptions& options,
                                               std::string& error,
                                               const LayeredScreen* layers = nullptr,
                                               int origin_x = 0, int origin_y = 0,
                                               const Screen* overlay = nullptr);

/// 重复绘制到同一个缓冲区，尺寸不变时复用内存。失败返回 false。
bool render_screen_into(ScreenImage& image, const Screen& screen,
                        const std::vector<std::string>& font_files, const ScreenImageOptions& options,
                        std::string& error, const LayeredScreen* layers = nullptr,
                        int origin_x = 0, int origin_y = 0, const Screen* overlay = nullptr);

/// 仅绘制网格和图层。调用方提供已加载的字体，机壳由截图入口另行合成。
bool render_screen_pixels(RgbaBuffer target, const Screen& screen, FontChain& fonts,
                          const ScreenImageOptions& options, std::string& error,
                          const LayeredScreen* layers, int origin_x, int origin_y, const Screen* overlay);

/// 写出 PNG（父目录按需创建）
bool write_png(const ScreenImage& image, const std::string& path, std::string& error);

} // namespace phos
