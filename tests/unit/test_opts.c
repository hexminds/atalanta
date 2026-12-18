#include "test.h"
#include "opts.h"

int main(void) {
    char *help[] = {"atalanta", "--help"};
    char *version[] = {"atalanta", "--version"};
    char *greet[] = {"atalanta", "greet", "Ada"};
    char *missing[] = {"atalanta", "greet"};
    char *unknown[] = {"atalanta", "--bogus"};
    char *command[] = {"atalanta", "bogus"};
    char *extra_greet[] = {"atalanta", "greet", "Ada", "Bob"};
    char *extra_option[] = {"atalanta", "--help", "Ada"};
    char *none[] = {"atalanta"};
    AtalantaOptions opts;

    opts = atalanta_opts_parse(2, help);
    CHECK(opts.command == ATALANTA_CMD_HELP);
    CHECK(opts.error == NULL);

    opts = atalanta_opts_parse(2, version);
    CHECK(opts.command == ATALANTA_CMD_VERSION);

    opts = atalanta_opts_parse(3, greet);
    CHECK(opts.command == ATALANTA_CMD_GREET);
    CHECK_STR_EQ(opts.greet_name, "Ada");

    opts = atalanta_opts_parse(2, missing);
    CHECK(opts.command == ATALANTA_CMD_INVALID);
    CHECK_STR_EQ(opts.error, "greet requires a name");
    CHECK(opts.error_arg == NULL);

    opts = atalanta_opts_parse(2, unknown);
    CHECK(opts.command == ATALANTA_CMD_INVALID);
    CHECK_STR_EQ(opts.error, "unknown option");
    CHECK_STR_EQ(opts.error_arg, "--bogus");

    opts = atalanta_opts_parse(2, command);
    CHECK(opts.command == ATALANTA_CMD_INVALID);
    CHECK_STR_EQ(opts.error, "unknown command");
    CHECK_STR_EQ(opts.error_arg, "bogus");

    opts = atalanta_opts_parse(4, extra_greet);
    CHECK(opts.command == ATALANTA_CMD_INVALID);
    CHECK_STR_EQ(opts.error, "unexpected argument after the greeting name");
    CHECK_STR_EQ(opts.error_arg, "Bob");

    opts = atalanta_opts_parse(3, extra_option);
    CHECK(opts.command == ATALANTA_CMD_INVALID);
    CHECK_STR_EQ(opts.error, "unexpected argument after --help");
    CHECK_STR_EQ(opts.error_arg, "Ada");

    opts = atalanta_opts_parse(1, none);
    CHECK(opts.command == ATALANTA_CMD_HELP);

    return TEST_REPORT();
}
