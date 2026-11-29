cmake_minimum_required(VERSION 3.20)
project(slh_h7 C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)

enable_testing()

set(CORE_SRC
    core/src/slh_can.c
    core/src/slh_fault.c
    core/src/slh_supervisor.c
    core/src/slh_winch.c
    core/src/slh_params.c)

add_library(slh_core STATIC ${CORE_SRC})
target_include_directories(slh_core PUBLIC core/inc)
target_link_libraries(slh_core PUBLIC m)

# host 单元测试
add_executable(slh_core_test test/test_core.c)
target_link_libraries(slh_core_test PRIVATE slh_core)
add_test(NAME core COMMAND slh_core_test)

# 目标固件：仅在提供 ARM 工具链时构建
if(CMAKE_CROSSCOMPILING AND CMAKE_C_COMPILER MATCHES "arm-none-eabi")
    add_library(slh_firmware_obj OBJECT
        app/src/app_main.c app/src/app_tasks.c
        bsp/src/bsp_fdcan.c bsp/src/bsp_io.c bsp/src/bsp_flash.c)
    target_compile_options(slh_firmware_obj PRIVATE
        -mcpu=cortex-m7 -mthumb -mfpu=fpv5-d16 -mfloat-abi=hard -O2 -Wall)
    target_include_directories(slh_firmware_obj PRIVATE
        app/inc bsp/inc board ${CMAKE_SOURCE_DIR}/../Core/Inc)
endif()
