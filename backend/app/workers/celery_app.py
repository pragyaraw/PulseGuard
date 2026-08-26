from celery import Celery

from app.config import get_settings

settings = get_settings()

celery_app = Celery("pulseguard", broker=settings.redis_url, backend=settings.redis_url, include=["app.workers.tasks"])
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    # Free hosting tiers give away request/response "web services" but not
    # continuously-running "background workers" -- that's a paid feature on
    # every platform we checked (Render, Railway, Fly.io alike). Rather than
    # require a paid worker dyno just to run this demo, CELERY_EAGER lets a
    # single web service execute tasks inline: .delay().get() calls the task
    # function directly in-process, no broker round trip, no separate worker.
    # Same detection/simulation code either way -- this only changes how the
    # call gets dispatched. Leave it unset for local Docker Compose, where a
    # real worker container is cheap to run.
    task_always_eager=settings.celery_eager,
    task_eager_propagates=settings.celery_eager,
)
