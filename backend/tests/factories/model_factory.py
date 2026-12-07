from typing import TYPE_CHECKING, Any, ClassVar, NamedTuple
from uuid import UUID

from factory.alchemy import SQLAlchemyModelFactory
from sqlalchemy.orm import InstrumentedAttribute

from app.authorization.casbin.sources import NamedModel
from app.authorization.sync import AuthorizationSync


class ModelFactory[T](SQLAlchemyModelFactory):
    class Meta:
        abstract = True

    if TYPE_CHECKING:

        def __new__(cls, **kwargs: Any) -> T: ...  # type: ignore[misc]


class Invalidates(NamedTuple):
    model: NamedModel
    id: InstrumentedAttribute[UUID]


class AuthorizationSyncedFactory:
    _invalidates: ClassVar[Invalidates]

    @classmethod
    def _save(cls, model_class, session, args, kwargs):
        obj = model_class(*args, **kwargs)
        session.add(obj)
        session.flush()
        model, id_ = cls._invalidates
        AuthorizationSync(session).invalidate(model, getattr(obj, id_.key))
        session.commit()  # allow-commit
        return obj
