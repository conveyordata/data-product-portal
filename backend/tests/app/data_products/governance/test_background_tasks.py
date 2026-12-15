import asyncio
from datetime import date, timedelta
from threading import Event
from unittest.mock import patch

import pytest
from sqlalchemy import func, select

from app.data_products.governance import background_tasks
from app.data_products.governance.background_tasks import (
    LOCK_KEY,
    GovernanceLockLost,
    run_daily_assessments,
)
from app.data_products.governance.model import (
    GovernanceEvaluation,
    GovernanceEvaluationFailure,
    GovernanceRun,
)
from app.data_products.governance.service import GovernanceAssessmentService
from tests import engine
from tests.factories import DataProductFactory

pytestmark = pytest.mark.commits
TODAY = date(2026, 12, 15)


@pytest.fixture(autouse=True)
def use_test_engine():
    with patch.object(background_tasks, "engine", engine):
        yield


def test_daily_run__one_run_per_day_across_restarts(session):
    product = DataProductFactory()
    run_daily_assessments(TODAY, Event())
    run_daily_assessments(TODAY, Event())
    run_daily_assessments(TODAY + timedelta(days=1), Event())
    session.expire_all()

    runs = session.scalars(
        select(GovernanceRun).order_by(GovernanceRun.scheduled_for)
    ).all()
    assert [run.status for run in runs] == ["completed", "completed"]
    assert {run.scheduled_for for run in runs} == {TODAY, TODAY + timedelta(days=1)}
    assert session.scalars(select(GovernanceEvaluation.data_product_id)).all() == [
        product.id,
        product.id,
    ]


def test_daily_run__another_worker_holds_lock(session):
    DataProductFactory()
    with engine.connect() as other:
        other.execute(select(func.pg_advisory_lock(LOCK_KEY, 0)))
        run_daily_assessments(TODAY, Event())
        other.execute(select(func.pg_advisory_unlock(LOCK_KEY, 0)))

    assert session.scalars(select(GovernanceRun)).all() == []


def test_daily_run__failure_preserves_previous_score_and_continues(session):
    failed, successful = sorted(
        [DataProductFactory(), DataProductFactory()], key=lambda product: product.id
    )
    run_daily_assessments(TODAY, Event())
    original = GovernanceAssessmentService.save

    def save(service, run_id, assessment):
        result = original(service, run_id, assessment)
        if assessment.data_product_id == failed.id:
            raise ValueError("failure")
        return result

    with patch.object(GovernanceAssessmentService, "save", save):
        run_daily_assessments(TODAY + timedelta(days=1), Event())
    session.expire_all()
    runs = session.scalars(
        select(GovernanceRun).order_by(GovernanceRun.scheduled_for)
    ).all()
    assert [run.status for run in runs] == ["completed", "failed"]
    results = session.scalars(
        select(GovernanceEvaluation).where(GovernanceEvaluation.run_id == runs[1].id)
    ).all()
    failure = session.get(GovernanceEvaluationFailure, (runs[1].id, failed.id))
    assert [result.data_product_id for result in results] == [successful.id]
    assert failure.error_type == "ValueError"
    assert session.scalar(
        select(GovernanceEvaluation.id).where(
            GovernanceEvaluation.run_id == runs[0].id,
            GovernanceEvaluation.data_product_id == failed.id,
        )
    )


def test_daily_run__interrupted_run_is_not_repeated_until_next_day(session):
    products = [DataProductFactory(), DataProductFactory()]
    stop = Event()
    original = GovernanceAssessmentService.assess

    def assess(service, product_id):
        result = original(service, product_id)
        stop.set()
        return result

    with patch.object(GovernanceAssessmentService, "assess", assess):
        run_daily_assessments(TODAY, stop)
    run_daily_assessments(TODAY, Event())
    run_daily_assessments(TODAY + timedelta(days=1), Event())
    session.expire_all()

    runs = session.scalars(
        select(GovernanceRun).order_by(GovernanceRun.scheduled_for)
    ).all()
    assert [run.status for run in runs] == ["interrupted", "completed"]
    assert (
        len(
            session.scalars(
                select(GovernanceEvaluation).where(
                    GovernanceEvaluation.run_id == runs[0].id
                )
            ).all()
        )
        == 1
    )
    assert set(
        session.scalars(
            select(GovernanceEvaluation.data_product_id).where(
                GovernanceEvaluation.run_id == runs[1].id
            )
        ).all()
    ) == {product.id for product in products}


def test_daily_run__lost_lock_rolls_back_product_and_stops(session):
    DataProductFactory()
    original = GovernanceAssessmentService.assess

    def assess(service, product_id):
        result = original(service, product_id)
        service.db.execute(select(func.pg_advisory_unlock(LOCK_KEY, 0)))
        return result

    with (
        patch.object(GovernanceAssessmentService, "assess", assess),
        pytest.raises(GovernanceLockLost),
    ):
        run_daily_assessments(TODAY, Event())
    session.expire_all()
    assert session.scalars(select(GovernanceEvaluation)).all() == []
    assert session.scalar(select(GovernanceRun.status)) == "running"
    run_daily_assessments(TODAY, Event())
    run_daily_assessments(TODAY + timedelta(days=1), Event())
    session.expire_all()
    runs = session.scalars(
        select(GovernanceRun).order_by(GovernanceRun.scheduled_for)
    ).all()
    assert [run.status for run in runs] == ["interrupted", "completed"]
    assert len(session.scalars(select(GovernanceEvaluation)).all()) == 1


def test_daily_task__runs_on_startup_off_event_loop_and_stops_on_cancel():
    started = Event()
    stopped = Event()

    def run(scheduled_for, stop):
        started.set()
        if stop.wait(timeout=3):
            stopped.set()

    async def exercise():
        with patch.object(background_tasks, "run_daily_assessments", run):
            task = asyncio.create_task(background_tasks.daily_assessments_task())
            assert await asyncio.to_thread(started.wait, 2)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        assert stopped.is_set()

    asyncio.run(exercise())
