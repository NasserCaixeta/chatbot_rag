from celery import Celery

from chatbot_rag.config import get_settings

settings = get_settings()
celery_app = Celery(
    "chatbot_rag",
    broker=settings.redis_broker_url,
    include=["chatbot_rag.jobs.tasks", "chatbot_rag.documents.tasks", "chatbot_rag.rag.tasks"],
)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_routes={
        "chatbot_rag.rag.tasks.*": {"queue": "chat"},
        "chatbot_rag.documents.tasks.*": {"queue": "ingestion"},
    },
    beat_schedule={
        "reconcile-pending-jobs": {
            "task": "chatbot_rag.jobs.tasks.reconcile",
            "schedule": 60.0,
        }
    },
)
