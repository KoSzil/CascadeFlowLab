#!/usr/bin/env bash
set -eo pipefail
# OpenFOAM's environment script is a shell environment initializer and may
# legitimately inspect optional unset variables, so do not enable `set -u`
# before sourcing it.
# shellcheck disable=SC1091
source /opt/openfoam14/etc/bashrc
exec "$@"
