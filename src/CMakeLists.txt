add_library(atalanta_core STATIC
    core.c
    opts.c
)
target_include_directories(atalanta_core PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}
    ${PROJECT_SOURCE_DIR}/include
)

add_executable(atalanta main.c)
target_link_libraries(atalanta PRIVATE atalanta_core)
target_compile_definitions(atalanta PRIVATE ATALANTA_VERSION="${PROJECT_VERSION}")

# Standalone binary on platforms that support static linking; macOS keeps the default.
if(NOT MSVC AND NOT APPLE)
    target_link_options(atalanta PRIVATE -static)
endif()

set_target_properties(atalanta PROPERTIES
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin"
    RUNTIME_OUTPUT_DIRECTORY_DEBUG "${CMAKE_BINARY_DIR}/bin/Debug"
    RUNTIME_OUTPUT_DIRECTORY_RELEASE "${CMAKE_BINARY_DIR}/bin/Release"
    RUNTIME_OUTPUT_DIRECTORY_RELWITHDEBINFO "${CMAKE_BINARY_DIR}/bin/RelWithDebInfo"
    RUNTIME_OUTPUT_DIRECTORY_MINSIZEREL "${CMAKE_BINARY_DIR}/bin/MinSizeRel")

# Convenience copy: build/bin/atalanta is the most recently built executable.
add_custom_command(TARGET atalanta POST_BUILD
    COMMAND ${CMAKE_COMMAND} -E copy_if_different
        "$<TARGET_FILE:atalanta>"
        "${CMAKE_BINARY_DIR}/bin/atalanta${CMAKE_EXECUTABLE_SUFFIX}"
    VERBATIM)
