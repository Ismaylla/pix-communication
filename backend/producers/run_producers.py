"""Convenience launcher: starts multiple bank producers in parallel processes.

Usage:
    python -m producers.run_producers
    python -m producers.run_producers --banks BankA BankB BankC
"""
from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
from pathlib import Path

DEFAULT_BANKS = ["BankA", "BankB", "BankC"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run multiple bank producers")
    parser.add_argument("--banks", nargs="+", default=DEFAULT_BANKS)
    parser.add_argument("--min-delay", type=float, default=1.0)
    parser.add_argument("--max-delay", type=float, default=5.0)
    args = parser.parse_args()

    backend_dir = Path(__file__).resolve().parent.parent
    processes: list[subprocess.Popen] = []

    print(f"Starting {len(args.banks)} producers: {', '.join(args.banks)}")
    try:
        for bank in args.banks:
            cmd = [
                sys.executable,
                "-m",
                "producers.bank_producer",
                "--bank",
                bank,
                "--banks",
                *args.banks,
                "--min-delay",
                str(args.min_delay),
                "--max-delay",
                str(args.max_delay),
            ]
            proc = subprocess.Popen(cmd, cwd=str(backend_dir), env=os.environ.copy())
            processes.append(proc)

        # Wait until any child exits or a signal arrives.
        for proc in processes:
            proc.wait()
    except KeyboardInterrupt:
        print("\nShutting down producers...")
    finally:
        for proc in processes:
            if proc.poll() is None:
                try:
                    proc.send_signal(signal.SIGINT)
                except Exception:
                    proc.terminate()
        for proc in processes:
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()


if __name__ == "__main__":
    main()
