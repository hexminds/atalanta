#include "core.h"

#include <stdio.h>

size_t atalanta_greet(const char *name, char *buf, size_t cap) {
    int written;

    if (name == NULL || buf == NULL || cap == 0) {
        return (size_t)-1;
    }

    written = snprintf(buf, cap, "Hello, %s.", name);
    if (written < 0 || (size_t)written >= cap) {
        return (size_t)-1;
    }

    return (size_t)written;
}
