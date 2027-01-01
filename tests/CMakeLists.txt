# Copyright (c) 2026 Hexminds Technology Co., Ltd.
# SPDX-License-Identifier: Apache-2.0

# Document and quality gates. They are pure Python 3 standard-library scripts; when no
# interpreter is found the gates are not registered and the hook remains the only entry.
find_package(Python3 COMPONENTS Interpreter QUIET)
if(Python3_Interpreter_FOUND)
    add_test(NAME check_docs
        COMMAND ${Python3_EXECUTABLE}
                ${PROJECT_SOURCE_DIR}/tools/check_docs.py --selftest)

    add_test(NAME test_docs_sync
        COMMAND ${Python3_EXECUTABLE}
                ${PROJECT_SOURCE_DIR}/tools/gen_test_docs.py --check)

    add_test(NAME doc_version_check
        COMMAND ${Python3_EXECUTABLE}
                ${PROJECT_SOURCE_DIR}/tools/doc_version.py --check)

    add_test(NAME ai_index_check
        COMMAND ${Python3_EXECUTABLE}
                ${PROJECT_SOURCE_DIR}/tools/gen_ai_index.py --check)

    add_test(NAME context_budget
        COMMAND ${Python3_EXECUTABLE}
                ${PROJECT_SOURCE_DIR}/tools/check_context_budget.py)

    add_test(NAME context_map_check
        COMMAND ${Python3_EXECUTABLE}
                ${PROJECT_SOURCE_DIR}/tools/gen_context_map.py --check)

else()
    message(STATUS "Python3 not found: documentation gates are not registered")
endif()
