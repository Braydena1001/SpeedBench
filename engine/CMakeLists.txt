
cmake_minimum_required(VERSION 3.20)

project(SpeedBenchEngine LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_executable(SpeedBenchEngine
    src/main.cpp
)

find_package(Threads REQUIRED)
target_link_libraries(SpeedBenchEngine PRIVATE Threads::Threads)

if(MSVC)
    target_compile_options(SpeedBenchEngine PRIVATE /O2)
else()
    target_compile_options(SpeedBenchEngine PRIVATE -O2)
endif()
