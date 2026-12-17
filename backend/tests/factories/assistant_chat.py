import factory

from app.assistant.model import AssistantChat

from .user import UserFactory


class AssistantChatFactory(factory.alchemy.SQLAlchemyModelFactory):
    class Meta:
        model = AssistantChat

    id = factory.Faker("uuid4")
    user_id = factory.LazyFunction(lambda: UserFactory().id)
    title = "What is an Output Port?"
    messages = factory.LazyFunction(
        lambda: [{"role": "user", "content": "What is an Output Port?"}]
    )
