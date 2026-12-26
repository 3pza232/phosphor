#include "api/host_modules.hpp"
#include "api/host_api.hpp"
#include "api/lua_value.hpp"
#include "core/format.hpp"
#include "core/text.hpp"

#include <sol/sol.hpp>
#include <cmath>

namespace phos {

void register_text_api(sol::state& lua, HostContext& host) {
    sol::table phos = lua["phos"];
    // --- phos.text（文本度量） ---
    // 中文一个字占两格，卡带要自己排版（居中、对齐、定宽字段）就得先问宽度，
    // 而不是拿 #str 当列数——那是字节数，中文会被算成 3 格
    sol::table text_api = phos.create_named("text");
    text_api["width"] = [](const std::string& s) { return text::display_width(s); };
    text_api["truncate"] = [](const std::string& s, int cols) { return text::truncate(s, cols); };
    // 定宽位置（侧栏、状态条）的文案要"看得出被裁"：裁掉了就补省略号。
    // 主机在右侧是硬切，会留下"[↑/A] 跳：按住更"这种半句话，玩家只能靠猜。
    // 宽度按显示宽度算，全角字符不会被切成半个。
    text_api["fit"] = [](const std::string& s, int cols) -> std::string {
        if (cols <= 0) return std::string();
        if (text::display_width(s) <= cols) return s;
        return text::truncate(s, cols - 1) + "…";
    };
    // 定宽排版的对齐：按**显示宽度**补空格。不要用 string.format 的 %-Ns —— 那个按
    // 字节数补，"队友交给 AI" 这类中英混排会整列歪掉（汉字 3 字节、字母 1 字节）
    text_api["pad"] = [](const std::string& s, int cols) {
        const int w = text::display_width(s);
        if (cols > kMaxPadCols) cols = kMaxPadCols;  // 坏值不该让我们分配几个 GB
        return w >= cols ? s : s + std::string(static_cast<size_t>(cols - w), ' ');
    };
    text_api["pad_left"] = [](const std::string& s, int cols) {
        const int w = text::display_width(s);
        if (cols > kMaxPadCols) cols = kMaxPadCols;
        return w >= cols ? s : std::string(static_cast<size_t>(cols - w), ' ') + s;
    };
    // 字形在格内的墨迹框（xoff, width, approx）：比例字体的墨迹比一整格窄，
    // "底板/装饰按字身算宽度"要靠它。拿不到字体度量时给整格宽并注明 approx
    text_api["ink_box"] = [&host](const sol::object& ch) {
        const char32_t cp = api::read_char(ch, U' ');
        const GlyphBox box = host.glyph_metrics ? host.glyph_metrics(cp) : GlyphBox{0, host.cell_px, true};
        return std::make_tuple(box.xoff, box.width, box.approx);
    };

    // 数值读成 long long：卡带可能传浮点（计时/比例），坏值按 0 处理而不是 UB
    const auto read_integer = [](const sol::object& value) -> long long {
        if (value.is<lua_Integer>()) return value.as<lua_Integer>();
        if (value.is<double>()) {
            const double number = value.as<double>();
            if (!std::isfinite(number) || number < -0x1p63 || number >= 0x1p63) return 0;
            return static_cast<long long>(number < 0 ? number - 0.5 : number + 0.5);
        }
        return 0;
    };
    const auto read_ratio = [](const sol::object& value) -> double {
        if (value.is<double>()) return value.as<double>();
        if (value.is<int>()) return static_cast<double>(value.as<int>());
        return 0.0;
    };

    // 展示格式化：分数千分位、计时 mm:ss、百分比。卡带与主机展示共用 core/format，
    // 各写一份迟早会在"四位数怎么断"上不一致
    text_api["score"] = [read_integer](const sol::object& value) {
        return format::score(read_integer(value));
    };
    text_api["clock"] = [read_integer](const sol::object& value) {
        return format::clock(read_integer(value));
    };
    text_api["percent"] = [read_ratio](const sol::object& value,
                                                     sol::optional<int> digits) {
        return format::percent(read_ratio(value), digits.value_or(1));
    };

    // 文案属于卡带内容：主机不替卡带翻译，只把"取当前语言那一条"收成机制 ——
    // 否则每张卡带都要把同一套查表写法（`x[lang] or x.zh`）抄一遍。
    // 缺项一律**回落中文**（与 manifest 的 desc 同一规则），卡带不必为漏翻写防御代码
    sol::table lang = phos.create_named("lang");

    // 单条：phos.lang.pick{ zh = "普通炮弹", en = "SHELL" }
    lang["pick"] = [&host](const sol::table& fields) -> std::string {
        const char* cur = (host.language == "en") ? "en" : "zh";
        sol::object v = fields[cur];
        if (!v.is<std::string>()) v = fields["zh"];
        if (!v.is<std::string>()) v = fields["en"];
        return v.is<std::string>() ? v.as<std::string>() : std::string();
    };

    // 整张表：local Text = { zh = {...}, en = {...} }，用时 `local t = phos.lang.dict(Text)`。
    // 返回的是原表里的那一张（引用，不拷贝），所以**每帧取一次**就能跟着设置里的
    // 语言切换即时变，卡带不必自己缓存或刷新
    lang["dict"] = [&host, &lua](sol::table fields) -> sol::table {
        const char* cur = (host.language == "en") ? "en" : "zh";
        sol::table dict = fields[cur];
        if (!dict.valid()) dict = fields["zh"];
        if (!dict.valid()) dict = fields["en"];
        return dict.valid() ? dict : lua.create_table();  // 两列都没写：给空表，别让卡带崩
    };

    // 共享词表：SCORE / BEST / PAUSED 这类每张卡带都会用到的词，取当前语言那一列。
    // 卡带可在 init 里拷一份再覆盖自己的词；每帧重取会产生垃圾表，文档建议按需刷新
    lang["shared"] = [&host, &lua]() {
        const bool en = host.language == "en";
        sol::table out = lua.create_table();
        const auto put = [&](const char* key, const char* zh, const char* en_word) {
            out[key] = en ? en_word : zh;
        };
        put("score", "得分", "SCORE");
        put("best", "最高", "BEST");
        put("level", "关卡", "LEVEL");
        put("lives", "生命", "LIVES");
        put("time", "时间", "TIME");
        put("paused", "暂停", "PAUSED");
        put("resume", "继续", "RESUME");
        put("restart", "重来", "RESTART");
        put("quit", "退出", "QUIT");
        put("start", "开始", "START");
        put("back", "返回", "BACK");
        put("help", "帮助", "HELP");
        put("confirm", "确认", "CONFIRM");
        put("cancel", "取消", "CANCEL");
        put("on", "开", "ON");
        put("off", "关", "OFF");
        put("keys", "操作", "KEYS");
        put("select", "选择", "SELECT");
        return out;
    };
}

} // namespace phos
