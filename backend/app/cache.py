"""Per-user results cache for the expensive endpoints (forecast, anomalies, persona, stats).

Every user has a `data_version` that goes up whenever their expenses, budgets, income or
base currency change (a before_flush hook below catches every write, whichever code path
makes it). Cache keys include that version and today's date, so an entry can never be
out of date: a change simply makes the old entries unreachable, and they age out of the
size-bounded LRU.
"""

import os
import threading
from collections import OrderedDict
from collections.abc import Callable, Hashable
from datetime import date
from itertools import chain
from typing import Any

from sqlalchemy import event, inspect, update
from sqlalchemy.orm import Session
from sqlalchemy.orm.util import identity_key

from app.models import Budget, ExpectedRule, Expense, User

MAX_ENTRIES = int(os.getenv("RESULT_CACHE_SIZE") or 2000)
# User fields that change computed results (savings use the income; amounts the currency;
# unusual expenses skip the essential categories).
USER_FIELDS = {"monthly_income", "base_currency", "essential_categories"}


class ResultCache:
    def __init__(self, max_entries: int = MAX_ENTRIES):
        self.max_entries = max_entries
        self._entries: OrderedDict[Hashable, Any] = OrderedDict()
        self._lock = threading.Lock()
        self.hits = self.misses = 0

    def get(self, user: User, name: str, params: Hashable, compute: Callable[[], Any]) -> Any:
        """The cached result for this user, data version, day and parameters, or compute it.

        `compute` must return plain data (dicts, lists, Decimals), not database objects.
        """
        key = (user.id, user.data_version, date.today(), name, params)
        with self._lock:
            if key in self._entries:
                self._entries.move_to_end(key)
                self.hits += 1
                return self._entries[key]
        value = compute()  # outside the lock: two first requests may both compute; harmless
        with self._lock:
            self.misses += 1
            self._entries[key] = value
            while len(self._entries) > self.max_entries:
                self._entries.popitem(last=False)
        return value

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()


results = ResultCache()


def _changed_users(session: Session) -> set[int]:
    users: set[int] = set()
    for obj in chain(session.new, session.dirty, session.deleted):
        if isinstance(obj, Expense | Budget | ExpectedRule):
            user_id = obj.user_id if obj.user_id is not None else getattr(obj.user, "id", None)
            if user_id is not None:
                users.add(user_id)
        elif isinstance(obj, User) and obj.id is not None and obj in session.dirty:
            state = inspect(obj)
            if any(state.attrs[f].history.has_changes() for f in USER_FIELDS):
                users.add(obj.id)
    return users


@event.listens_for(Session, "before_flush")
def _bump_data_version(session: Session, flush_context, instances) -> None:
    for user_id in _changed_users(session):
        session.execute(
            update(User)
            .where(User.id == user_id)
            .values(data_version=User.data_version + 1)
            .execution_options(synchronize_session=False)
        )
        loaded = session.identity_map.get(identity_key(User, user_id))
        if loaded is not None:
            session.expire(loaded, ["data_version"])  # reload the new value when next read
