from sqlalchemy import select

from app.database.session_state import TransactionFlag, is_marked, mark


def test_mark__lasts_beyond_a_savepoint(session):
    with session.begin_nested():
        mark(session, TransactionFlag.USER_ACTED)

    assert is_marked(session, TransactionFlag.USER_ACTED)
    assert not is_marked(session, TransactionFlag.ELIGIBILITY_GUARDED)


def test_mark__ends_with_the_transaction(session):
    session.execute(select(1))
    mark(session, TransactionFlag.USER_ACTED)

    session.rollback()

    assert not is_marked(session, TransactionFlag.USER_ACTED)
