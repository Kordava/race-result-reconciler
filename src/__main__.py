"""Reconcile timer readings and judge marks in a finite race-event replay."""

import argparse
import csv
import heapq
import json
from pathlib import Path

SOURCES = ("timer", "judge")


class Reconciler:
    """Track partial results independently and close each race at most once."""

    def __init__(self, wait):
        """Start with no races and the configured deadline interval."""
        self.wait = wait
        self.pending = {}
        self.deadlines = []
        self.results = []
        self.closed = set()

    def finalize(self, race, instant):
        """Emit one result with explicit missing parts and remember the closed race."""
        parts = self.pending.pop(race)
        missing = [source for source in SOURCES if source not in parts]
        self.results.append({"race": race, "complete": not missing, "missing": missing,
                             "timer_ms": parts.get("timer"), "judge": parts.get("judge"),
                             "finalized_at_second": instant})
        self.closed.add(race)

    def expire(self, now):
        """Emit any waiting results whose deadline has been reached."""
        while self.deadlines and self.deadlines[0][0] <= now:
            deadline, race = heapq.heappop(self.deadlines)
            if race in self.pending:
                self.finalize(race, deadline)

    def accept(self, now, race, source, value):
        """Add one source value before the race deadline if it is still open."""
        self.expire(now)
        if race in self.closed:
            return
        if race not in self.pending:
            heapq.heappush(self.deadlines, (now + self.wait, race))
            self.pending[race] = {}
        parts = self.pending[race]
        parts.setdefault(source, value)
        if len(parts) == len(SOURCES):
            self.finalize(race, now)


def replay(path, wait):
    """Read the recorded event stream and emit the remaining deadlines at EOF."""
    reconciler = Reconciler(wait)
    last = -1
    with path.open(encoding="utf-8", newline="") as stream:
        rows = csv.DictReader(stream)
        if rows.fieldnames != ["second", "race", "source", "value"]:
            raise ValueError("expected second,race,source,value CSV header")
        for line, row in enumerate(rows, 2):
            try:
                now, race, source, value = int(row["second"]), row["race"], row["source"], row["value"]
                if now < 0 or now < last or not race or source not in SOURCES or not value or None in row:
                    raise ValueError
                if source == "timer":
                    value = int(value)
                    if value < 0:
                        raise ValueError
            except (TypeError, ValueError) as error:
                raise ValueError(f"line {line}: invalid or out-of-order race event") from error
            reconciler.accept(now, race, source, value)
            last = now
    reconciler.expire(last + wait)
    return reconciler.results


def main():
    """Reconcile a synthetic CSV using a positive deadline in seconds."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("events", type=Path)
    parser.add_argument("--wait", type=int, default=4)
    args = parser.parse_args()
    if args.wait <= 0:
        parser.error("wait must be positive")
    try:
        results = replay(args.events, args.wait)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    print(json.dumps(results, sort_keys=True))


if __name__ == "__main__":
    main()
