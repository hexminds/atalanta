#include "core.h"
#include "opts.h"

#include <stdio.h>

#ifndef ATALANTA_VERSION
#define ATALANTA_VERSION "0.0.0"
#endif

static void print_usage(FILE *out) {
    fprintf(out, "usage: atalanta <command> [options]\n");
    fprintf(out, "\n");
    fprintf(out, "commands:\n");
    fprintf(out, "  greet <name>   print a greeting (placeholder command)\n");
    fprintf(out, "\n");
    fprintf(out, "options:\n");
    fprintf(out, "  -h, --help     show this help and exit\n");
    fprintf(out, "  -V, --version  show the version and exit\n");
}

int main(int argc, char **argv) {
    AtalantaOptions opts = atalanta_opts_parse(argc, argv);

    switch (opts.command) {
    case ATALANTA_CMD_HELP:
        print_usage(stdout);
        return 0;

    case ATALANTA_CMD_VERSION:
        printf("atalanta %s\n", ATALANTA_VERSION);
        return 0;

    case ATALANTA_CMD_GREET: {
        char buf[128];
        size_t len = atalanta_greet(opts.greet_name, buf, sizeof buf);
        if (len == (size_t)-1) {
            fprintf(stderr, "atalanta: the name is too long\n");
            return 2;
        }
        printf("%s\n", buf);
        return 0;
    }

    case ATALANTA_CMD_NONE:
    case ATALANTA_CMD_INVALID:
    default:
        if (opts.error_arg != NULL) {
            fprintf(stderr, "atalanta: %s: %s\n", opts.error, opts.error_arg);
        } else {
            const char *reason = opts.error != NULL ? opts.error : "invalid command line";
            fprintf(stderr, "atalanta: %s\n", reason);
        }
        print_usage(stderr);
        return 2;
    }
}
