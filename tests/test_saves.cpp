#include "harness.hpp"
#include "scratch.hpp"
#include "app/save_catalog.hpp"
#include "storage/save_store.hpp"

#include <fstream>
#include <limits>

using namespace phos;

namespace {
// ---------------------------------------------------------------- save store

TEST(save_store_roundtrip_and_limits) {
    const std::filesystem::path dir =
        unit_scratch("saves");
    std::error_code ec;
    std::filesystem::remove_all(dir, ec);

    SaveStore store;
    CHECK(store.open(dir.string(), "snake"));
    CHECK_EQ(store.size(), size_t(0));
    CHECK(store.set("high", "9000"));
    CHECK(store.get("high").has_value());
    CHECK_EQ(*store.get("high"), std::string("9000"));

    // 越界一律拒绝：空键 / 超长键 / 键含 '=' / 超长值
    CHECK(!store.set("", "x"));
    CHECK(!store.set(std::string(SaveStore::kMaxKeyLength + 1, 'k'), "x"));
    CHECK(!store.set("a=b", "x"));
    CHECK(!store.set("k", std::string(SaveStore::kMaxValueLength + 1, 'v')));

    // 落盘：另一个实例读到同样的数据
    SaveStore reopened;
    CHECK(reopened.open(dir.string(), "snake"));
    CHECK_EQ(*reopened.get("high"), std::string("9000"));

    // 条目上限：写满 kMaxEntries 后，新键被拒
    CHECK(store.erase("high"));
    for (int i = 0; i < static_cast<int>(SaveStore::kMaxEntries); ++i)
        CHECK(store.set("k" + std::to_string(i), "v"));
    CHECK(!store.set("overflow", "v"));

    std::filesystem::remove_all(dir, ec);
}

TEST(save_store_slots_are_independent) {
    const std::filesystem::path dir = unit_scratch("saves-slots");
    std::error_code ec;
    std::filesystem::remove_all(dir, ec);

    SaveStore slot0;
    CHECK(slot0.open(dir.string(), "game", 0));
    CHECK(slot0.set("progress", "10"));

    SaveStore slot3;
    CHECK(slot3.open(dir.string(), "game", 3));
    CHECK(slot3.set("progress", "30"));
    CHECK_EQ(*slot3.get("progress"), std::string("30"));

    // 两个槽位落成两个文件，互不覆盖
    CHECK(std::filesystem::exists(dir / "game.sav"));
    CHECK(std::filesystem::exists(dir / "game.s3.sav"));
    SaveStore reopen0;
    CHECK(reopen0.open(dir.string(), "game", 0));
    CHECK_EQ(*reopen0.get("progress"), std::string("10"));
    // 越界槽位钳到上限而不是报错崩溃
    SaveStore clamp;
    CHECK(clamp.open(dir.string(), "game", 99));

    std::filesystem::remove_all(dir, ec);
}

TEST(save_store_typed_values_roundtrip) {
    const std::filesystem::path dir = unit_scratch("saves-typed");
    std::error_code ec;
    std::filesystem::remove_all(dir, ec);

    SaveStore store;
    CHECK(store.open(dir.string(), "typed"));
    CHECK(store.set("name", SaveStore::Value::of_text("ADA")));
    CHECK(store.set("level", SaveStore::Value::of_number(12.5)));
    CHECK(store.set("seen", SaveStore::Value::of_boolean(true)));
    // 非有限数不是合法 JSON：拒绝入库
    CHECK(!store.set("bad", SaveStore::Value::of_number(
                                 std::numeric_limits<double>::infinity())));

    SaveStore reopened;
    CHECK(reopened.open(dir.string(), "typed"));
    const auto level = reopened.get_value("level");
    CHECK(level.has_value() && level->kind == SaveStore::Value::Kind::number);
    CHECK(std::abs(level->number - 12.5) < 1e-12);
    const auto seen = reopened.get_value("seen");
    CHECK(seen.has_value() && seen->kind == SaveStore::Value::Kind::boolean && seen->boolean);
    CHECK_EQ(*reopened.get("name"), std::string("ADA"));
    CHECK_EQ(*reopened.get("level"), std::string("12.5"));  // 文本视图

    std::filesystem::remove_all(dir, ec);
}

TEST(save_store_structured_values_roundtrip) {
    namespace fs = std::filesystem;
    const fs::path dir = unit_scratch("saves-structured");
    std::error_code ec;
    fs::remove_all(dir, ec);

    json::Value stats = json::Value::of_object();
    stats.members["hp"] = json::Value::of_number(100);
    stats.members["mp"] = json::Value::of_number(30.5);

    json::Value history = json::Value::of_array();
    for (int i = 1; i <= 3; ++i) history.items.push_back(json::Value::of_number(i));

    json::Value tags = json::Value::of_array();
    tags.items.push_back(json::Value::of_text("a"));
    tags.items.push_back(json::Value::of_text("b"));

    json::Value profile = json::Value::of_object();
    profile.members["name"] = json::Value::of_text("ADA");
    profile.members["seen"] = json::Value::of_boolean(true);
    profile.members["stats"] = stats;
    profile.members["history"] = history;
    profile.members["tags"] = tags;

    SaveStore store;
    CHECK(store.open(dir.string(), "struct"));
    CHECK(store.set("profile", profile));
    CHECK(store.get_value("profile").has_value());

    // 落盘正文就是 JSON：数组与嵌套对象原样，不是被拍平成字符串
    {
        std::ifstream in(dir / "struct.sav", std::ios::binary);
        std::string text, line;
        while (std::getline(in, line)) text += line + '\n';
        in.close();
        CHECK(text.find("\"history\":[1,2,3]") != std::string::npos);
        CHECK(text.find("\"stats\":{") != std::string::npos);
        CHECK(text.find("\"tags\":[\"a\",\"b\"]") != std::string::npos);
    }

    // 另一个实例读回同构值；文本视图是它的 JSON 文本
    SaveStore reopened;
    CHECK(reopened.open(dir.string(), "struct"));
    const auto loaded = reopened.get_value("profile");
    CHECK(loaded.has_value() && loaded->kind == json::Value::Kind::object);
    CHECK_EQ(loaded->dump(), profile.dump());
    CHECK_EQ(*reopened.get("profile"), profile.dump());

    // 标量值仍按原类型取回
    CHECK(store.set("level", "9"));
    CHECK(store.set("hp", SaveStore::Value::of_number(7)));
    SaveStore again;
    CHECK(again.open(dir.string(), "struct"));
    CHECK_EQ(*again.get("level"), std::string("9"));
    CHECK_EQ(again.get_value("hp")->number, 7.0);

    fs::remove_all(dir, ec);
}

TEST(save_store_rejects_invalid_structured_values) {
    namespace fs = std::filesystem;
    const fs::path dir = unit_scratch("saves-structured-bad");
    std::error_code ec;
    fs::remove_all(dir, ec);

    SaveStore store;
    CHECK(store.open(dir.string(), "bad"));

    // null 不是存档值（Lua 里 null 与"键不存在"无法区分）
    CHECK(!store.set("null", json::Value{}));
    // 嵌套 NaN / Infinity 会让 JSON 变成非法文本：整份拒绝
    json::Value nan = json::Value::of_object();
    nan.members["x"] = json::Value::of_number(std::numeric_limits<double>::quiet_NaN());
    CHECK(!store.set("nan", nan));
    json::Value inf = json::Value::of_array();
    inf.items.push_back(json::Value::of_number(std::numeric_limits<double>::infinity()));
    CHECK(!store.set("inf", inf));
    json::Value with_null = json::Value::of_object();
    with_null.members["x"] = json::Value{};
    CHECK(!store.set("with_null", with_null));

    // 结构化值按其 JSON 文本计入 4096 上限
    json::Value huge = json::Value::of_object();
    huge.members["blob"] = json::Value::of_text(std::string(5000, 'x'));
    CHECK(!store.set("huge", huge));
    json::Value fits = json::Value::of_object();
    fits.members["blob"] = json::Value::of_text(std::string(4000, 'x'));
    CHECK(store.set("fits", fits));

    // 被拒绝的写入不改变内存；已写入的合法值落盘可读
    CHECK(!store.get("nan").has_value());
    CHECK(!store.get("null").has_value());
    SaveStore reopened;
    CHECK(reopened.open(dir.string(), "bad"));
    const auto loaded = reopened.get_value("fits");
    CHECK(loaded.has_value() && loaded->kind == json::Value::Kind::object);

    fs::remove_all(dir, ec);
}

TEST(save_store_rejects_lossy_text_without_replacing_data) {
    const auto dir = unit_scratch("saves-invalid-utf8");
    std::filesystem::create_directories(dir);
    SaveStore store;
    CHECK(store.open(dir.string(), "safe"));
    CHECK(store.set("ok", "before"));
    const auto code = store.export_code();
    auto bad = json::Value::of_object();
    bad.members["\xFF"] = json::Value::of_boolean(true);
    bad.members["\xFE"] = json::Value::of_boolean(false);
    CHECK(!store.set("bad", bad) && !store.set("ok", "\xED\xA0\x80"));
    CHECK(!store.set("\xC0\x80", "invalid"));
    CHECK(!store.set_many({{"ok", json::Value::of_text("after")}, {"bad", bad}}));
    CHECK(!store.import_code("6B3DFF"));  // 旧式 k=<非法字节>
    CHECK_EQ(store.export_code(), code);
    CHECK(store.open(dir.string(), "safe"));
    CHECK_EQ(store.export_code(), code);
    const auto path = dir / "legacy.sav";
    const std::string raw = "valid=1\nbroken=\xFF";
    std::ofstream(path, std::ios::binary) << raw;
    CHECK(!store.open(dir.string(), "legacy") && !store.writable());
    CHECK(!std::filesystem::exists(dir / "legacy.sav.v1"));
    std::ifstream input(path, std::ios::binary);
    const std::string bytes((std::istreambuf_iterator<char>(input)), {});
    CHECK_EQ(bytes, raw);
}

TEST(save_store_tape_preserves_structured_values) {
    namespace fs = std::filesystem;
    const fs::path dir = unit_scratch("saves-structured-tape");
    std::error_code ec;
    fs::remove_all(dir, ec);

    json::Value profile = json::Value::of_object();
    profile.members["name"] = json::Value::of_text("ADA");
    json::Value history = json::Value::of_array();
    history.items.push_back(json::Value::of_number(1));
    history.items.push_back(json::Value::of_number(2));
    profile.members["history"] = history;

    SaveStore source;
    CHECK(source.open(dir.string(), "tape"));
    CHECK(source.set("profile", profile));
    const std::string code = source.export_code();
    CHECK(!code.empty());

    SaveStore target;
    CHECK(target.open(dir.string(), "tape2"));
    CHECK(!target.import_code(code));
    CHECK(target.open(dir.string(), "tape", 1));
    CHECK(target.import_code(code));
    const auto imported = target.get_value("profile");
    CHECK(imported.has_value() && imported->kind == json::Value::Kind::object);
    CHECK_EQ(imported->dump(), profile.dump());
    CHECK_EQ(*target.get("profile"), profile.dump());

    fs::remove_all(dir, ec);
}

TEST(save_store_export_import_roundtrip) {
    const std::filesystem::path dir =
        unit_scratch("saves2");
    std::error_code ec;
    std::filesystem::remove_all(dir, ec);

    SaveStore a;
    CHECK(a.open(dir.string(), "life"));
    CHECK(a.set("gen", "42"));
    CHECK(a.set("best", "1337"));
    const std::string code = a.export_code();
    CHECK(!code.empty());

    SaveStore b;  // 另一台"机器"
    CHECK(b.open(dir.string(), "life", 1));
    CHECK(b.import_code(code));
    CHECK_EQ(*b.get("best"), std::string("1337"));

    // 非法码：整份拒绝，原数据不动
    CHECK(!b.import_code("XY"));   // 偶数长度但非十六进制
    CHECK(!b.import_code("ABC"));  // 奇数长度
    CHECK_EQ(*b.get("best"), std::string("1337"));

    std::filesystem::remove_all(dir, ec);
}

TEST(save_catalog_lists_only_addressable_slots) {
    const auto dir = unit_scratch("catalog");
    std::filesystem::create_directories(dir);
    SaveStore store;
    CHECK(store.open(dir.string(), "pilot", 3));
    CHECK(store.set("chapter", "two"));
    for (const auto* name : {"pilot.s0.sav", "pilot.s10.sav", ".sav", "pilot.sav.v1"})
        std::ofstream(dir / name) << "ignored";
    const SaveCatalog catalog(dir.string());
    const auto items = catalog.scan();
    CHECK_EQ(items.size(), size_t(1));
    if (items.empty()) return;
    CHECK_EQ(items.front().slot, 3);
    std::string name, tape;
    CHECK(catalog.export_code(items.front(), name, tape));
    CHECK_EQ(tape, store.export_code());
    auto mismatch = items.front();
    mismatch.slot = 2;
    CHECK(!catalog.remove(mismatch));
    CHECK(catalog.remove(items.front()));
    CHECK(catalog.scan().empty());
}

TEST(save_store_rejects_invalid_tapes_before_commit) {
    const auto dir = unit_scratch("tape-validation");
    SaveStore store;
    CHECK(store.open(dir.string(), "demo"));
    CHECK(store.set("progress", "one"));
    const auto original = store.export_code();
    auto corrupt = original;
    corrupt.back() = '0';
    for (const auto& code : std::vector<std::string>{
            "4142", "613D310A62726F6B656E", "613D310A613D32", corrupt, original.substr(0, 44)}) {
        CHECK(!store.import_code(code));
        CHECK_EQ(store.export_code(), original);
    }
    CHECK(store.open(dir.string(), "demo"));
    CHECK_EQ(store.export_code(), original);
    CHECK(store.import_code("61 3d 31 0d 0a"));
    CHECK_EQ(*store.get("a"), std::string("1"));
    CHECK(!store.get("progress"));
}

TEST(save_store_does_not_migrate_unknown_or_damaged_headers) {
    const auto dir = unit_scratch("save-versions");
    std::filesystem::create_directories(dir);
    for (const auto& header : {"PHOSPHOR-SAVE 3 demo 12345678", "PHOSPHOR-SAVE 2 demo ?",
                               "unrecognized"}) {
        const std::string contents = std::string(header) + "\n{}";
        std::ofstream(dir / "demo.sav", std::ios::binary) << contents;
        SaveStore store;
        CHECK(!store.open(dir.string(), "demo"));
        CHECK(!store.set("progress", "lost"));
        std::ifstream in(dir / "demo.sav", std::ios::binary);
        CHECK_EQ(std::string(std::istreambuf_iterator<char>(in), {}), contents);
    }
}

TEST(save_store_batch_validates_every_value) {
    const auto dir = unit_scratch("save-batch");
    SaveStore store;
    CHECK(store.open(dir.string(), "demo"));
    using V = SaveStore::Value;
    CHECK(store.set_many({{"a", V::of_number(1)}, {"b", V::of_boolean(true)}}));
    const auto original = store.export_code();
    CHECK(!store.set_many({{"a", V::of_number(2)}, {"z", V{}}}));
    CHECK_EQ(store.export_code(), original);
    CHECK(store.open(dir.string(), "demo"));
    CHECK_EQ(store.export_code(), original);
}

TEST(save_store_failed_write_keeps_old_value) {
    namespace fs = std::filesystem;
    const fs::path dir = unit_scratch("saves-rollback");
    std::error_code ec;
    fs::remove_all(dir, ec);

    SaveStore store;
    CHECK(store.open(dir.string(), "power"));
    CHECK(store.set("high", "9000"));

    // 掉电模拟：目标位置被一个目录占住，rename 无法覆盖 → 写盘必须报告失败
    const fs::path target = dir / "power.sav";
    const auto backup = dir / "previous";
    fs::rename(target, backup, ec);
    CHECK(!ec);
    CHECK(fs::create_directory(target, ec));

    CHECK(!store.set("high", "100"));
    CHECK_EQ(*store.get("high"), std::string("9000"));  // 失败后内存仍是磁盘上的旧值
    CHECK(!store.erase("high"));
    CHECK_EQ(*store.get("high"), std::string("9000"));
    CHECK(!fs::exists(fs::path(target.string() + ".tmp"), ec));  // 半份临时文件已清掉

    // 故障排除后同一个实例继续可用：失败不粘住
    fs::remove_all(target, ec);
    fs::rename(backup, target, ec);
    CHECK(!ec);
    CHECK(store.set("high", "100"));
    SaveStore reopened;
    CHECK(reopened.open(dir.string(), "power"));
    CHECK_EQ(*reopened.get("high"), std::string("100"));

    fs::remove_all(dir, ec);
}

TEST(save_store_conflicts_require_reload) {
    namespace fs = std::filesystem;
    const auto dir = unit_scratch("save-conflicts");
    fs::remove_all(dir);
    SaveStore a, b;
    CHECK(a.open(dir.string(), "shared") && b.open(dir.string(), "shared"));
    CHECK(a.set("chapter", "5"));
    CHECK(!b.set("volume", "70"));
    CHECK(!b.erase("chapter"));
    CHECK(a.erase("missing"));
    CHECK(b.open(dir.string(), "shared"));
    CHECK(b.set("volume", "70"));
    CHECK(!a.erase("chapter"));
    CHECK(!a.import_code(a.export_code()));
    CHECK(!a.set_many({{"other", json::Value::of_integer(4)}}));
    CHECK(a.open(dir.string(), "shared"));
    CHECK_EQ(*a.get("volume"), std::string("70"));
    CHECK_EQ(*a.get("chapter"), std::string("5"));
    CHECK(fs::remove(dir / "shared.sav"));
    CHECK(!a.set("chapter", "6"));
    std::ofstream(dir / "shared.sav.v1") << "chapter=1\n";
    std::ofstream(dir / "shared.sav", std::ios::binary) << "chapter=8\nbroken\n";
    CHECK(a.open(dir.string(), "shared") && a.writable());
    std::string line;
    std::ifstream previous(dir / "shared.sav.v1");
    std::getline(previous, line);
    CHECK_EQ(line, std::string("chapter=1"));
    std::ifstream current(dir / "shared.sav.v1.1");
    std::getline(current, line);
    CHECK_EQ(line, std::string("chapter=8"));
    std::getline(current, line);
    CHECK_EQ(line, std::string("broken"));
}

TEST(save_store_open_clears_previous_data) {
    namespace fs = std::filesystem;
    const fs::path dir = unit_scratch("saves-reopen");
    std::error_code ec;
    fs::remove_all(dir, ec);

    SaveStore store;
    CHECK(store.open(dir.string(), "alpha"));
    CHECK(store.set("k", "1"));
    // 复用同一个对象：再 open 必须从磁盘重新装载，不能叠加旧内容
    CHECK(store.open(dir.string(), "alpha"));
    CHECK_EQ(store.size(), size_t(1));
    CHECK_EQ(*store.get("k"), std::string("1"));
    // 换一张卡带：上一次的内容必须清空
    CHECK(store.open(dir.string(), "beta"));
    CHECK_EQ(store.size(), size_t(0));
    CHECK(!store.get("k").has_value());
    CHECK(store.set("k", "2"));
    CHECK_EQ(*store.get("k"), std::string("2"));
    // 旧卡带的档没有被污染
    SaveStore alpha;
    CHECK(alpha.open(dir.string(), "alpha"));
    CHECK_EQ(*alpha.get("k"), std::string("1"));

    fs::remove_all(dir, ec);
}

TEST(save_store_bounds_disk_input_and_recovers) {
    namespace fs = std::filesystem;
    const fs::path dir = unit_scratch("saves-bounds");
    std::error_code ec;
    fs::remove_all(dir, ec);
    fs::create_directories(dir);
    const auto file = dir / "oversize.sav";
    {
        std::ofstream out(file, std::ios::binary);
        out << "high=7\n";
        out.seekp(SaveStore::kMaxCodeChars / 2);
        out.put('x');
    }
    SaveStore store;
    CHECK(!store.open(dir.string(), "oversize"));
    CHECK(!store.writable());
    CHECK(!store.get("high"));
    CHECK(!store.set("high", "1"));
    CHECK_EQ(fs::file_size(file), SaveStore::kMaxCodeChars / 2 + 1);
    CHECK(!fs::exists(dir / "oversize.sav.v1"));
    CHECK(store.open(dir.string(), "healthy"));
    CHECK(store.set("high", "8"));
    fs::remove_all(dir, ec);
}

TEST(save_store_reads_legacy_text_format) {
    namespace fs = std::filesystem;
    const fs::path dir = unit_scratch("saves-legacy");
    std::error_code ec;
    fs::remove_all(dir, ec);
    fs::create_directories(dir, ec);
    {
        // 既有 .sav 格式：key=value 换行文本，Windows 行尾，可能夹坏行
        std::ofstream out(dir / "old.sav", std::ios::binary);
        out << "high=42\r\nbest=7\r\nbroken-line\r\na=b=c\r\n";
    }

    SaveStore store;
    CHECK(store.open(dir.string(), "old"));
    CHECK_EQ(store.size(), size_t(3));  // broken-line 没有 '='：忽略
    CHECK_EQ(*store.get("high"), std::string("42"));
    CHECK_EQ(*store.get("best"), std::string("7"));
    CHECK_EQ(*store.get("a"), std::string("b=c"));  // 值里可以带 '='

    // 首次打开即升级为 v2 容器：头部带版本/卡带 id/校验和，正文是 JSON；
    // 旧文件保留为 .v1 备份，升级失败也不会丢原档
    CHECK(store.set("best", "8"));
    std::ifstream in(dir / "old.sav", std::ios::binary);
    std::string text, line;
    std::getline(in, line);
    CHECK(line.rfind("PHOSPHOR-SAVE 2 old ", 0) == 0);
    while (std::getline(in, line)) text += line + "\n";
    in.close();
    CHECK(text.find("\"best\":\"8\"") != std::string::npos);
    CHECK(text.find("\"high\":\"42\"") != std::string::npos);

    std::ifstream backup(dir / "old.sav.v1", std::ios::binary);
    std::string legacy((std::istreambuf_iterator<char>(backup)),
                       std::istreambuf_iterator<char>());
    CHECK(legacy.find("best=7") != std::string::npos);
    CHECK(legacy.find("high=42") != std::string::npos);

    fs::remove_all(dir, ec);
}

TEST(save_store_rejects_corrupted_v2) {
    namespace fs = std::filesystem;
    const fs::path dir = unit_scratch("saves-corrupt");
    std::error_code ec;
    fs::remove_all(dir, ec);
    {
        SaveStore store;
        CHECK(store.open(dir.string(), "corrupt"));
        CHECK(store.set("best", "7"));
    }

    // 改掉正文里的一个字节：校验和不再匹配
    {
        std::ifstream in(dir / "corrupt.sav", std::ios::binary);
        std::string text((std::istreambuf_iterator<char>(in)),
                         std::istreambuf_iterator<char>());
        in.close();
        const size_t payload = text.find('\n');
        if (payload != std::string::npos && payload + 2 < text.size())
            text[payload + 2] = text[payload + 2] == 'a' ? 'b' : 'a';
        std::ofstream out(dir / "corrupt.sav", std::ios::binary | std::ios::trunc);
        out << text;
    }

    SaveStore store;
    CHECK(!store.open(dir.string(), "corrupt"));  // 校验失败：按不可读处理
    CHECK(!store.set("best", "9"));                // 只读：绝不覆盖未知内容
    fs::remove_all(dir, ec);
}

TEST(save_store_exact_limits_and_readonly) {
    namespace fs = std::filesystem;
    const fs::path dir = unit_scratch("saves-limits");
    std::error_code ec;
    fs::remove_all(dir, ec);

    SaveStore store;
    CHECK(store.open(dir.string(), "limits"));
    // 上限是"含"：恰好等于上限必须接受
    CHECK(store.set(std::string(SaveStore::kMaxKeyLength, 'k'),
                    std::string(SaveStore::kMaxValueLength, 'v')));
    CHECK(store.erase(std::string(SaveStore::kMaxKeyLength, 'k')));
    // 换行会破坏 key=value 行格式：键与值都拒绝
    CHECK(!store.set("a\nb", "x"));
    CHECK(!store.set("a", "x\ny"));

    // 存档目录位置被普通文件占住：open 只能只读，写入如实失败（不假装存下了）
    const fs::path not_a_dir = unit_scratch("saves-not-a-dir");
    fs::remove_all(not_a_dir, ec);
    {
        std::ofstream out(not_a_dir);
        out << "not a directory";
    }
    SaveStore blocked;
    CHECK(!blocked.open(not_a_dir.string(), "cart"));
    CHECK_EQ(blocked.size(), size_t(0));
    CHECK(!blocked.set("k", "v"));
    CHECK(!blocked.erase("k"));
    CHECK(!blocked.import_code("00"));
    CHECK(blocked.export_code().empty());

    // 已打开的存档：临时文件位置被目录占住 → 写失败，读到的仍是旧值
    CHECK(store.set("k", "v"));
    const fs::path tmp = dir / "limits.sav.tmp";
    CHECK(fs::create_directory(tmp, ec));
    CHECK(!store.set("k", "w"));
    CHECK_EQ(*store.get("k"), std::string("v"));
    fs::remove_all(tmp, ec);

    fs::remove_all(dir, ec);
    fs::remove_all(not_a_dir, ec);
}

TEST(save_store_readonly_target_rejects_write) {
#ifdef _WIN32
    // 只读文件属性在 Windows 上会让 rename 覆盖失败（POSIX 只检查目录权限，语义不同）
    namespace fs = std::filesystem;
    const fs::path dir = unit_scratch("saves-readonly-target");
    std::error_code ec;
    fs::remove_all(dir, ec);

    SaveStore store;
    CHECK(store.open(dir.string(), "ro"));
    CHECK(store.set("high", "1"));
    const fs::path target = dir / "ro.sav";
    fs::permissions(target, fs::perms::owner_read, ec);
    CHECK(!ec);

    CHECK(!store.set("high", "2"));                    // 旧档只读：写不进去
    CHECK_EQ(*store.get("high"), std::string("1"));    // 内存回滚到磁盘上的值

    fs::permissions(target, fs::perms::owner_all, ec);
    fs::remove_all(dir, ec);
#endif
}

} // namespace
