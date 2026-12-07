from collections.abc import Iterable

from casbin.model import Model
from sqlalchemy_adapter import Adapter  # noqa: TID251
from sqlalchemy_adapter.adapter import Filter  # noqa: TID251

from app.authorization.casbin.rules import RuleFilter, by_field


class RuleAdapter(Adapter):
    def add_policies(self, sec: str, ptype: str, rules: list[list[str]]) -> None:
        with self._session_scope() as session:
            for rule in rules:
                self._save_policy_line(ptype, rule, session=session)

    def remove_rules(self, filters: Iterable[RuleFilter]) -> None:
        with self._session_scope() as session:
            for field, values in by_field(filters).items():
                session.query(self._db_class).filter(
                    self._db_class.ptype == field.ptype,
                    getattr(self._db_class, f"v{field.position}").in_(values),
                ).delete(synchronize_session=False)

    def load_rules(self, model: Model, filters: Iterable[RuleFilter]) -> None:
        filtered = self.is_filtered()
        for field, values in by_field(filters).items():
            stored = Filter()
            stored.ptype = [field.ptype]
            setattr(stored, f"v{field.position}", values)
            self.load_filtered_policy(model, stored)
        self._filtered = filtered
