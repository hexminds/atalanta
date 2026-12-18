#ifndef ATALANTA_OPTS_H
#define ATALANTA_OPTS_H

typedef enum {
    ATALANTA_CMD_NONE = 0,
    ATALANTA_CMD_HELP,
    ATALANTA_CMD_VERSION,
    ATALANTA_CMD_GREET,
    ATALANTA_CMD_INVALID
} AtalantaCommand;

typedef struct {
    AtalantaCommand command;
    const char *greet_name;
    /* Human-readable reason for ATALANTA_CMD_INVALID; NULL otherwise. */
    const char *error;
    /* Offending argv entry to append to the reason, or NULL. */
    const char *error_arg;
} AtalantaOptions;

/*
 * Parses the command line. The returned structure points into argv and owns
 * nothing; the caller must not free anything.
 */
AtalantaOptions atalanta_opts_parse(int argc, char **argv);

#endif
