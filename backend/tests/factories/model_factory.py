from typing import TYPE_CHECKING, Any

from factory.alchemy import SQLAlchemyModelFactory

from app.authorization.sync import AuthorizationSync


class ModelFactory[T](SQLAlchemyModelFactory):
    class Meta:
        abstract = True

    if TYPE_CHECKING:

        def __new__(cls, **kwargs: Any) -> T: ...  # type: ignore[misc]


class AuthorizationSyncedFactory:
    @classmethod
    def _save(cls, model_class, session, args, kwargs):
        obj = model_class(*args, **kwargs)
        session.add(obj)
        session.flush()
        AuthorizationSync(session).touched(*cls._touches(obj))
        session.commit()  # allow-commit
        return obj
