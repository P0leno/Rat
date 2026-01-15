cmake_minimum_required(VERSION 3.15)
project(RatAgent VERSION 2.2 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Windows-only project
if(NOT WIN32)
    message(FATAL_ERROR "This project is Windows-only")
endif()

add_executable(agent agent.cpp)

# Link Windows libraries
target_link_libraries(agent PRIVATE
    ws2_32
    winhttp
    ole32
    oleaut32
    gdi32
    gdiplus
    shlwapi
    advapi32
    crypt32
    bcrypt
    shell32
    uuid
    psapi
)

# Hide console window in Release
if(CMAKE_BUILD_TYPE STREQUAL "Release")
    set_target_properties(agent PROPERTIES WIN32_EXECUTABLE TRUE)
endif()

# Compiler flags
if(MSVC)
    target_compile_options(agent PRIVATE /W3 /O2)
else()
    target_compile_options(agent PRIVATE -Wall -O2 -static)
    target_link_options(agent PRIVATE -static -static-libgcc -static-libstdc++)
endif()
