from chatbot_rag.celery_app import celery_app


@celery_app.task(name="chatbot_rag.documents.tasks.ingest_document")
def ingest_document(job_id: str) -> str:
    return job_id


@celery_app.task(name="chatbot_rag.documents.tasks.remove_document")
def remove_document(job_id: str) -> str:
    return job_id

