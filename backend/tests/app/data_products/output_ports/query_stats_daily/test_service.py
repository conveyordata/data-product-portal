from datetime import date, timedelta
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.authz import REDACTION_VALUE
from app.data_products.model import DataProductVisibility
from app.data_products.output_ports.query_stats.model import (
    OutputPortQueryStatsDaily,
)
from app.data_products.output_ports.query_stats.schema_request import (
    OutputPortQueryStatsDelete,
    OutputPortQueryStatsUpdate,
)
from app.data_products.output_ports.query_stats.schema_response import (
    OutputPortQueryStatsResponse,
)
from app.data_products.output_ports.query_stats.service import (
    OTHER_CONSUMER_DATA_PRODUCT_ID,
    OTHER_CONSUMER_DATA_PRODUCT_NAME,
    OutputPortStatsService,
    QueryStatsGranularity,
)
from app.shared.model import utc_today
from tests.factories import (
    AdminElevationFactory,
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    OutputPortFactory,
    OutputPortQueryStatsFactory,
    RoleFactory,
    UserFactory,
)
from tests.session_util import as_user


@pytest.fixture
def dataset_with_two_stats():
    """Return dataset + consumers with two stats already persisted."""
    dataset = OutputPortFactory()
    consumer1 = DataProductFactory()
    consumer2 = DataProductFactory()
    today = date.today()

    OutputPortQueryStatsFactory(
        date=today,
        output_port_id=dataset.id,
        consumer_data_product_id=consumer1.id,
        query_count=50,
    )
    OutputPortQueryStatsFactory(
        date=today,
        output_port_id=dataset.id,
        consumer_data_product_id=consumer2.id,
        query_count=75,
    )

    return dataset, today, consumer1, consumer2


@pytest.fixture
def dataset_with_daily_history(session: Session):
    """Return dataset data for get_query_stats_daily tests."""
    dataset = OutputPortFactory()
    consumer1 = DataProductFactory()
    consumer2 = DataProductFactory()
    today = date.today()
    yesterday = today - timedelta(days=1)

    session.add_all(
        [
            OutputPortQueryStatsFactory(
                date=today,
                output_port_id=dataset.id,
                consumer_data_product_id=consumer1.id,
                query_count=100,
            ),
            OutputPortQueryStatsFactory(
                date=yesterday,
                output_port_id=dataset.id,
                consumer_data_product_id=consumer2.id,
                query_count=200,
            ),
        ]
    )

    other_dataset = OutputPortFactory()
    session.add(
        OutputPortQueryStatsFactory(
            date=today,
            output_port_id=other_dataset.id,
            consumer_data_product_id=consumer1.id,
            query_count=999,
        )
    )

    return dataset, today, yesterday, consumer1, consumer2


