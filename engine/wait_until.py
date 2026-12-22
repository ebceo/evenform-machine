"""Sleep until the publishing time. GitHub starts scheduled jobs late, so the job starts early and waits."""
import datetime as dt
import time

from common import CFG, now

h, m = map(int, CFG["publish_time"].split(":"))
target = now().replace(hour=h, minute=m, second=5, microsecond=0)
left = (target - now()).total_seconds()
if 0 < left < 4 * 3600:
    print(f"Waiting {left / 60:.0f} minutes, until {target:%H:%M} Rome time")
    time.sleep(left)
