#pragma once

#include <optional>
#include <string>

namespace phos {

/// 命令行选项。解析见 agent-interface.md 规范。
struct CliOptions {
    std::string data_prefix;  // 安装版个人内容目录，含尾分隔符。开发目录留空。
    std::optional<std::string> cart;    // 启动后直接加载的卡带
    std::optional<std::string> scan;    // 扫描目录列出卡带后退出
    std::optional<std::string> pack;    // 打包卡带目录为 .phos 后退出（DevKit）
    std::optional<std::string> out;     // 打包输出路径（缺省 <id>.phos）
    std::optional<std::string> create;  // 从模板新建卡带目录（DevKit）
    std::optional<std::string> save_dir;  // 存档目录（默认 saves/；工具脚本据此隔离）
    std::optional<std::string> config;    // 配置路径（默认 config.json；工具脚本据此隔离实测配置）
    std::optional<std::string> recent;    // 最近打开记录路径（默认 recent.txt；工具脚本据此隔离架子顺序）
    std::optional<std::string> root;      // 内容根（默认：exe 目录；显式给出时以它为准）
    bool check_api = false;             // 校验 API 注解与实装是否一致
    bool check_packs = false;           // 校验内容根下 theme/ 的全部内容包（DevKit）
    std::optional<std::string> check_cart;  // 静态检查一张卡带（DevKit）
    std::optional<std::string> id;      // 新建卡带的 id（缺省取目录名）
    std::optional<std::string> name;    // 新建卡带的显示名（缺省与 id 相同）
    std::optional<std::string> author;  // 新建卡带的作者（缺省沿用模板里的占位作者）
    std::optional<int> control;         // 控制通道端口（本地 TCP，NDJSON）
    std::optional<std::string> log_file;  // 主机日志落盘路径（含时间戳与帧号）
    bool json = false;                  // 机器可读输出使用 JSON
    bool start_stepping = false;        // 无头控制会话从第 0 帧等待首条推进命令
    bool headless = false;              // 无窗口纯逻辑运行
    int frames = -1;                    // 运行 N 个逻辑帧后退出（-1 = 不限）
    bool dump_screen = false;           // 退出时打印屏幕文本
    std::optional<std::string> screenshot;  // 退出时把画面写成 PNG
    int dump_every = 0;                 // 每 N 帧打印一次屏幕（0 = 关闭）
    std::optional<unsigned> seed;       // 固定随机种子
};

/// --help / --version 的哨兵返回值：解析本身没出错，但调用方应打印后退出。
/// 走返回值而不是 CliOptions 字段：这两件事在解析阶段就能答复，
/// 不必让下游（App、运行目录、卡带目录）参与进来
inline constexpr const char* kHelpRequest = "help";
inline constexpr const char* kVersionRequest = "version";

/// 解析命令行。返回 nullopt = 成功；有值 = 失败（值即错误信息）；
/// 请求用法或版本时返回对应的哨兵
std::optional<std::string> parse_cli(int argc, char** argv, CliOptions& out);

} // namespace phos