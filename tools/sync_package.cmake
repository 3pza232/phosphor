# 把 package/ 与 docs/ 同步到构建目录（由 assemble_package 目标在每次构建时调用）
#
#   cmake -DSRC=<package> -DDOCS=<docs，可选> -DDEST=<构建目录> -P tools/sync_package.cmake
#
# 只同步**面向用户/作者的**内容与文档：package/（卡带/主题/模板/mods）与 docs/。
# **引擎实现文档（docs/engine/）永远不进发行包**——它只给读 src/ 的人看。
#
# build/ 是本机运行目录，所以用"合并式复制"：真实文件（不用目录联接，
# 否则拷到别人机器就是死链）、只补不删（`--new` 就地建的卡带不会被抹掉）、逐文件
# （好让"就地改过的那一份"能单独跳过）。
# .phos_sync_stamp 按相对路径的 SHA-256 记录上次写入的内容摘要。
# 本地改动持续保留，直至用户将其合回源码，或移走运行副本让下次构建重新生成。
cmake_minimum_required(VERSION 3.28)
if(NOT DEFINED SRC OR NOT DEFINED DEST)
    message(FATAL_ERROR "sync_package.cmake 需要 -DSRC=<package> -DDEST=<构建目录>")
endif()
file(MAKE_DIRECTORY "${DEST}")
set(stamp "${DEST}/.phos_sync_stamp")
if(EXISTS "${stamp}")
    file(STRINGS "${stamp}" entries)
    foreach(entry IN LISTS entries)
        if(entry MATCHES "^([0-9a-f]+) ([0-9a-f]+)$")
            set("previous_${CMAKE_MATCH_1}" "${CMAKE_MATCH_2}")
        endif()
    endforeach()
endif()

function(sync_file source relative)
    set(target "${DEST}/${relative}")
    string(SHA256 key "${relative}")
    file(SHA256 "${source}" expected)
    if(EXISTS "${target}")
        file(SHA256 "${target}" actual)
        if(NOT actual STREQUAL expected AND NOT actual STREQUAL "${previous_${key}}")
            message(WARNING "保留本地改动或未知来源的副本 ${target}。请比对 ${source}，合并改动或移走副本后重建。")
            if(DEFINED previous_${key})
                set_property(GLOBAL APPEND_STRING PROPERTY sync_entries "${key} ${previous_${key}}\n")
            endif()
            return()
        endif()
    endif()
    get_filename_component(parent "${target}" DIRECTORY)
    file(MAKE_DIRECTORY "${parent}")
    file(COPY_FILE "${source}" "${target}" ONLY_IF_DIFFERENT)
    set_property(GLOBAL APPEND_STRING PROPERTY sync_entries "${key} ${expected}\n")
endfunction()

foreach(sub IN ITEMS carts devkit theme mods saves docs)
    set(dir "${SRC}/${sub}")
    if(sub STREQUAL "docs")
        if(NOT DEFINED DOCS)
            continue()
        endif()
        set(dir "${DOCS}")
    endif()
    file(GLOB_RECURSE files LIST_DIRECTORIES false RELATIVE "${dir}" "${dir}/*")
    foreach(rel IN LISTS files)
        if("${sub}/${rel}" MATCHES "^(carts/[^/]+|devkit/examples/[^/]+|devkit/template)/build/")
            continue()
        endif()
        if(sub STREQUAL "docs" AND rel MATCHES "^engine/")
            continue()
        endif()
        if(sub STREQUAL "carts" AND rel MATCHES
           "(^|/)(dev|[.]git|[.]gitignore|[.]gitattributes|[.]phosphor|[.]mcp[.]json|[.]vscode|[.]idea|__pycache__|AGENTS[.]md)(/|$)")
            continue()
        endif()
        sync_file("${dir}/${rel}" "${sub}/${rel}")
    endforeach()
endforeach()
sync_file("${CMAKE_CURRENT_LIST_DIR}/phos.py" "devkit/phos.py")
file(GLOB stray RELATIVE "${SRC}" "${SRC}/*.txt" "${SRC}/*.md")
foreach(rel IN LISTS stray)
    sync_file("${SRC}/${rel}" "${rel}")
endforeach()

file(MAKE_DIRECTORY "${DEST}/saves" "${DEST}/mods")
get_property(entries GLOBAL PROPERTY sync_entries)
file(WRITE "${stamp}.tmp" "${entries}")
file(RENAME "${stamp}.tmp" "${stamp}")
