import os
import threading
import time


def _seconds_until_next_run(hours=(8, 13, 20)):
    # run at 08:00, 13:00, 20:00 server time
    from datetime import datetime, timedelta
    now = datetime.now()
    candidates = []
    for h in hours:
        cand = now.replace(hour=h, minute=0, second=0, microsecond=0)
        if cand <= now:
            cand = cand + timedelta(days=1)
        candidates.append(cand)
    nxt = min(candidates)
    return max(30, int((nxt - now).total_seconds())), nxt


def _loop():
    from django.core.management import call_command
    # small startup delay
    time.sleep(20)
    while True:
        try:
            call_command('generate_ai_post')
        except Exception:
            pass
        sleep_s, _ = _seconds_until_next_run()
        time.sleep(sleep_s)


def start_scheduler():
    if os.environ.get('AI_SCHEDULER_STARTED') == '1':
        return
    os.environ['AI_SCHEDULER_STARTED'] = '1'
    t = threading.Thread(target=_loop, daemon=True, name='ai-post-scheduler')
    t.start()
