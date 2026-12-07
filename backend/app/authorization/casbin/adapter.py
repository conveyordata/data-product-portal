from sqlalchemy_adapter import Adapter  # noqa: TID251


class BatchingAdapter(Adapter):
    def add_policies(self, sec: str, ptype: str, rules: list[list[str]]) -> None:
        """Adds all rules in one session, so they reach the table in one insert."""
        with self._session_scope() as session:
            for rule in rules:
                self._save_policy_line(ptype, rule, session=session)
