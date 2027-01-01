# Copyright (c) 2026 Hexminds Technology Co., Ltd.
# SPDX-License-Identifier: Apache-2.0

cmake_minimum_required(VERSION 3.21)
project(atalanta VERSION 0.1.0 LANGUAGES NONE)

enable_testing()
add_subdirectory(tests)

# Auto-configure local git hooks (TC-032) so every clone on Windows, Linux, or
# macOS gets .githooks/pre-commit activated on first CMake configure without
# adding external dependencies (INV-05, INV-08). Uses EXISTS on .git so both
# standard clones and git worktrees (where .git is a file) work. Never
# overwrites an existing custom core.hooksPath; skipped in CI or when opted out.
option(ATALANTA_INSTALL_GIT_HOOKS
    "Configure local git core.hooksPath to .githooks during CMake configure" ON)
if(ATALANTA_INSTALL_GIT_HOOKS
   AND NOT DEFINED ENV{CI}
   AND EXISTS "${PROJECT_SOURCE_DIR}/.git")
    find_package(Git QUIET)
    if(Git_FOUND)
        execute_process(
            COMMAND "${GIT_EXECUTABLE}" config --local --get core.hooksPath
            WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}"
            OUTPUT_VARIABLE _atalanta_hooks_path
            OUTPUT_STRIP_TRAILING_WHITESPACE
            ERROR_QUIET
        )
        if(_atalanta_hooks_path STREQUAL "")
            execute_process(
                COMMAND "${GIT_EXECUTABLE}" config --local core.hooksPath .githooks
                WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}"
                RESULT_VARIABLE _atalanta_hooks_rc
            )
            if(_atalanta_hooks_rc EQUAL 0)
                message(STATUS "Configured git core.hooksPath = .githooks")
            endif()
        elseif(NOT _atalanta_hooks_path STREQUAL ".githooks")
            message(STATUS
                "git core.hooksPath is already set to '${_atalanta_hooks_path}'; "
                "leaving unchanged (expected '.githooks')")
        endif()
    endif()
endif()
