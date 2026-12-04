from typing import TYPE_CHECKING, Any

from factory.alchemy import SQLAlchemyModelFactory

from app.authorization.casbin_sync import CasbinSync


class ModelFactory[T](SQLAlchemyModelFactory):
    class Meta:
        abstract = True

    if TYPE_CHECKING:

        def __new__(cls, **kwargs: Any) -> T: ...  # type: ignore[misc]


class CasbinSyncedFactory:
    """Queues the Casbin rules a created row stands for, before the factory commits."""

    @classmethod
    def _save(cls, model_class, session, args, kwargs):
        obj = model_class(*args, **kwargs)
        session.add(obj)
        CasbinSync(session).changed(obj)
        session.commit()  # allow-commit
        return obj
