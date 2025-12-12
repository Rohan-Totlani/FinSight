import time

from src.scheduler import get_scheduler, schedule_summary


def test_scheduler_memory_job():
    sched = get_scheduler()

    def job(x):
        return x + 1

    run_time = __import__("datetime").time(0, 0)
    job_id = schedule_summary(sched, job, "daily", run_time, args=[1])
    assert job_id is not None
    # cleanup
    sched.remove_job(job_id)
    sched.shutdown(wait=False)