class TestOutputPortQueryStatsDailyService:
    @staticmethod
    def _fetch_stats(
        session, output_port_id, consumer_id, target_date, *, multiple=False
    ):
        """Return DatasetQueryStatsDaily rows for a dataset/consumer/date combo."""

        with as_user(session, UserFactory().id):
            query = session.query(OutputPortQueryStatsDaily).filter_by(
                date=target_date,
                output_port_id=output_port_id,
                consumer_data_product_id=consumer_id,
            )
            return query.all() if multiple else query.first()

    def test_update_query_stats_daily_single_record(self, session: Session):
        """Test updating query stats with a single record."""
        output_port = OutputPortFactory()
        consumer = DataProductFactory()
        today = date.today()

        updates = [
            OutputPortQueryStatsUpdate(
                date=today,
                consumer_data_product_id=consumer.id,
                query_count=100,
            )
        ]

        with as_user(session, UserFactory().id):
            OutputPortStatsService(session).update_query_stats(output_port.id, updates)

        stats = self._fetch_stats(session, output_port.id, consumer.id, today)

        assert stats is not None
        assert stats.query_count == 100
        assert stats.output_port_id == output_port.id
        assert stats.consumer_data_product_id == consumer.id

    def test_update_query_stats_daily_with_overlapping_updates(
        self, session: Session, dataset_with_two_stats
    ):
        """Test patching query stats where one row already exists in the table."""
        dataset, today, consumer1, consumer2 = dataset_with_two_stats
        consumer3 = DataProductFactory()

        # Patch with 2 updates: one overlapping (consumer1) and one new (consumer3)
        updates = [
            OutputPortQueryStatsUpdate(
                date=today,
                consumer_data_product_id=consumer1.id,
                query_count=100,
            ),
            OutputPortQueryStatsUpdate(
                date=today,
                consumer_data_product_id=consumer3.id,
                query_count=200,
            ),
        ]

        with as_user(session, UserFactory().id):
            service = OutputPortStatsService(session)
            service.update_query_stats(dataset.id, updates)

        # Verify consumer1 was updated (not duplicated)
        stats_consumer1 = self._fetch_stats(
            session, dataset.id, consumer1.id, today, multiple=True
        )
        assert len(stats_consumer1) == 1
        assert stats_consumer1[0].query_count == 100

        # Verify consumer2 remains unchanged
        stats_consumer2 = self._fetch_stats(session, dataset.id, consumer2.id, today)
        assert stats_consumer2 is not None
        assert stats_consumer2.query_count == 75

        # Verify consumer3 was created
        stats_consumer3 = self._fetch_stats(session, dataset.id, consumer3.id, today)
        assert stats_consumer3 is not None
        assert stats_consumer3.query_count == 200

    def test_update_query_stats__duplicate_entries_last_wins(self, session: Session):
        output_port = OutputPortFactory()
        consumer = DataProductFactory()
        today = date.today()

        updates = [
            OutputPortQueryStatsUpdate(
                date=today, consumer_data_product_id=consumer.id, query_count=3
            ),
            OutputPortQueryStatsUpdate(
                date=today, consumer_data_product_id=consumer.id, query_count=5
            ),
        ]

        with as_user(session, UserFactory().id):
            OutputPortStatsService(session).update_query_stats(output_port.id, updates)

        stats = self._fetch_stats(
            session, output_port.id, consumer.id, today, multiple=True
        )
        assert [stat.query_count for stat in stats] == [5]

    def test_get_query_stats_daily(self, session: Session, dataset_with_daily_history):
        """Test getting query stats for a dataset."""
        dataset, today, yesterday, consumer1, consumer2 = dataset_with_daily_history

        # Get stats for the dataset

        with as_user(session, UserFactory().id):
            service = OutputPortStatsService(session)
            response = service.get_query_stats(
                dataset.id,
                granularity=QueryStatsGranularity.DAY,
                day_range=365,
            )
        stats = response.output_port_query_stats_responses

        # Verify buckets are filled (should have many entries due to bucket filling)
        assert len(stats) > 2

        # Filter to actual data points (non-zero query counts)
        actual_stats = [stat for stat in stats if stat.query_count > 0]
        assert len(actual_stats) == 2

        # Verify the correct records were returned
        stats_by_consumer = {
            stat.consumer_data_product_id: stat for stat in actual_stats
        }
        assert consumer1.id in stats_by_consumer
        assert consumer2.id in stats_by_consumer
        assert stats_by_consumer[consumer1.id].query_count == 100
        assert stats_by_consumer[consumer2.id].query_count == 200

        # Verify dates line up with expected history
        assert stats_by_consumer[consumer1.id].date == today
        assert stats_by_consumer[consumer2.id].date == yesterday

    def test_get_query_stats_daily_week_granularity(self, session: Session):
        dataset = OutputPortFactory()
        consumer = DataProductFactory()

        base_date = date.today() - timedelta(days=7)
        start_of_week = base_date - timedelta(days=base_date.weekday())
        middle_of_week = start_of_week + timedelta(days=2)

        OutputPortQueryStatsFactory(
            date=start_of_week,
            output_port_id=dataset.id,
            consumer_data_product_id=consumer.id,
            query_count=120,
        )
        OutputPortQueryStatsFactory(
            date=middle_of_week,
            output_port_id=dataset.id,
            consumer_data_product_id=consumer.id,
            query_count=180,
        )

        service = OutputPortStatsService(session)
        day_range = 14

        user = UserFactory()
        with as_user(session, user.id):
            response = service.get_query_stats(
                dataset.id,
                granularity=QueryStatsGranularity.WEEK,
                day_range=day_range,
            )

        stats = response.output_port_query_stats_responses

        # Calculate expected number of week buckets: from (today - day_range) to today, aligned to weeks
        # This matches the logic in _fill_missing_buckets -> _build_buckets
        range_start = date.today() - timedelta(days=day_range)
        start_week = QueryStatsGranularity.WEEK.align_date(range_start)
        end_week = QueryStatsGranularity.WEEK.align_date(date.today())

        # Count weeks from start_week to end_week (inclusive)
        week_count = 0
        current = start_week
        while current <= end_week:
            week_count += 1
            current = QueryStatsGranularity.WEEK.increment_date(current)

        # With 1 consumer, we expect week_count entries (one per week bucket)
        expected_count = week_count
        assert len(stats) == expected_count

        # Find the actual data point (non-zero query count)
        actual_stats = [stat for stat in stats if stat.query_count > 0]
        assert len(actual_stats) == 1
        assert actual_stats[0].date == start_of_week
        assert actual_stats[0].query_count == 300
        assert actual_stats[0].consumer_data_product_id == consumer.id

    def test_get_query_stats_daily_day_range_filter(self, session: Session):
        dataset = OutputPortFactory()
        consumer = DataProductFactory()

        recent_date = date.today() - timedelta(days=10)
        old_date = date.today() - timedelta(days=120)

        OutputPortQueryStatsFactory(
            date=recent_date,
            output_port_id=dataset.id,
            consumer_data_product_id=consumer.id,
            query_count=50,
        )
        OutputPortQueryStatsFactory(
            date=old_date,
            output_port_id=dataset.id,
            consumer_data_product_id=consumer.id,
            query_count=75,
        )

        with as_user(session, UserFactory().id):
            service = OutputPortStatsService(session)
            response = service.get_query_stats(
                dataset.id,
                granularity=QueryStatsGranularity.DAY,
                day_range=30,
            )

        stats = response.output_port_query_stats_responses
        # Today + 30 days ago = 31 days
        assert len(stats) == 31

        # Find the actual data point (non-zero query count)
        actual_stats = [stat for stat in stats if stat.query_count > 0]
        assert len(actual_stats) == 1
        assert actual_stats[0].date == recent_date
        assert actual_stats[0].query_count == 50

    def test_delete_query_stats_daily_existing_row(
        self, session: Session, dataset_with_two_stats
    ):
        dataset, today, consumer1, consumer2 = dataset_with_two_stats
        with as_user(session, UserFactory().id):
            OutputPortStatsService(session).delete_query_stats(
                dataset.id,
                OutputPortQueryStatsDelete(
                    date=today,
                    consumer_data_product_id=consumer1.id,
                ),
            )

        deleted_row = self._fetch_stats(session, dataset.id, consumer1.id, today)
        remaining_row = self._fetch_stats(session, dataset.id, consumer2.id, today)

        assert deleted_row is None
        assert remaining_row.consumer_data_product_id == consumer2.id

    @pytest.mark.parametrize("granularity", list(QueryStatsGranularity))
    def test_get_query_stats__redacts_hidden_consumer_across_granularities(
        self, session: Session, granularity: QueryStatsGranularity
    ):
        output_port = OutputPortFactory()
        hidden = DataProductFactory(
            name="Secret Consumer", visibility=DataProductVisibility.HIDDEN
        )
        visible = DataProductFactory(
            name="Visible Consumer", visibility=DataProductVisibility.DISCOVERABLE
        )
        day = utc_today() - timedelta(days=1)
        OutputPortQueryStatsFactory(
            date=day,
            output_port_id=output_port.id,
            consumer_data_product_id=hidden.id,
            query_count=100,
        )
        OutputPortQueryStatsFactory(
            date=day,
            output_port_id=output_port.id,
            consumer_data_product_id=visible.id,
            query_count=10,
        )
        user = UserFactory()
        output_port_id, hidden_id, visible_id, user_id = (
            output_port.id,
            hidden.id,
            visible.id,
            user.id,
        )
        session.flush()
        session.expire_all()

        with as_user(session, user_id):
            response = OutputPortStatsService(session).get_query_stats(
                output_port_id, granularity=granularity, day_range=40
            )

        stats = response.output_port_query_stats_responses
        actual = [
            (s.consumer_data_product_id, s.consumer_data_product_name, s.query_count)
            for s in stats
            if s.query_count > 0
        ]
        assert actual == [
            (hidden_id, REDACTION_VALUE, 100),
            (visible_id, "Visible Consumer", 10),
        ]
        hidden_entries = [s for s in stats if s.consumer_data_product_id == hidden_id]
        assert hidden_entries
        assert all(
            s.consumer_data_product_name == REDACTION_VALUE for s in hidden_entries
        )

    @pytest.mark.parametrize("granularity", list(QueryStatsGranularity))
    def test_get_query_stats__multiple_hidden_consumers_preserved(
        self, session: Session, granularity: QueryStatsGranularity
    ):
        output_port = OutputPortFactory()
        hidden_high = DataProductFactory(
            name="Secret High", visibility=DataProductVisibility.HIDDEN
        )
        hidden_low = DataProductFactory(
            name="Secret Low", visibility=DataProductVisibility.HIDDEN
        )
        day = utc_today() - timedelta(days=1)
        OutputPortQueryStatsFactory(
            date=day,
            output_port_id=output_port.id,
            consumer_data_product_id=hidden_high.id,
            query_count=100,
        )
        OutputPortQueryStatsFactory(
            date=day,
            output_port_id=output_port.id,
            consumer_data_product_id=hidden_low.id,
            query_count=40,
        )
        user = UserFactory()
        output_port_id, hidden_high_id, hidden_low_id, user_id = (
            output_port.id,
            hidden_high.id,
            hidden_low.id,
            user.id,
        )
        session.flush()
        session.expire_all()

        with as_user(session, user_id):
            response = OutputPortStatsService(session).get_query_stats(
                output_port_id, granularity=granularity, day_range=40
            )

        actual = [
            (s.consumer_data_product_id, s.consumer_data_product_name, s.query_count)
            for s in response.output_port_query_stats_responses
            if s.query_count > 0
        ]
        assert actual == [
            (hidden_high_id, REDACTION_VALUE, 100),
            (hidden_low_id, REDACTION_VALUE, 40),
        ]

    @pytest.mark.parametrize("granularity", list(QueryStatsGranularity))
    def test_get_query_stats__member_sees_hidden_consumer_name(
        self, session: Session, granularity: QueryStatsGranularity
    ):
        output_port = OutputPortFactory()
        hidden = DataProductFactory(
            name="Secret Member Consumer", visibility=DataProductVisibility.HIDDEN
        )
        day = utc_today() - timedelta(days=1)
        OutputPortQueryStatsFactory(
            date=day,
            output_port_id=output_port.id,
            consumer_data_product_id=hidden.id,
            query_count=100,
        )
        user = UserFactory()
        DataProductRoleAssignmentFactory(
            data_product_id=hidden.id,
            identity_id=user.id,
            role_id=RoleFactory.data_product_owner().id,
        )
        output_port_id, hidden_id, user_id = output_port.id, hidden.id, user.id
        session.flush()
        session.expire_all()

        with as_user(session, user_id):
            response = OutputPortStatsService(session).get_query_stats(
                output_port_id, granularity=granularity, day_range=40
            )

        actual = [
            (s.consumer_data_product_id, s.consumer_data_product_name, s.query_count)
            for s in response.output_port_query_stats_responses
            if s.query_count > 0
        ]
        assert actual == [(hidden_id, "Secret Member Consumer", 100)]

    @pytest.mark.parametrize("granularity", list(QueryStatsGranularity))
    def test_get_query_stats__admin_sees_hidden_consumer_name(
        self, session: Session, granularity: QueryStatsGranularity
    ):
        output_port = OutputPortFactory()
        hidden = DataProductFactory(
            name="Secret Admin Consumer", visibility=DataProductVisibility.HIDDEN
        )
        day = utc_today() - timedelta(days=1)
        OutputPortQueryStatsFactory(
            date=day,
            output_port_id=output_port.id,
            consumer_data_product_id=hidden.id,
            query_count=100,
        )
        user = UserFactory()
        AdminElevationFactory(user_id=user.id)
        output_port_id, hidden_id, user_id = output_port.id, hidden.id, user.id
        session.flush()
        session.expire_all()

        with as_user(session, user_id):
            response = OutputPortStatsService(session).get_query_stats(
                output_port_id, granularity=granularity, day_range=40
            )

        actual = [
            (s.consumer_data_product_id, s.consumer_data_product_name, s.query_count)
            for s in response.output_port_query_stats_responses
            if s.query_count > 0
        ]
        assert actual == [(hidden_id, "Secret Admin Consumer", 100)]

    @pytest.mark.parametrize("granularity", list(QueryStatsGranularity))
    def test_get_query_stats__empty_stats(
        self, session: Session, granularity: QueryStatsGranularity
    ):
        output_port = OutputPortFactory()
        user = UserFactory()
        output_port_id, user_id = output_port.id, user.id
        session.flush()
        session.expire_all()

        with as_user(session, user_id):
            response = OutputPortStatsService(session).get_query_stats(
                output_port_id, granularity=granularity, day_range=40
            )

        assert response.output_port_query_stats_responses == []


