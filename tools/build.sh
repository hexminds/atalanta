#!/bin/sh
# Local build helper. CMake remains the authoritative entry point.
#
# Usage:
#   tools/build.sh [-c debug|release|both] [--test] [-j N]
#
# Debug uses build/, Release uses build-release/ so single-config generators keep
# both configurations. Multi-config generators ignore CMAKE_BUILD_TYPE and select the
# configuration at build time.

set -eu

cfg="debug"
run_tests=0
jobs=""

while [ $# -gt 0 ]; do
    case "$1" in
        -c|--config)
            cfg="$2"
            shift 2
            ;;
        --test)
            run_tests=1
            shift
            ;;
        -j)
            jobs="$2"
            shift 2
            ;;
        -h|--help)
            sed -n '2,9p' "$0"
            exit 0
            ;;
        *)
            echo "build.sh: unknown argument: $1" >&2
            exit 2
            ;;
    esac
done

case "$cfg" in
    debug|release|both) ;;
    *)
        echo "build.sh: config must be debug, release or both" >&2
        exit 2
        ;;
esac

build_one() {
    name="$1"
    dir="$2"
    label="$3"
    cmake -S . -B "$dir" -DCMAKE_BUILD_TYPE="$name"
    if [ -n "$jobs" ]; then
        cmake --build "$dir" --config "$name" -j "$jobs"
    else
        cmake --build "$dir" --config "$name"
    fi
    if [ "$run_tests" -eq 1 ]; then
        if [ -n "$jobs" ]; then
            ctest --test-dir "$dir" -C "$name" -j "$jobs" --output-on-failure
        else
            ctest --test-dir "$dir" -C "$name" --output-on-failure
        fi
    fi
    echo "build.sh: $label done"
}

if [ "$cfg" = "debug" ] || [ "$cfg" = "both" ]; then
    build_one Debug build debug
fi
if [ "$cfg" = "release" ] || [ "$cfg" = "both" ]; then
    build_one Release build-release release
fi
