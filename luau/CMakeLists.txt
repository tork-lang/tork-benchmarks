# Measurement host for the Luau reference. Built by bench.py
# into build/bench/luau; never part of Tork.
cmake_minimum_required(VERSION 3.16)
project(tork_bench_luau CXX)

# The CLI is the reference for `tork run`.
set(LUAU_BUILD_CLI ON CACHE BOOL "" FORCE)
set(LUAU_BUILD_TESTS OFF CACHE BOOL "" FORCE)
# Luau 0.741's source, in src/ (not tracked).
add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/src
  ${CMAKE_CURRENT_BINARY_DIR}/luau)
# Errors through setjmp/longjmp, as Tork and Lua raise them, instead of C++
# exceptions: a supported Luau configuration (its own build uses it for C
# hosts), and its fastest error path. PUBLIC, so the CLI and the hosts agree with the VM.
target_compile_definitions(Luau.VM PUBLIC LUA_USE_LONGJMP=1)

add_executable(luau_host host.cpp)
set_target_properties(luau_host PROPERTIES CXX_STANDARD 17)
target_link_libraries(luau_host PRIVATE Luau.VM Luau.Compiler)

# Native codegen host (Luau.CodeGen): separate binary so luau_host VM gate stays untouched.
add_executable(luau_native_host host.cpp)
set_target_properties(luau_native_host PROPERTIES CXX_STANDARD 17)
target_compile_definitions(luau_native_host PRIVATE LUAU_BENCH_NATIVE=1)
target_link_libraries(luau_native_host PRIVATE Luau.VM Luau.Compiler Luau.CodeGen)

# Data-structure micro-benchmarks: uses Luau's internal headers on purpose,
# to compare with Tork's internals at equal footing.
add_executable(luau_micro micro.cpp)
set_target_properties(luau_micro PROPERTIES CXX_STANDARD 17)
target_link_libraries(luau_micro PRIVATE Luau.VM Luau.VM.Internals)

# Front-end benchmarks: Luau's lexer and parser.
add_executable(luau_front front.cpp)
set_target_properties(luau_front PROPERTIES CXX_STANDARD 17)
target_link_libraries(luau_front PRIVATE Luau.Ast)
