"""Stage/clear a saved DPAPI credential in trusted WSL controller storage only."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmarks.real_compare import credentials  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=Path(".lsr/launcher/config.toml"))
    parser.add_argument("--distribution", default="RathFlow-Local")
    parser.add_argument("--clear", action="store_true")
    args = parser.parse_args()
    prefix = ["wsl", "-d", args.distribution, "--exec", "sh", "-c"]
    if args.clear:
        subprocess.run(
            [*prefix, "rm -f /run/lsr-evaluation/provider.key"],
            check=True,
            capture_output=True,
            timeout=30,
        )
        print(json.dumps({"credential_cleared": True}))
        return
    with credentials(args.config) as config:
        secret = os.environ[config.llm.api_key_env]
        environment = dict(os.environ)
        environment.pop(config.llm.api_key_env, None)
        script = "umask 077; mkdir -p /run/lsr-evaluation; chmod 700 /run/lsr-evaluation; cat > /run/lsr-evaluation/provider.key; chmod 600 /run/lsr-evaluation/provider.key"
        result = subprocess.run(
            [*prefix, script],
            input=secret.encode(),
            env=environment,
            capture_output=True,
            timeout=30,
        )
        if result.returncode:
            raise SystemExit("Trusted-controller credential staging failed; no secret was printed")
        print(
            json.dumps(
                {"credential_staged": True, "model": config.llm.model, "secret_printed": False}
            )
        )


if __name__ == "__main__":
    main()
