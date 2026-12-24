"""Keep the application audit log append-only."""
from alembic import op

revision = "002_audit"
down_revision = "001_storefront"


def upgrade():
    if op.get_bind().dialect.name == "sqlite":
        for action in ("UPDATE", "DELETE"):
            op.execute(f"""CREATE TRIGGER audit_no_{action.lower()} BEFORE {action} ON audit_events
                           BEGIN SELECT RAISE(ABORT, 'Audit log is append-only'); END""")
    else:
        op.execute("""CREATE FUNCTION reject_audit_change() RETURNS trigger AS $$
                      BEGIN RAISE EXCEPTION 'Audit log is append-only'; END; $$ LANGUAGE plpgsql""")
        op.execute("""CREATE TRIGGER audit_append_only BEFORE UPDATE OR DELETE ON audit_events
                      FOR EACH ROW EXECUTE FUNCTION reject_audit_change()""")


def downgrade():
    if op.get_bind().dialect.name == "sqlite":
        op.execute("DROP TRIGGER audit_no_update")
        op.execute("DROP TRIGGER audit_no_delete")
    else:
        op.execute("DROP TRIGGER audit_append_only ON audit_events")
        op.execute("DROP FUNCTION reject_audit_change()")
