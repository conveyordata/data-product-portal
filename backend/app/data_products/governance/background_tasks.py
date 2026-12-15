import asyncio
from datetime import date
from threading import Event

from sqlalchemy import column, func, select, table, update
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from app.core.logging import logger
from app.data_products.governance.model import (
    GovernanceEvaluationFailure,
    GovernanceRun,
)
from app.data_products.governance.service import GovernanceAssessmentService
from app.data_products.model import DataProduct
from app.database.database import UNFILTERED, engine
from app.shared.model import naive_utc_now, utc_today

LOCK_KEY = 5187
CHECK_INTERVAL_SECONDS = 300

pg_locks = table(
    "pg_locks",
    column("locktype"),
    column("pid"),
    column("classid"),
    column("objid"),
    column("objsubid"),
    column("granted"),
)


class GovernanceLockLost(RuntimeError):
    pass


def _ensure_lock(db: Session, backend_pid: int) -> None:
    held = db.scalar(
        select(
            select(pg_locks.c.pid)
            .where(
                pg_locks.c.locktype == "advisory",
                pg_locks.c.pid == func.pg_backend_pid(),
                pg_locks.c.pid == backend_pid,
                pg_locks.c.classid == LOCK_KEY,
                pg_locks.c.objid == 0,
                pg_locks.c.objsubid == 2,
                pg_locks.c.granted.is_(True),
            )
            .exists()
        )
    )
    if not held:
        raise GovernanceLockLost("Governance worker lost its advisory lock")


def _run_with_lock(connection: Connection, scheduled_for: date, stop: Event) -> None:
    backend_pid = connection.scalar(select(func.pg_backend_pid()))
    if backend_pid is None:
        raise GovernanceLockLost("Could not identify governance lock connection")
    connection.commit()
    with Session(bind=connection, expire_on_commit=False) as db:
        with db.begin():
            _ensure_lock(db, backend_pid)
            db.execute(
                update(GovernanceRun)
                .where(GovernanceRun.status == "running")
                .values(status="interrupted", completed_at=naive_utc_now())
            )
            if db.scalar(
                select(GovernanceRun.id).where(
                    GovernanceRun.scheduled_for == scheduled_for
                )
            ):
                return
            run = GovernanceRun(scheduled_for=scheduled_for, status="running")
            db.add(run)
            db.flush()
            run_id = run.id
            product_ids = db.scalars(
                select(DataProduct.id)
                .order_by(DataProduct.id)
                .execution_options(**UNFILTERED)
            ).all()

        had_errors = False
        for product_id in product_ids:
            if stop.is_set():
                break
            try:
                with db.begin():
                    _ensure_lock(db, backend_pid)
                    service = GovernanceAssessmentService(db)
                    assessment = service.assess(product_id)
                    service.save(run_id, assessment)
                    _ensure_lock(db, backend_pid)
            except GovernanceLockLost:
                raise
            except Exception as exc:
                had_errors = True
                logger.exception(
                    "Governance evaluation failed for Data Product %s", product_id
                )
                with db.begin():
                    _ensure_lock(db, backend_pid)
                    exists = db.scalar(
                        select(DataProduct.id)
                        .where(DataProduct.id == product_id)
                        .with_for_update(of=DataProduct)
                        .execution_options(**UNFILTERED)
                    )
                    if exists is not None:
                        db.add(
                            GovernanceEvaluationFailure(
                                run_id=run_id,
                                data_product_id=product_id,
                                error_type=type(exc).__name__,
                            )
                        )

        with db.begin():
            _ensure_lock(db, backend_pid)
            if stop.is_set():
                run.status = "interrupted"
            elif had_errors:
                run.status = "failed"
            else:
                run.status = "completed"
            run.completed_at = naive_utc_now()


def run_daily_assessments(scheduled_for: date, stop: Event) -> None:
    with engine.connect() as connection:
        acquired = connection.scalar(select(func.pg_try_advisory_lock(LOCK_KEY, 0)))
        try:
            connection.commit()
            if not acquired:
                return
            _run_with_lock(connection, scheduled_for, stop)
        finally:
            if acquired and not connection.invalidated and not connection.closed:
                try:
                    connection.rollback()
                    connection.execute(select(func.pg_advisory_unlock(LOCK_KEY, 0)))
                except Exception:
                    connection.invalidate()
                    raise


async def daily_assessments_task() -> None:
    while True:
        stop = Event()
        worker = asyncio.create_task(
            asyncio.to_thread(run_daily_assessments, utc_today(), stop)
        )
        try:
            await asyncio.shield(worker)
        except asyncio.CancelledError:
            stop.set()
            await worker
            raise
        except Exception:
            logger.exception("Governance daily run failed")
        await asyncio.sleep(CHECK_INTERVAL_SECONDS)
