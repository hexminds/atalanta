#ifndef ATALANTA_TEST_H
#define ATALANTA_TEST_H

#include <stdio.h>
#include <string.h>

static int atalanta_test_checks;
static int atalanta_test_failures;

#define CHECK(cond)                                                        \
    do {                                                                   \
        ++atalanta_test_checks;                                            \
        if (!(cond)) {                                                     \
            ++atalanta_test_failures;                                      \
            printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);         \
        }                                                                  \
    } while (0)

#define CHECK_STR_EQ(actual, expected)                                     \
    do {                                                                   \
        const char *actual_ = (actual);                                    \
        const char *expected_ = (expected);                                \
        ++atalanta_test_checks;                                            \
        if (actual_ == NULL || strcmp(actual_, expected_) != 0) {          \
            ++atalanta_test_failures;                                      \
            printf("FAIL %s:%d: expected \"%s\", got \"%s\"\n", __FILE__,  \
                   __LINE__, expected_, actual_ != NULL ? actual_ : "(null)"); \
        }                                                                  \
    } while (0)

#define TEST_REPORT()                                                      \
    (printf("%d checks, %d failures\n", atalanta_test_checks,              \
            atalanta_test_failures),                                       \
     atalanta_test_failures == 0 ? 0 : 1)

#endif
