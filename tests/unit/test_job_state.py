import pytest

from chatbot_rag.models import JobStatus, require_job_transition


def test_pending_job_can_start() -> None:
    require_job_transition(JobStatus.PENDING, JobStatus.PROCESSING)


def test_completed_job_cannot_restart() -> None:
    with pytest.raises(ValueError, match="completed -> processing"):
        require_job_transition(JobStatus.COMPLETED, JobStatus.PROCESSING)
