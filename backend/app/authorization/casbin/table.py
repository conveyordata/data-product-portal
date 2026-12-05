from itertools import zip_longest
from typing import ClassVar, Iterable

import sqlalchemy_adapter
from sqlalchemy import ColumnElement, Table, and_, delete, insert, or_, select
from sqlalchemy.orm import Session
from sqlalchemy_adapter import CasbinRule

from .rules import Rule, RuleScope

_Row = tuple[str, ...]


class CasbinRuleTable(sqlalchemy_adapter.Adapter):
    """The casbin_rule table, which Casbin loads from; one row per rule, its fields
    in v0-v5 in the order the rule's kind lists them."""

    table: ClassVar[Table] = CasbinRule.__table__
    value_columns: ClassVar[tuple[str, ...]] = tuple(f"v{i}" for i in range(6))

    @classmethod
    def replace(
        cls, session: Session, scopes: Iterable[RuleScope], rules: Iterable[Rule]
    ) -> None:
        """Deletes the rows the scopes match and inserts `rules`, in `session`'s
        transaction."""
        if matches := [cls._matching(scope) for scope in scopes]:
            session.execute(delete(cls.table).where(or_(*matches)))
        if rows := [
            {
                "ptype": rule.ptype,
                **dict(zip_longest(cls.value_columns, map(str, rule))),
            }
            for rule in rules
        ]:
            session.execute(insert(cls.table), rows)

    @classmethod
    def clear(cls, session: Session) -> None:
        session.execute(delete(cls.table))

    def stored(self, scopes: Iterable[RuleScope]) -> set[_Row]:
        """The (ptype, *fields) of the committed rules the scopes match."""
        with self.session_local() as session:
            return {
                self._row(rule)
                for rule in session.scalars(
                    select(CasbinRule).where(or_(*map(self._matching, scopes)))
                )
            }

    @classmethod
    def _matching(cls, scope: RuleScope) -> ColumnElement[bool]:
        return and_(
            cls.table.c.ptype == scope.kind.ptype,
            *(
                cls.table.c[cls.value_columns[scope.kind._fields.index(f)]] == v
                for f, v in scope.fields.items()
            ),
        )

    @classmethod
    def _row(cls, rule: CasbinRule) -> _Row:
        values = (getattr(rule, column) for column in cls.value_columns)
        return rule.ptype, *(v for v in values if v is not None)
