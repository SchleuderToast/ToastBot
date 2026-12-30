cmake_minimum_required (VERSION 3.8)

project("RLGymCPP")

# Add all headers and code files
file(GLOB_RECURSE FILES_SRC "src/*.cpp" "src/*.h")
add_library(RLGymCPP STATIC ${FILES_SRC})
target_include_directories(RLGymCPP PUBLIC "src/")

# Set C++ version to 20
set_target_properties(RLGymCPP PROPERTIES LINKER_LANGUAGE CXX)
set_target_properties(RLGymCPP PROPERTIES CXX_STANDARD 20)

# Include RocketSim
add_subdirectory("RocketSim")
target_link_libraries(RLGymCPP RocketSim)

# Rust RocketSim v3 C ABI. Build it with `cargo build --release -p v3_bridge` first.
set(V3_BRIDGE_ROOT "${PROJECT_SOURCE_DIR}/../../../RocketSim-v3-src/v3_bridge")
set(V3_BRIDGE_LIB "${PROJECT_SOURCE_DIR}/../../../RocketSim-v3-src/target/release/v3_bridge.dll.lib")
target_include_directories(RLGymCPP PUBLIC "${V3_BRIDGE_ROOT}/include")
target_link_libraries(RLGymCPP "${V3_BRIDGE_LIB}")

# Include thread pool library (https://github.com/DeveloperPaul123/thread-pool)
target_include_directories(RLGymCPP PUBLIC "thread_pool")
