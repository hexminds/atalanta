#include "opts.h"

#include <string.h>

static void fail(AtalantaOptions *opts, const char *reason, const char *arg) {
    opts->command = ATALANTA_CMD_INVALID;
    opts->error = reason;
    opts->error_arg = arg;
}

static int matches(const char *arg, const char *short_name, const char *long_name) {
    if (short_name != NULL && strcmp(arg, short_name) == 0) {
        return 1;
    }
    if (long_name != NULL && strcmp(arg, long_name) == 0) {
        return 1;
    }
    return 0;
}

AtalantaOptions atalanta_opts_parse(int argc, char **argv) {
    AtalantaOptions opts;
    const char *arg;

    opts.command = ATALANTA_CMD_NONE;
    opts.greet_name = NULL;
    opts.error = NULL;
    opts.error_arg = NULL;

    if (argc <= 1) {
        opts.command = ATALANTA_CMD_HELP;
        return opts;
    }

    arg = argv[1];

    if (matches(arg, "-h", "--help")) {
        if (argc > 2) {
            fail(&opts, "unexpected argument after --help", argv[2]);
            return opts;
        }
        opts.command = ATALANTA_CMD_HELP;
        return opts;
    }

    if (matches(arg, "-V", "--version")) {
        if (argc > 2) {
            fail(&opts, "unexpected argument after --version", argv[2]);
            return opts;
        }
        opts.command = ATALANTA_CMD_VERSION;
        return opts;
    }

    if (strcmp(arg, "greet") == 0) {
        if (argc < 3) {
            fail(&opts, "greet requires a name", NULL);
            return opts;
        }
        if (argc > 3) {
            fail(&opts, "unexpected argument after the greeting name", argv[3]);
            return opts;
        }
        opts.command = ATALANTA_CMD_GREET;
        opts.greet_name = argv[2];
        return opts;
    }

    if (arg[0] == '-') {
        fail(&opts, "unknown option", arg);
    } else {
        fail(&opts, "unknown command", arg);
    }
    return opts;
}
