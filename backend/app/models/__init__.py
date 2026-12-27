from .base import Base, Tenant
from .tables import *  # noqa: F403
from .tables import COST_CATEGORIES as COST_CATEGORIES
from .tables import PROJECT_STATUSES as PROJECT_STATUSES
from .tables import TASK_STATUSES as TASK_STATUSES


def _add_option_checks() -> None:
    """Give every fixed-choice column a database check constraint."""
    from sqlalchemy import CheckConstraint

    for table in Base.metadata.tables.values():
        for column in table.columns:
            options = column.info.get("options")
            if options:
                quoted = ", ".join("'" + o.replace("'", "''") + "'" for o in options)
                table.append_constraint(CheckConstraint(f"{column.name} IN ({quoted})", name=f"{column.name}_options"))


_add_option_checks()
