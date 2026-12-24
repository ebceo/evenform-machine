"""Sleep until the next posting time. GitHub starts scheduled jobs late, so the job starts early and waits."""
import datetime as dt
import time

from common import CFG, now


def seconds_left(at, times):
    """0 when a posting time has just passed: the job was late, so go at once."""
    slots = [at.replace(hour=int(t[:2]), minute=int(t[3:]), second=5, microsecond=0) for t in sorted(times)]
    if any(dt.timedelta(0) <= at - s < dt.timedelta(hours=1) for s in slots):
        return 0
    left = next(((s - at).total_seconds() for s in slots if s > at), 0)
    return left if left < 3.75 * 3600 else 0


if __name__ == "__main__":
    left = seconds_left(now(), CFG["post_times"])
    print(f"Waiting {left / 60:.0f} minutes")
    time.sleep(left)
