import factory
from faker import Faker

from app.configuration.access_durations.enums import (
    AccessDurationConsumerType,
    AccessDurationType,
)
from app.data_products.output_ports.enums import OutputPortAccessFunction
from app.data_products.output_ports.model import OutputPort
from app.data_products.output_ports.status import OutputPortStatus
from tests import test_session

from .access_duration import AccessDurationFactory
from .data_product import DataProductFactory
from .model_factory import AuthorizationSyncedFactory, ModelFactory
from .output_port_access_type import OutputPortAccessTypeFactory
from .tags import TagFactory

fake = Faker()


class OutputPortFactory(AuthorizationSyncedFactory, ModelFactory[OutputPort]):
    class Meta:
        model = OutputPort

    id = factory.Faker("uuid4")
    namespace = factory.Sequence(lambda _: fake.unique.word())
    name = factory.Sequence(lambda _: fake.unique.word())
    description = factory.Faker("text", max_nb_chars=20)
    about = factory.Faker("text", max_nb_chars=20)
    status = OutputPortStatus.ACTIVE.value
    access_function = OutputPortAccessFunction.UNRESTRICTED.value
    access_type = factory.SubFactory(
        OutputPortAccessTypeFactory,
        access_function=factory.SelfAttribute("..access_function"),
    )
    usage = factory.Faker("word")
    data_product = factory.SubFactory(DataProductFactory)
    data_product_access_duration_type = AccessDurationType.PERMANENT.value
    exploration_access_duration_type = AccessDurationType.PERMANENT.value
    identity_access_duration_type = AccessDurationType.PERMANENT.value

    @factory.post_generation
    def tags(self, create, extracted, **kwargs):
        if not create:
            # If we are just doing DataOutputFactory.build(), don't save tags
            return

        if extracted:
            # If called as: DataOutputFactory(tags=[tag1, tag2])
            for tag in extracted:
                self.tags.append(tag)
        else:
            # If called without arguments, create a default tag
            self.tags.append(TagFactory())
        test_session.flush()

    @factory.post_generation
    def access_durations(self, create, extracted, **kwargs):
        if not create:
            return

        for consumer_type, duration_type in (
            (
                AccessDurationConsumerType.DATA_PRODUCT,
                self.data_product_access_duration_type,
            ),
            (
                AccessDurationConsumerType.EXPLORATION,
                self.exploration_access_duration_type,
            ),
            (AccessDurationConsumerType.IDENTITY, self.identity_access_duration_type),
        ):
            if duration_type == AccessDurationType.PERMANENT:
                AccessDurationFactory(
                    consumer_type=consumer_type,
                    access_duration_type=AccessDurationType.PERMANENT,
                    days=None,
                )
        test_session.flush()
