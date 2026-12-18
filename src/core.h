#ifndef ATALANTA_CORE_H
#define ATALANTA_CORE_H

#include <stddef.h>

/*
 * Writes the greeting "Hello, <name>." into buf and returns its length
 * (excluding the terminating NUL). Returns (size_t)-1 when name or buf is
 * NULL, when cap is 0, or when the result does not fit in the buffer.
 * The function performs no allocation and no I/O.
 */
size_t atalanta_greet(const char *name, char *buf, size_t cap);

#endif
