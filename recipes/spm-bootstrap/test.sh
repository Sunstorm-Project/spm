#!/bin/sh
# spm-bootstrap/test.sh — runs on the Solaris 7 VM after pkgadd of SSTspmbs.
# Exit 0 = pass; non-zero = fail.

set -e
SST_PREFIX="${SST_PREFIX:-/opt/sst}"
SPM=${SST_PREFIX}/bin/spm-bootstrap

[ -x "$SPM" ] || { echo "FAIL: $SPM not executable"; exit 1; }

file "$SPM" | grep -qi sparc \
    || { echo "FAIL: $SPM is not SPARC ELF: $(file $SPM)"; exit 1; }

# spm CLI should respond to --help (or some equivalent).  This proves
# the binary launches without crashing on missing openssl.so via dlopen.
"$SPM" --help >/dev/null 2>&1 \
    || "$SPM" -h >/dev/null 2>&1 \
    || { echo "FAIL: $SPM did not respond to --help/-h"; exit 1; }

echo "PASS: spm-bootstrap CLI responsive"
