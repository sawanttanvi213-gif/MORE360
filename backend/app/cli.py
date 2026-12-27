"""Command line tasks: python -m app.cli --help"""
import argparse
import getpass
import os
from datetime import date

from sqlalchemy import func, select, text

from .core.db import system_session
from .core.security import hash_password
from .models import Base, Organization, User


def seed(args) -> None:
    from .seed.configuration import FOCUS, add_missing_departments
    from .seed.generator import create_organization_workspace, seed_demo
    from .seed.scenarios import seed_scenarios

    with system_session() as db:
        demo = db.scalar(select(Organization).where(Organization.data_origin == "synthetic"))
        if demo and not args.reset:
            print("Demo workspace already exists. Use --reset to rebuild it. The organization workspace is never touched.")
            return
        if demo:
            delete_workspace(db, demo)
        org = seed_demo(db, date.fromisoformat(args.as_of) if args.as_of else None, os.environ.get("DEMO_PASSWORD", "demo-more360"), () if args.all_departments else FOCUS)
        db.commit()
        seed_scenarios(db, org)
        real = db.scalar(select(Organization).where(Organization.data_origin == "operational"))
        if real is None:
            create_organization_workspace(db, only=() if args.all_departments else FOCUS)
        elif args.all_departments:
            add_missing_departments(db, real)
        db.commit()
        db.execute(text("ANALYZE"))
        db.commit()
        for table in ("projects", "tasks", "milestones", "expenses", "time_entries", "campaigns", "marketing_posts", "participants", "property_opportunities"):
            count = db.scalar(select(func.count()).select_from(Base.metadata.tables[table]).where(text("org_id = :o")).params(o=org.id))
            print(f"{table:24}{count}")


def delete_workspace(db, org: Organization) -> None:
    """Only ever called for the synthetic workspace."""
    if org.data_origin != "synthetic":
        raise SystemExit("Refusing to delete an organization workspace.")
    for table in reversed(Base.metadata.sorted_tables):
        if "org_id" in table.columns:
            db.execute(table.delete().where(table.c.org_id == org.id))
    db.execute(Organization.__table__.delete().where(Organization.id == org.id))
    db.commit()


def create_user(args) -> None:
    password = os.environ.get("NEW_USER_PASSWORD") or getpass.getpass("Password (at least 12 characters): ")
    if len(password) < 12:
        raise SystemExit("Use at least 12 characters.")
    with system_session() as db:
        org = db.scalar(select(Organization).where(Organization.data_origin == "operational"))
        if org is None:
            from .seed.configuration import FOCUS
            from .seed.generator import create_organization_workspace
            org = create_organization_workspace(db, only=FOCUS)
        db.add(User(org_id=org.id, data_origin=org.data_origin, email=args.email.lower(), name=args.name, role=args.role, password_hash=hash_password(password)))
        db.commit()
        print(f"Created {args.email} ({args.role}) in {org.name}.")


def apply_retention(args) -> None:
    from .services.retention import apply
    with system_session() as db:
        for org, found in apply(db, date.today(), delete=args.confirm):
            verb = "Deleted" if args.confirm else "Would delete"
            print(f"{org}: {verb.lower()} {found['participants']} participants with their attendance and surveys, {found['audit_logs']} audit entries.")
    if not args.confirm:
        print("Nothing was deleted. Add --confirm to delete these records permanently.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(required=True)
    s = sub.add_parser("seed", help="create the demo workspace and an empty organization workspace")
    s.add_argument("--reset", action="store_true", help="rebuild the demo workspace. Never deletes anything from the organization workspace")
    s.add_argument("--all-departments", action="store_true", help="include every department. Default: only Marketing, MOREtv and Youth")
    s.add_argument("--as-of", help="pin the demo to this date (YYYY-MM-DD). Default: today, or Friday at a weekend")
    s.set_defaults(run=seed)
    u = sub.add_parser("create-user", help="add a user to the organization workspace")
    u.add_argument("--email", required=True)
    u.add_argument("--name", required=True)
    u.add_argument("--role", default="admin", choices=["executive", "analyst", "manager", "coordinator", "employee", "viewer", "admin"])
    u.set_defaults(run=create_user)
    r = sub.add_parser("run-automations", help="run every enabled rule once")
    r.set_defaults(run=lambda _a: __import__("app.services.automation", fromlist=["x"]).run_all())
    k = sub.add_parser("apply-retention", help="list, or with --confirm delete, records past their retention period")
    k.add_argument("--confirm", action="store_true", help="delete permanently. Take a backup first")
    k.set_defaults(run=apply_retention)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
