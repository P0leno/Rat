cmake_minimum_required(VERSION 3.16)
project(Remka VERSION 3.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY ${CMAKE_SOURCE_DIR}/build)

# ==============================================================
# Core Agent (mig.exe)
# ==============================================================
add_executable(mig src/agent.cpp)
target_link_libraries(mig PRIVATE
    ws2_32 winhttp advapi32 shlwapi shell32 bcrypt
)
set_target_properties(mig PROPERTIES OUTPUT_NAME "mig")

# ==============================================================
# Executor Module (powershell.exe)
# ==============================================================
add_executable(powershell_exe src/executor.cpp)
target_link_libraries(powershell_exe PRIVATE ws2_32)
set_target_properties(powershell_exe PROPERTIES OUTPUT_NAME "powershell")

# ==============================================================
# Broadcast Module (net.exe)
# ==============================================================
add_executable(net_exe src/streamer.cpp)
target_link_libraries(net_exe PRIVATE ws2_32 winhttp shlwapi)
set_target_properties(net_exe PROPERTIES OUTPUT_NAME "net")

# ==============================================================
# Collector Module (dllhost.exe)
# ==============================================================
add_executable(dllhost src/collector.cpp)
target_link_libraries(dllhost PRIVATE ws2_32 shlwapi)
set_target_properties(dllhost PROPERTIES OUTPUT_NAME "dllhost")

# ==============================================================
# Capture Module (dasHost.exe)
# ==============================================================
add_executable(dasHost src/media.cpp)
target_link_libraries(dasHost PRIVATE gdi32 gdiplus ole32 shlwapi)
set_target_properties(dasHost PROPERTIES OUTPUT_NAME "dasHost")

# ==============================================================
# Notify Module (svchost.exe)
# ==============================================================
add_executable(svchost_exe src/misc.cpp)
target_link_libraries(svchost_exe PRIVATE ole32 shell32 winmm)
set_target_properties(svchost_exe PROPERTIES OUTPUT_NAME "svchost")

# ==============================================================
# Release Build Flags
# ==============================================================
if(CMAKE_BUILD_TYPE STREQUAL "Release")
    add_definitions(-DRELEASE_BUILD)
    
    if(MSVC)
        set_target_properties(mig powershell_exe net_exe dllhost dasHost svchost_exe
            PROPERTIES LINK_FLAGS "/SUBSYSTEM:WINDOWS /ENTRY:mainCRTStartup"
        )
    else()
        set(CMAKE_EXE_LINKER_FLAGS "${CMAKE_EXE_LINKER_FLAGS} -mwindows")
    endif()
endif()

# ==============================================================
# Deploy to bot/agents
# ==============================================================
add_custom_target(deploy ALL
    COMMAND ${CMAKE_COMMAND} -E copy_if_different
        $<TARGET_FILE:mig>
        $<TARGET_FILE:powershell_exe>
        $<TARGET_FILE:net_exe>
        $<TARGET_FILE:dllhost>
        $<TARGET_FILE:dasHost>
        $<TARGET_FILE:svchost_exe>
        ${CMAKE_SOURCE_DIR}/../bot/agents/
    DEPENDS mig powershell_exe net_exe dllhost dasHost svchost_exe
    COMMENT "Deploying Remka modules to bot/agents/"
)
