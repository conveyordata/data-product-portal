from casbin.model import Model
from sqlalchemy_adapter import Adapter  # noqa: TID251
from sqlalchemy_adapter.adapter import Filter  # noqa: TID251

from app.authorization.casbin.rules import RuleFilter


class RuleAdapter(Adapter):
    def add_policies(self, sec: str, ptype: str, rules: list[list[str]]) -> None:
        with self._session_scope() as session:
            for rule in rules:
                self._save_policy_line(ptype, rule, session=session)

    def remove_rules(self, f: RuleFilter) -> None:
        self.remove_filtered_policy(f.section, f.ptype, f.position, f.value)

    def load_rules(self, model: Model, f: RuleFilter) -> None:
        stored = Filter()
        stored.ptype = [f.ptype]
        setattr(stored, f"v{f.position}", [f.value])
        filtered = self.is_filtered()
        self.load_filtered_policy(model, stored)
        self._filtered = filtered
