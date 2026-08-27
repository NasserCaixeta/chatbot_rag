from chatbot_rag.celery_app import celery_app
from chatbot_rag.db import SessionFactory
from chatbot_rag.jobs.service import pending_jobs_for_reconciliation, task_name_for
from chatbot_rag.worker_runtime import run_async_task


async def _reconcile() -> int:
    async with SessionFactory() as session:
        jobs = await pending_jobs_for_reconciliation(session)
    for job in jobs:
        celery_app.send_task(task_name_for(job.type), args=[str(job.id)])
    return len(jobs)


@celery_app.task(name="chatbot_rag.jobs.tasks.reconcile")
def reconcile() -> int:
    return run_async_task(_reconcile())
