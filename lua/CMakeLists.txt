# Measurement hosts for Lua 5.5. Built by bench.py into build/bench/lua.
cmake_minimum_required(VERSION 3.16)
project(tork_bench_lua C)

# Lua 5.5.1's source, in src/ (not tracked), built as its makefile does
# (-O2, C99) without the test library.
set(LUA_SRC ${CMAKE_CURRENT_SOURCE_DIR}/src)
set(LUA_CORE lapi lcode lctype ldebug ldo ldump lfunc lgc llex lmem lobject lopcodes lparser
             lstate lstring ltable ltm lundump lvm lzio)
set(LUA_LIBS lauxlib lbaselib ldblib liolib lmathlib loslib ltablib lstrlib lutf8lib loadlib lcorolib linit)
set(LUA_SOURCES)
foreach(f ${LUA_CORE} ${LUA_LIBS})
  list(APPEND LUA_SOURCES ${LUA_SRC}/${f}.c)
endforeach()

add_library(lua_static STATIC ${LUA_SOURCES})
set_target_properties(lua_static PROPERTIES OUTPUT_NAME lua C_STANDARD 99)
# LUA_USE_MACOSX without readline, which the REPL alone needs.
target_compile_definitions(lua_static PUBLIC LUA_USE_POSIX LUA_USE_DLOPEN)
target_compile_options(lua_static PRIVATE -O2)
target_include_directories(lua_static PUBLIC ${LUA_SRC})

# The lua command, for --embed's hello world and modules.
add_executable(lua ${LUA_SRC}/lua.c)
target_link_libraries(lua PRIVATE lua_static m)

# Workload host.
add_executable(lua_host host.c)
set_target_properties(lua_host PROPERTIES C_STANDARD 99)
target_link_libraries(lua_host PRIVATE lua_static m)

# Data-structure micro-benchmarks: Lua's internals.
add_executable(lua_micro micro.c)
set_target_properties(lua_micro PROPERTIES C_STANDARD 99)
target_link_libraries(lua_micro PRIVATE lua_static m)

# Front-end benchmarks: Lua's lexer and parser.
add_executable(lua_front front.c)
set_target_properties(lua_front PROPERTIES C_STANDARD 99)
target_link_libraries(lua_front PRIVATE lua_static m)
