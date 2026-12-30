cmake_minimum_required (VERSION 3.8)

project("GigaLearnBot")

file(GLOB_RECURSE FILES_SRC "src/*.cpp" "src/*.h" "src/*.hpp")
add_executable(GigaLearnBot ${FILES_SRC})

# Set C++ version to 20
set_target_properties(GigaLearnBot PROPERTIES LINKER_LANGUAGE CXX)
set_target_properties(GigaLearnBot PROPERTIES CXX_STANDARD 20)

# Make sure GigaLearnCPP is going to build in the same directory as us
# Otherwise, we won't be able to import it at runtime
set(LIBRARY_OUTPUT_PATH "${CMAKE_BINARY_DIR}")
set(EXECUTABLE_OUTPUT_PATH "${CMAKE_BINARY_DIR}")

# Include RLGymSim_PPO
add_subdirectory(GigaLearnCPP)
target_link_libraries(GigaLearnBot GigaLearnCPP)

# Include RLBot
add_subdirectory(RLBotCPP)
target_link_libraries(GigaLearnBot RLBotCPP)

find_package(Torch REQUIRED)
add_library(V3PolicyRunner SHARED policy_runner/V3PolicyRunner.cpp)
target_compile_features(V3PolicyRunner PRIVATE cxx_std_20)
target_include_directories(V3PolicyRunner PRIVATE
  "${CMAKE_SOURCE_DIR}/GigaLearnCPP/RLGymCPP/src"
  "${CMAKE_SOURCE_DIR}/GigaLearnCPP/libsrc/json"
  "${CMAKE_SOURCE_DIR}/../RocketSim-v3-src/v3_bridge/include")
target_link_libraries(V3PolicyRunner PRIVATE RLGymCPP ${TORCH_LIBRARIES})
target_compile_definitions(V3PolicyRunner PRIVATE V3_POLICY_EXPORTS)
add_custom_command(TARGET GigaLearnBot POST_BUILD
  COMMAND ${CMAKE_COMMAND} -E copy_if_different
  "${CMAKE_SOURCE_DIR}/../RocketSim-v3-src/target/release/v3_bridge.dll"
  $<TARGET_FILE_DIR:GigaLearnBot>)
