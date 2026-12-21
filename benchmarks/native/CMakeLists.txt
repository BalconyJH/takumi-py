cmake_minimum_required(VERSION 3.20)
project(litehtml_bench LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)

include(FetchContent)
find_package(PkgConfig REQUIRED)

pkg_check_modules(CAIRO REQUIRED IMPORTED_TARGET cairo)
pkg_check_modules(PANGOCAIRO REQUIRED IMPORTED_TARGET pangocairo)
pkg_check_modules(FONTCONFIG REQUIRED IMPORTED_TARGET fontconfig)

set(LITEHTML_BUILD_TESTING OFF CACHE BOOL "" FORCE)
set(BUILD_TESTING OFF CACHE BOOL "" FORCE)

FetchContent_Declare(
  litehtml
  GIT_REPOSITORY https://github.com/litehtml/litehtml.git
  GIT_TAG v0.10
  GIT_SHALLOW TRUE
)
FetchContent_MakeAvailable(litehtml)

set(LH_CONTAINERS "${litehtml_SOURCE_DIR}/containers")

add_library(litehtml_bench SHARED
  litehtml_bench.cpp
  "${LH_CONTAINERS}/cairo/container_cairo.cpp"
  "${LH_CONTAINERS}/cairo/cairo_borders.cpp"
  "${LH_CONTAINERS}/cairo/cairo_color.cpp"
  "${LH_CONTAINERS}/cairo/cairo_gradient.cpp"
  "${LH_CONTAINERS}/cairo_pango/container_cairo_pango.cpp"
)

target_include_directories(litehtml_bench PRIVATE
  "${litehtml_SOURCE_DIR}/include"
  "${LH_CONTAINERS}/cairo"
  "${LH_CONTAINERS}/cairo_pango"
)

target_link_libraries(litehtml_bench PRIVATE
  litehtml
  PkgConfig::CAIRO
  PkgConfig::PANGOCAIRO
  PkgConfig::FONTCONFIG
)
