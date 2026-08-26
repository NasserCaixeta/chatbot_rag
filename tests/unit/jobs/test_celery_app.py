from chatbot_rag.celery_app import celery_app


def test_current_celery_task_modules_can_be_imported() -> None:
    celery_app.loader.import_default_modules()
