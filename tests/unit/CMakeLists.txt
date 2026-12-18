add_executable(test_core test_core.c)
target_link_libraries(test_core PRIVATE atalanta_core)
add_test(NAME test_core COMMAND test_core)

add_executable(test_opts test_opts.c)
target_link_libraries(test_opts PRIVATE atalanta_core)
add_test(NAME test_opts COMMAND test_opts)
