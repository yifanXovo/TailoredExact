"""Run the two-step review with local committed data, Python 3.11+ and Git."""
import argparse
from pathlib import Path

import compare
import derive
import read_carrier


if __name__ == '__main__':
    assert __debug__, 'Python assertions must be enabled'
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('scratch', type=Path, help='new scratch directory outside this checkout')
    args = cli.parse_args()
    work = args.scratch.resolve()
    work.mkdir(parents=True, exist_ok=False)
    cache = work/'subset.zip'
    results = work/'results'
    read_carrier.prepare(cache)
    derive.run(cache,results)
    compare.reconcile(cache,results)
    print('Review output in', results)
