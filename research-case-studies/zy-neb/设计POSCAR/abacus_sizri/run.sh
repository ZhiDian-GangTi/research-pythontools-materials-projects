#!/bin/bash
set -e
ABACUS_BIN=${ABACUS_BIN:-abacus}
$ABACUS_BIN > run.log 2>&1
