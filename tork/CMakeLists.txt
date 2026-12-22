# Measurement hosts for Tork. Built by bench.py into
# build/tork with the same Release configuration as the Luau hosts.
cmake_minimum_required(VERSION 3.16)
project(tork_bench_tork C)

# The Tork checkout (bench.py passes TORK_ROOT; by default, sibling ../tork).
if(NOT TORK_ROOT)
  set(TORK_ROOT ${CMAKE_CURRENT_SOURCE_DIR}/../../tork)
endif()
file(GLOB TORK_VM_SOURCES CONFIGURE_DEPENDS ${TORK_ROOT}/libtork/src/vm/*.c)

# Data-structure micro-benchmarks: Tork's internals, against Luau's.
add_executable(tork_micro micro.c ${TORK_VM_SOURCES})
set_target_properties(tork_micro PROPERTIES C_STANDARD 99 C_STANDARD_REQUIRED ON C_EXTENSIONS OFF)
target_include_directories(tork_micro PRIVATE ${TORK_ROOT}/libtork/include ${TORK_ROOT}/libtork/src/bytecode ${TORK_ROOT}/libtork/src/vm)
target_link_libraries(tork_micro PRIVATE m)

# All of libtork, as an embedding application uses it.
file(GLOB TORK_LIB_SOURCES CONFIGURE_DEPENDS ${TORK_ROOT}/libtork/src/lib/*.c)
file(GLOB TORK_COMPILER_SOURCES CONFIGURE_DEPENDS ${TORK_ROOT}/libtork/src/compiler/*.c)
add_library(tork_all STATIC ${TORK_VM_SOURCES} ${TORK_LIB_SOURCES} ${TORK_COMPILER_SOURCES})
set_target_properties(tork_all PROPERTIES C_STANDARD 99 C_STANDARD_REQUIRED ON C_EXTENSIONS OFF)
target_include_directories(tork_all PUBLIC ${TORK_ROOT}/libtork/include
  PRIVATE ${TORK_ROOT}/libtork/src/bytecode ${TORK_ROOT}/libtork/src/vm)

# Front-end benchmarks: Tork's lexer, parser and resolver, against Luau's.
add_executable(tork_front front.c)
set_target_properties(tork_front PROPERTIES C_STANDARD 99 C_STANDARD_REQUIRED ON C_EXTENSIONS OFF)
target_include_directories(tork_front PRIVATE ${TORK_ROOT}/libtork/src/bytecode ${TORK_ROOT}/libtork/src/compiler)
target_link_libraries(tork_front PRIVATE tork_all m)

# Optional Foundation and Logging for their workloads.
add_subdirectory(${TORK_ROOT}/batteries ${CMAKE_BINARY_DIR}/batteries)
get_property(TORK_BENCH_CHUNKS GLOBAL PROPERTY TORK_STDLIB_CHUNKS)
set_source_files_properties(${TORK_BENCH_CHUNKS} PROPERTIES GENERATED TRUE)
target_sources(tork_all PRIVATE ${TORK_BENCH_CHUNKS})
add_dependencies(tork_all tork_std_chunks)

# Workload host.
add_executable(tork_host host.c)
set_target_properties(tork_host PROPERTIES C_STANDARD 99 C_STANDARD_REQUIRED ON C_EXTENSIONS ON)
target_link_libraries(tork_host PRIVATE tork_foundation tork_math tork_concurrency tork_logging tork_all m)

