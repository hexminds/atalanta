#include "test.h"
#include "core.h"

int main(void) {
    char buf[32];
    size_t len;

    len = atalanta_greet("Ada", buf, sizeof buf);
    CHECK(len == 11);
    CHECK_STR_EQ(buf, "Hello, Ada.");

    /* "Hello, Ada." is 11 characters and needs 12 bytes including the terminator. */
    CHECK(atalanta_greet("Ada", buf, 11) == (size_t)-1);
    CHECK(atalanta_greet("Ada", buf, 12) == 11);

    CHECK(atalanta_greet(NULL, buf, sizeof buf) == (size_t)-1);
    CHECK(atalanta_greet("Ada", NULL, sizeof buf) == (size_t)-1);
    CHECK(atalanta_greet("Ada", buf, 0) == (size_t)-1);

    return TEST_REPORT();
}
