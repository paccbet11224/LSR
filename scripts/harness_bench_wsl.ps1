# Headless entry point for the frozen D:-backed Linux evaluation workspace.
# All arguments are forwarded as individual native arguments, never shell code.
& wsl.exe -d RathFlow-Local --cd /opt/lsr-evaluation/workspace --exec /opt/lsr-evaluation/venv/bin/python -m benchmarks.harness_bench @args
exit $LASTEXITCODE
