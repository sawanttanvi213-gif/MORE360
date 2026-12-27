"""Shared column helpers."""
from datetime import date, datetime
from typing import Annotated

from sqlalchemy import Date, DateTime, ForeignKey, ForeignKeyConstraint, Index, MetaData, Numeric, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column

NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


Pk = Annotated[int, mapped_column(primary_key=True)]
Name = Annotated[str, mapped_column(String(200))]
LongText = Annotated[str, mapped_column(Text, default="", server_default="")]
Money = Annotated[float, mapped_column(Numeric(14, 2, asdecimal=False))]
Hours = Annotated[float, mapped_column(Numeric(8, 2, asdecimal=False))]
Day = Annotated[date, mapped_column(Date)]


def choice(*options: str, default: str | None = None, nullable: bool = False):
    """A text column limited to a fixed list. The check constraint is added in `Tenant.__table_args__`."""
    return mapped_column(String(40), default=default, nullable=nullable, info={"options": list(options)})


def ref(target: str, *, nullable: bool = False, ondelete: str = "RESTRICT"):
    return mapped_column(ForeignKey(f"{target}.id", ondelete=ondelete), nullable=nullable, index=True)


class Tenant:
    """Every business row belongs to one workspace and carries that workspace's data origin.

    The pair is a composite foreign key to organizations, so PostgreSQL rejects a synthetic row
    in the organization workspace and an operational row in the demo workspace.
    """

    id: Mapped[Pk]
    org_id: Mapped[int] = mapped_column(index=True)
    data_origin: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __extra_args__: tuple = ()

    @declared_attr.directive
    def __table_args__(cls):
        return (
            ForeignKeyConstraint(["org_id", "data_origin"], ["organizations.id", "organizations.data_origin"]),
            *cls.__extra_args__,
        )


__all__ = ["Base", "Tenant", "Pk", "Name", "LongText", "Money", "Hours", "Day", "choice", "ref", "Index"]
