import factory

from app.events.enums import EventEntityType, EventType
from app.events.model import Event
from tests.factories.model_factory import ModelFactory
from tests.factories.user import UserFactory


class EventFactory(ModelFactory[Event]):
    class Meta:
        model = Event

    id = factory.Faker("uuid4")
    name = EventType.DATASET_CREATED
    subject_id = factory.Faker("uuid4")
    deleted_subject_identifier = factory.Faker("text", max_nb_chars=20)
    subject_type = EventEntityType.OUTPUT_PORT

    actor = factory.SubFactory(UserFactory)
