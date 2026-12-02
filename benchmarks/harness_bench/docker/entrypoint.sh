#!/bin/sh
set -eu
exec python -P -m benchmarks.harness_bench.oci_entry
