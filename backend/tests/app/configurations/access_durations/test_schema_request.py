import pytest
from pydantic import ValidationError

from app.configuration.access_durations.enums import AccessDurationType
from app.configuration.access_durations.schema_request import AccessDurationUpdate


class TestAccessDurationUpdateSchema:
    def test_time_bound_with_days_is_valid(self):
        update = AccessDurationUpdate(
            access_duration_type=AccessDurationType.TIME_BOUND,
            days=30,
            alternative_allowed=False,
        )
        assert update.days == 30

    def test_time_bound_without_days_raises(self):
        with pytest.raises(ValidationError, match="days is required"):
            AccessDurationUpdate(
                access_duration_type=AccessDurationType.TIME_BOUND,
                days=None,
                alternative_allowed=False,
            )

    def test_permanent_clears_days(self):
        update = AccessDurationUpdate(
            access_duration_type=AccessDurationType.PERMANENT,
            days=99,
            alternative_allowed=False,
        )
        assert update.days is None

    def test_permanent_with_alternative_time_bound_requires_alternative_days(self):
        with pytest.raises(ValidationError, match="alternative_days is required"):
            AccessDurationUpdate(
                access_duration_type=AccessDurationType.PERMANENT,
                alternative_allowed=True,
                alternative_days=None,
            )

    def test_permanent_with_alternative_time_bound_valid(self):
        update = AccessDurationUpdate(
            access_duration_type=AccessDurationType.PERMANENT,
            alternative_allowed=True,
            alternative_days=30,
        )
        assert update.alternative_days == 30

    def test_time_bound_with_alternative_permanent_clears_alternative_days(self):
        update = AccessDurationUpdate(
            access_duration_type=AccessDurationType.TIME_BOUND,
            days=30,
            alternative_allowed=True,
            alternative_days=99,
        )
        assert update.alternative_days is None

    def test_alternative_not_allowed_clears_alternative_days(self):
        update = AccessDurationUpdate(
            access_duration_type=AccessDurationType.PERMANENT,
            alternative_allowed=False,
            alternative_days=30,
        )
        assert update.alternative_days is None

    @pytest.mark.parametrize("days", [0, -5])
    def test_time_bound_with_non_positive_days_raises(self, days: int):
        with pytest.raises(ValidationError) as exc_info:
            AccessDurationUpdate(
                access_duration_type=AccessDurationType.TIME_BOUND,
                days=days,
                alternative_allowed=False,
            )
        errors = exc_info.value.errors()
        assert any(
            err["loc"] == ("days",) and err["type"] == "greater_than_equal"
            for err in errors
        )

    @pytest.mark.parametrize("alternative_days", [0, -5])
    def test_permanent_with_non_positive_alternative_days_raises(
        self, alternative_days: int
    ):
        with pytest.raises(ValidationError) as exc_info:
            AccessDurationUpdate(
                access_duration_type=AccessDurationType.PERMANENT,
                alternative_allowed=True,
                alternative_days=alternative_days,
            )
        errors = exc_info.value.errors()
        assert any(
            err["loc"] == ("alternative_days",) and err["type"] == "greater_than_equal"
            for err in errors
        )

    def test_json_schema_includes_minimum_one_for_day_fields(self):
        properties = AccessDurationUpdate.model_json_schema()["properties"]
        assert {"type": "integer", "minimum": 1} in properties["days"]["anyOf"]
        assert {"type": "integer", "minimum": 1} in properties["alternative_days"][
            "anyOf"
        ]

    def test_minimum_one_day_is_valid(self):
        tb = AccessDurationUpdate(
            access_duration_type=AccessDurationType.TIME_BOUND,
            days=1,
            alternative_allowed=False,
        )
        assert tb.days == 1
        perm = AccessDurationUpdate(
            access_duration_type=AccessDurationType.PERMANENT,
            alternative_allowed=True,
            alternative_days=1,
        )
        assert perm.alternative_days == 1