class TestDatasetQueryStatsDailyServicePrivateMethods:
    """Unit tests for private methods of DatasetQueryStatsDailyService."""

    def test_consumer_totals(self, session: Session):
        """Test _consumer_totals_and_names aggregates totals."""
        service = OutputPortStatsService(session)
        consumer1_id = uuid4()
        consumer2_id = uuid4()

        stats = [
            OutputPortQueryStatsResponse(
                date=date.today(),
                consumer_data_product_id=consumer1_id,
                query_count=100,
                consumer_data_product_name="Consumer 1",
            ),
            OutputPortQueryStatsResponse(
                date=date.today() - timedelta(days=1),
                consumer_data_product_id=consumer1_id,
                query_count=50,
                consumer_data_product_name="Consumer 1",
            ),
            OutputPortQueryStatsResponse(
                date=date.today(),
                consumer_data_product_id=consumer2_id,
                query_count=200,
                consumer_data_product_name="Consumer 2",
            ),
        ]

        totals = service._consumer_totals(stats)

        assert totals[consumer1_id] == 150
        assert totals[consumer2_id] == 200

    def test_top_consumer_ids(self):
        """Test _top_consumer_ids selects top consumers by totals."""
        consumer1_id = uuid4()
        consumer2_id = uuid4()
        consumer3_id = uuid4()
        consumer4_id = uuid4()

        consumer_totals = {
            consumer1_id: 100,
            consumer2_id: 300,
            consumer3_id: 200,
            consumer4_id: 50,
        }

        top_ids = OutputPortStatsService._top_consumer_ids(consumer_totals, limit=2)

        assert len(top_ids) == 2
        assert consumer2_id in top_ids
        assert consumer3_id in top_ids
        assert consumer1_id not in top_ids
        assert consumer4_id not in top_ids

    def test_merge_other_consumers(self):
        """Test _merge_other_consumers merges low-volume consumers into 'Other'."""
        consumer1_id = uuid4()
        consumer2_id = uuid4()
        consumer3_id = uuid4()
        top_consumer_ids = {consumer1_id}

        stats = [
            OutputPortQueryStatsResponse(
                date=date(2024, 1, 1),
                consumer_data_product_id=consumer1_id,
                query_count=100,
                consumer_data_product_name="Top Consumer",
            ),
            OutputPortQueryStatsResponse(
                date=date(2024, 1, 1),
                consumer_data_product_id=consumer2_id,
                query_count=50,
                consumer_data_product_name="Low Volume 1",
            ),
            OutputPortQueryStatsResponse(
                date=date(2024, 1, 1),
                consumer_data_product_id=consumer3_id,
                query_count=30,
                consumer_data_product_name="Low Volume 2",
            ),
        ]

        result = OutputPortStatsService._merge_other_consumers(stats, top_consumer_ids)

        assert len(result) == 2
        top_entry = next(
            s for s in result if s.consumer_data_product_id == consumer1_id
        )
        assert top_entry.query_count == 100
        other_entry = next(
            s
            for s in result
            if s.consumer_data_product_id == OTHER_CONSUMER_DATA_PRODUCT_ID
        )
        assert other_entry.query_count == 80
        assert (
            other_entry.consumer_data_product_name == OTHER_CONSUMER_DATA_PRODUCT_NAME
        )

    def test_fill_missing_buckets(self, session: Session):
        """Test _fill_missing_buckets fills missing time buckets with zeros."""
        service = OutputPortStatsService(session)
        consumer_id = uuid4()
        start_date = date.today() - timedelta(days=5)

        stats = [
            OutputPortQueryStatsResponse(
                date=start_date,
                consumer_data_product_id=consumer_id,
                query_count=100,
                consumer_data_product_name="Consumer 1",
            ),
            OutputPortQueryStatsResponse(
                date=start_date + timedelta(days=3),
                consumer_data_product_id=consumer_id,
                query_count=200,
                consumer_data_product_name="Consumer 1",
            ),
        ]

        result = service._fill_missing_buckets(
            stats, start_date, QueryStatsGranularity.DAY
        )

        expected_days = (date.today() - start_date).days + 1
        assert len(result) == expected_days
        existing_by_date = {s.date: s for s in result if s.query_count > 0}
        assert existing_by_date[start_date].query_count == 100
        assert existing_by_date[start_date + timedelta(days=3)].query_count == 200
        zero_entries = [s for s in result if s.query_count == 0]
        assert len(zero_entries) == expected_days - 2
