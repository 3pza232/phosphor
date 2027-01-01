# PHOSPHOR 构建定义
# 桌面程序使用 Windows MinGW-w64 预编译 GLFW。独立引擎不引入桌面依赖。
cmake_minimum_required(VERSION 3.28)
project(phosphor LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_C_STANDARD 11)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()

# --- 运行时自检（排查内存问题时用） ---
# 让越界访问在**现场**停下并报位置，而不是过一会儿表现为"堆已损坏"（分配器才发现）。
# 慢，不用于发行；默认关：
#   cmake --preset sanity
# 这两个开关属于 libstdc++ 与编译器本身，只对 GCC/Clang 有意义
option(PHOSPHOR_SANITY "启用容器边界断言与栈保护（排查内存问题）" OFF)
if(PHOSPHOR_SANITY AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
    add_compile_options(-D_GLIBCXX_ASSERTIONS -fstack-protector-all)
endif()

if(EMSCRIPTEN)
    # sol2 的类型信息会包含 lambda 的源码位置，导出的 Wasm 只保留相对路径。
    add_compile_options(-Oz -fexceptions "-ffile-prefix-map=${CMAKE_CURRENT_SOURCE_DIR}=.")
    add_compile_definitions(PHOS_OFFLINE=1 PHOS_COOPERATIVE_LOAD=1)
elseif(ANDROID)
    add_compile_definitions(PHOS_OFFLINE=1)
endif()

set(EXTERN ${CMAKE_CURRENT_SOURCE_DIR}/extern)

# --- Lua 5.4：静态库（排除解释器与编译器入口） ---
file(GLOB LUA_SOURCES ${EXTERN}/lua-5.4.2/src/*.c)
list(REMOVE_ITEM LUA_SOURCES
    ${EXTERN}/lua-5.4.2/src/lua.c
    ${EXTERN}/lua-5.4.2/src/luac.c)
add_library(lua STATIC ${LUA_SOURCES})
target_include_directories(lua PUBLIC ${EXTERN}/lua-5.4.2/src)

# --- miniz：zip 读取（.phos 卡带容器），3.x 拆分版需全部核心源文件 ---
add_library(miniz STATIC
    ${EXTERN}/miniz/miniz.c
    ${EXTERN}/miniz/miniz_zip.c
    ${EXTERN}/miniz/miniz_tdef.c
    ${EXTERN}/miniz/miniz_tinfl.c)
target_include_directories(miniz PUBLIC ${EXTERN}/miniz)

# --- phosphor 主机 ---
# WIN32：GUI 子系统（双击无控制台黑框）；CLI 输出由 main 中 AttachConsole 保留
file(GLOB_RECURSE PHOS_SOURCES CONFIGURE_DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/src/*.cpp)

# sol2 的安全检查是**全工程编译期策略**：必须在每个翻译单元里于包含 sol 之前定义，
# 所以集中在这里定义一次。散在各文件里容易漏——漏一处就少一份运行时检查，
# 而编译器不会提醒你漏了。
add_compile_definitions(SOL_ALL_SAFETIES_ON=1)
# 主机与测试共享同一组对象文件。底层目标不继承 Lua 和 OpenGL 的头文件搜索路径。
foreach(module IN ITEMS core ui)
    file(GLOB module_sources CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/src/${module}/*.cpp")
    list(REMOVE_ITEM PHOS_SOURCES ${module_sources})
    add_library(phos_${module} STATIC ${module_sources})
    target_include_directories(phos_${module} PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/src")
endforeach()
target_include_directories(phos_core PRIVATE ${EXTERN}/miniaudio)
target_link_libraries(phos_ui PUBLIC phos_core)
# 可嵌入的 Lua 卡带运行库，含 CPU 呈现。与桌面共用同一组编译单元。
set(PHOS_ENGINE_SOURCES ${PHOS_SOURCES})
list(FILTER PHOS_ENGINE_SOURCES INCLUDE REGEX "/src/(api/|cart/|storage/|engine/|net/|platform/socket[.]cpp|render/(font|screen_image)[.]cpp)")
if(EMSCRIPTEN OR ANDROID)
    list(FILTER PHOS_ENGINE_SOURCES EXCLUDE REGEX "/src/(net/|platform/socket[.]cpp)")
endif()
list(FILTER PHOS_SOURCES EXCLUDE REGEX "/src/(web|android)/")
list(REMOVE_ITEM PHOS_SOURCES ${PHOS_ENGINE_SOURCES})
add_library(phos_engine STATIC ${PHOS_ENGINE_SOURCES})
add_library(phos::engine ALIAS phos_engine)
# 在每种宿主中内嵌同一份 Lua 控件库。更新脚本会触发重新生成。
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS src/api/pixel_ui.lua)
file(READ "${CMAKE_CURRENT_SOURCE_DIR}/src/api/pixel_ui.lua" PHOS_PIXEL_UI)
configure_file(src/api/pixel_ui.in pixel_ui.inc @ONLY)
set_property(SOURCE src/api/ui_api.cpp APPEND PROPERTY INCLUDE_DIRECTORIES "${CMAKE_CURRENT_BINARY_DIR}")
target_compile_features(phos_engine PUBLIC cxx_std_17)
target_include_directories(phos_engine PRIVATE ${EXTERN}/stb ${EXTERN}/sol2)
target_link_libraries(phos_engine PUBLIC phos_ui PRIVATE lua miniz)
if(WIN32)
    target_link_libraries(phos_engine PRIVATE ws2_32)
endif()

# 父工程 add_subdirectory 时无需桌面依赖，也不向父工程同步内容包。
if(NOT PROJECT_IS_TOP_LEVEL)
    return()
endif()

if(ANDROID)
    add_library(phosphor-android SHARED src/android/entry.cpp)
    target_link_libraries(phosphor-android PRIVATE phos_engine jnigraphics log android)
    target_link_options(phosphor-android PRIVATE -Wl,--gc-sections -Wl,-z,max-page-size=16384)
    return()
endif()

# Web 只链接独立运行库。不编译桌面窗口、系统外壳和本地通信服务。
if(EMSCRIPTEN)
    add_executable(phosphor-web src/web/entry.cpp)
    # 小游戏按需单独链接，普通 Web 导出不承担额外构建开销。
    add_executable(phosphor-mini EXCLUDE_FROM_ALL src/web/entry.cpp)
    foreach(host IN ITEMS phosphor-web phosphor-mini)
        target_link_libraries(${host} PRIVATE phos_engine)
        target_link_options(${host} PRIVATE
            -Oz -fexceptions --no-entry -sMODULARIZE=1 -sEXPORT_NAME=PhosEngine
            -sENVIRONMENT=web -sALLOW_MEMORY_GROWTH=1 -sSTACK_SIZE=4194304
            -sEXPORTED_RUNTIME_METHODS=FS,ccall,UTF8ToString,HEAPU8)
    endforeach()
    target_compile_definitions(phosphor-mini PRIVATE PHOS_MINI=1)
    target_link_options(phosphor-mini PRIVATE -sTEXTDECODER=1 -sWASM_BIGINT=0 -sDYNAMIC_EXECUTION=0)
    return()
endif()

# 桌面程序与测试使用同一套静态运行库。只静态链接 libgcc 和 libstdc++
# 仍可能依赖 libwinpthread-1.dll，用户环境没有 MinGW 的 bin 目录。
if(MINGW)
    add_link_options(-static)
endif()

# --- glad：OpenGL 3.3 Core 函数加载 ---
add_library(glad STATIC ${EXTERN}/glad/src/glad.c)
target_include_directories(glad PUBLIC ${EXTERN}/glad/include)

# --- GLFW：预编译 MinGW 静态库 ---
add_library(glfw STATIC IMPORTED GLOBAL)
set_target_properties(glfw PROPERTIES
    IMPORTED_LOCATION ${EXTERN}/glfw-3.5.1.bin.WIN64/lib-mingw-w64/libglfw3.a
    INTERFACE_INCLUDE_DIRECTORIES ${EXTERN}/glfw-3.5.1.bin.WIN64/include)

# --- ImGui：调试台（核心 + GLFW/OpenGL3 后端） ---
set(IMGUI_DIR ${EXTERN}/imgui)
add_library(imgui STATIC
    ${IMGUI_DIR}/imgui.cpp
    ${IMGUI_DIR}/imgui_draw.cpp
    ${IMGUI_DIR}/imgui_tables.cpp
    ${IMGUI_DIR}/imgui_widgets.cpp
    ${IMGUI_DIR}/backends/imgui_impl_glfw.cpp
    ${IMGUI_DIR}/backends/imgui_impl_opengl3.cpp)
target_include_directories(imgui PUBLIC ${IMGUI_DIR} ${IMGUI_DIR}/backends)
target_link_libraries(imgui PUBLIC glfw)

file(GLOB shell_sources CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/src/shell/*.cpp")
list(REMOVE_ITEM PHOS_SOURCES ${shell_sources})
add_library(phos_shell STATIC ${shell_sources})
target_link_libraries(phos_shell PUBLIC phos_ui)

# 开发命令由 Shell 和独立 CLI 共用，CLI 只链接引擎与文件路径支持。
set(PHOS_COMMANDS src/cli/commands.cpp src/agent/cli.cpp src/devkit/cart_lint.cpp src/devkit/packer.cpp)
list(TRANSFORM PHOS_COMMANDS PREPEND "${CMAKE_CURRENT_SOURCE_DIR}/")
list(REMOVE_ITEM PHOS_SOURCES ${PHOS_COMMANDS} "${CMAKE_CURRENT_SOURCE_DIR}/src/cli/main.cpp")
add_library(phos_commands STATIC ${PHOS_COMMANDS})
target_include_directories(phos_commands PRIVATE ${EXTERN}/sol2)
target_link_libraries(phos_commands PUBLIC phos::engine PRIVATE miniz lua)
add_executable(phosphor-cli src/cli/main.cpp src/platform/paths.cpp)
target_link_libraries(phosphor-cli PRIVATE phos_commands)

# 窗口、输入、GL 呈现由两个桌面入口共用。单游戏程序不链接 shell、控制台和内容管理。
set(PHOS_DESKTOP_SOURCES
    src/platform/window.cpp src/platform/paths.cpp
    src/render/renderer.cpp src/render/shader.cpp src/render/present.cpp)
list(TRANSFORM PHOS_DESKTOP_SOURCES PREPEND "${CMAKE_CURRENT_SOURCE_DIR}/")
list(REMOVE_ITEM PHOS_SOURCES ${PHOS_DESKTOP_SOURCES} "${CMAKE_CURRENT_SOURCE_DIR}/src/player/main.cpp")
add_library(phos_desktop STATIC ${PHOS_DESKTOP_SOURCES})
target_include_directories(phos_desktop PRIVATE ${EXTERN}/stb)
target_link_libraries(phos_desktop PUBLIC phos_engine PRIVATE glad glfw opengl32 gdi32 user32 shell32 imm32)
add_executable(phosphor-player WIN32 src/player/main.cpp)
target_link_libraries(phosphor-player PRIVATE phos_desktop)
# 游戏调试包保留控制台和 Player 调试符号。引擎库与正式包共用，保持相同的模拟逻辑。
add_executable(phosphor-player-debug src/player/main.cpp)
target_link_libraries(phosphor-player-debug PRIVATE phos_desktop)
target_compile_definitions(phosphor-player-debug PRIVATE PHOS_DEBUG_PLAYER=1)
if(MINGW)
    target_compile_options(phosphor-player-debug PRIVATE -Og -g1 -UNDEBUG "-ffile-prefix-map=${CMAKE_SOURCE_DIR}=.")
endif()

add_executable(phosphor-shell WIN32 ${PHOS_SOURCES})
target_include_directories(phosphor-shell PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}/src
    ${EXTERN}/stb
    ${EXTERN}/sol2
    ${EXTERN}/miniaudio)
target_link_libraries(phosphor-shell PRIVATE phos_commands phos_desktop phos_shell glad glfw lua miniz imgui opengl32 gdi32 user32 shell32)
# 控制通道使用 Winsock，输入法开关使用 IMM32（均仅 Windows）
if(WIN32)
    target_link_libraries(phosphor-shell PRIVATE ws2_32 imm32)
endif()

# --- Windows 可执行文件资源：exe 图标 + 版本信息 ---
# 窗口图标（glfwSetWindowIcon，运行时读 theme/icon/）与 exe 图标是**两件事**：
# Explorer / 任务栏给 exe 显示的图标是**链接期嵌入的 Win32 资源**，只能用 .rc 烘焙。
# .ico 由 `python tools/make_icon.py` 从那张 jpg 生成、随源码提交（构建不依赖 Python）。
# 版本号从 version.hpp 解析，保持单一真源；非 Windows 平台跳过（图标随平台而异）。
if(WIN32)
    enable_language(RC)
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS src/core/version.hpp)
    set(PHOS_ICON_FILE "${CMAKE_CURRENT_SOURCE_DIR}/package/theme/icon/phos_icon.ico")
    file(STRINGS "${CMAKE_CURRENT_SOURCE_DIR}/src/core/version.hpp" PHOS_VERSION_LINE
         REGEX "kVersion[ \t]*=")
    string(REGEX MATCH "[0-9]+\\.[0-9]+\\.[0-9]+" PHOS_VERSION "${PHOS_VERSION_LINE}")
    if(NOT PHOS_VERSION)
        set(PHOS_VERSION "0.0.0")
    endif()
    string(REPLACE "." "," PHOS_VERSION_COMMA "${PHOS_VERSION}")
    set(PHOS_VERSION_COMMA "${PHOS_VERSION_COMMA},0")  # VERSIONINFO 的 FILEVERSION 要四段
    set(PHOS_PROGRAM "phosphor-player")
    configure_file("${CMAKE_CURRENT_SOURCE_DIR}/tools/phos_icon.rc.in"
                   "${CMAKE_BINARY_DIR}/phos_icon.rc" @ONLY)
    target_sources(phosphor-player PRIVATE "${CMAKE_BINARY_DIR}/phos_icon.rc")
    target_sources(phosphor-player-debug PRIVATE "${CMAKE_BINARY_DIR}/phos_icon.rc")
    set(PHOS_PROGRAM "phosphor-shell")
    set(PHOS_ICON_FILE "${CMAKE_CURRENT_SOURCE_DIR}/package/theme/icon/phosphor-shell.ico")
    configure_file("${CMAKE_CURRENT_SOURCE_DIR}/tools/phos_icon.rc.in"
                   "${CMAKE_BINARY_DIR}/shell_icon.rc" @ONLY)
    target_sources(phosphor-shell PRIVATE "${CMAKE_BINARY_DIR}/shell_icon.rc")

    # 桌面命令也需要程序清单，避免 CLI 的路径编码取决于用户的系统代码页。
    foreach(entry IN ITEMS phosphor-cli phosphor-mcp)
        set(PHOS_PROGRAM "${entry}")
        configure_file(tools/phos_icon.rc.in "${entry}.rc" @ONLY)
    endforeach()
    target_sources(phosphor-cli PRIVATE "${CMAKE_BINARY_DIR}/phosphor-cli.rc")

    # 安装版只保留两个小入口。开发用的单文件 Editor 仍可由 package_editor.py 构建。
    add_executable(phosphor-mcp tools/windows/launcher.cpp "${CMAKE_BINARY_DIR}/phosphor-mcp.rc")
    add_executable(editor-entry WIN32 tools/windows/launcher.cpp)
    target_compile_definitions(editor-entry PRIVATE PHOS_EDITOR)
    set(PHOS_PROGRAM "phosphor-editor")
    set(PHOS_ICON_FILE "${CMAKE_CURRENT_SOURCE_DIR}/tools/art/phosphor-editor.ico")
    configure_file(tools/phos_icon.rc.in editor_icon.rc @ONLY)
    target_sources(editor-entry PRIVATE "${CMAKE_BINARY_DIR}/editor_icon.rc")
    foreach(entry IN ITEMS phosphor-mcp editor-entry)
        target_include_directories(${entry} PRIVATE src)
    endforeach()

    # 仅移除交付程序中的静态符号表。开发库、测试和带调试信息的配置保留符号。
    if(MINGW AND NOT PHOSPHOR_SANITY)
        foreach(entry IN ITEMS phosphor-player phosphor-shell phosphor-cli phosphor-mcp editor-entry)
            target_link_options(${entry} PRIVATE "$<$<CONFIG:Release>:-s>")
        endforeach()
    endif()
endif()

# --- 纯逻辑单元测试：不依赖 GL / GLFW / Lua，可无窗口、无显卡运行 ---
# 只编译"纯逻辑"那一批源文件（颜色/文本/配置/色板/主题/表面…），直接编进测试可执行文件；
# 与主机共享同一份源码，所以测的就是真代码。
# **默认关闭**：build/ 同时充当发行目录，不该混进测试产物（做卡带也用它不上下面的东西）。
# 改 src/ 要跑单元门禁（run_checks 的 unit 项）时显式打开：
#   cmake -DPHOSPHOR_BUILD_TESTS=ON ..
option(PHOSPHOR_BUILD_TESTS "构建纯逻辑单元测试（手动配置默认关，预设开启）" OFF)
if(PHOSPHOR_BUILD_TESTS)
    add_executable(phosphor-tests
        tests/main.cpp
        tests/test_core.cpp
        tests/test_saves.cpp
        tests/test_graphics.cpp
        tests/test_world.cpp
        tests/test_ui.cpp
        tests/test_shell_ui.cpp
        src/app/save_catalog.cpp
        src/pack/builtin.cpp
        src/storage/save_store.cpp
        src/storage/cart_files.cpp)
    target_include_directories(phosphor-tests PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
    # 符号表：崩溃时 gdb 能指到行；不改变优化级别（测的是 Release 代码）
    if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
        target_compile_options(phosphor-tests PRIVATE -g)
    endif()
    target_link_libraries(phosphor-tests PRIVATE phos_shell miniz)  # .phos 容器读取（cart_files）
    add_executable(phosphor-engine-tests tests/engine_smoke.cpp tests/session_soak.cpp)
    target_link_libraries(phosphor-engine-tests PRIVATE phos::engine)
    if(WIN32)
        target_link_libraries(phosphor-engine-tests PRIVATE psapi)
    endif()
    enable_testing()
    add_test(NAME phosphor-engine COMMAND phosphor-engine-tests)
    add_test(NAME phosphor-sessions COMMAND phosphor-engine-tests --soak "${CMAKE_CURRENT_SOURCE_DIR}/tests/soak" 12)
    add_test(NAME phosphor-unit COMMAND phosphor-tests)
endif()

# --- 程序包组装：exe + package/ 骨架 ---
# 每次构建都把**面向用户/作者**的内容同步到构建目录：package/（卡带 / devkit / 主题 /
# mods / saves）与 docs/（发行文档）。引擎实现文档（docs/engine/）不进发行包。
# 合并式复制的规则与告警见 tools/sync_package.cmake
add_custom_target(assemble_package ALL
    COMMAND ${CMAKE_COMMAND}
        -DSRC=${CMAKE_CURRENT_SOURCE_DIR}/package
        -DDOCS=${CMAKE_CURRENT_SOURCE_DIR}/docs
        -DDEST=$<TARGET_FILE_DIR:phosphor-cli>
        -P ${CMAKE_CURRENT_SOURCE_DIR}/tools/sync_package.cmake
    COMMENT "同步 PHOSPHOR 运行包（真实文件，可直接发包）")
# Agent 和 Editor 共享开发命令及播放器，开发单卡时无需构建游戏机外壳。
add_custom_target(phosphor-sdk)
add_dependencies(phosphor-sdk assemble_package phosphor-cli phosphor-player phosphor-player-debug)
