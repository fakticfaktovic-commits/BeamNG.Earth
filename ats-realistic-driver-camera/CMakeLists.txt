cmake_minimum_required(VERSION 3.16)
project(RealLifeCamera VERSION 0.2.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_library(camera_motion STATIC src/core/CameraMotion.cpp)
set_target_properties(camera_motion PROPERTIES POSITION_INDEPENDENT_CODE ON)
target_include_directories(camera_motion PUBLIC src)

if(MSVC)
  target_compile_options(camera_motion PRIVATE /W4 /permissive-)
else()
  target_compile_options(camera_motion PRIVATE -Wall -Wextra -Wpedantic -Wconversion)
endif()

# SPF plugin adapter. The vendored headers are the public SPF API contract;
# no MotionCab implementation code is linked or copied.
add_library(ats_realistic_driver_camera SHARED src/plugin/SpfPlugin.cpp)
target_include_directories(ats_realistic_driver_camera PRIVATE
  src
  third_party/spf_api
)
target_link_libraries(ats_realistic_driver_camera PRIVATE camera_motion)
set_target_properties(ats_realistic_driver_camera PROPERTIES
  OUTPUT_NAME "ATSRealisticDriverCamera"
  CXX_VISIBILITY_PRESET hidden
  VISIBILITY_INLINES_HIDDEN YES
)
if(MSVC)
  target_compile_options(ats_realistic_driver_camera PRIVATE /W4 /permissive-)
else()
  target_compile_options(ats_realistic_driver_camera PRIVATE -Wall -Wextra -Wpedantic -Wconversion)
endif()

option(REALIFE_BUILD_TESTS "Build deterministic core tests" ON)
if(REALIFE_BUILD_TESTS)
  enable_testing()
  add_executable(camera_motion_tests tests/test_camera_motion.cpp)
  target_link_libraries(camera_motion_tests PRIVATE camera_motion)
  add_test(NAME camera_motion_tests COMMAND camera_motion_tests)
endif()
