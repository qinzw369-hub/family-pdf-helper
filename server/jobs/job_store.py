from datetime import datetime
from threading import Lock
from uuid import uuid4


_jobs = {}
_lock = Lock()


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def create_job(source_path):
    job_id = uuid4().hex
    timestamp = _now()
    job = {
        "job_id": job_id,
        "status": "pending",
        "progress": 0,
        "source_path": str(source_path),
        "output_path": "",
        "engine": "",
        "pdf_url": "",
        "filename": "",
        "file_size": 0,
        "error": "",
        "warning": "",
        "created_at": timestamp,
        "updated_at": timestamp,
    }
    with _lock:
        _jobs[job_id] = job
    return job.copy()


def get_job(job_id):
    with _lock:
        job = _jobs.get(job_id)
        return job.copy() if job else None


def update_job(job_id, **changes):
    with _lock:
        job = _jobs.get(job_id)
        if not job:
            return None
        job.update(changes)
        job["updated_at"] = _now()
        return job.copy()

