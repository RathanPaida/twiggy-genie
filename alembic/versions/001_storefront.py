"""Adopt the original SQLite/Postgres schema and upgrade existing carts."""
import sqlalchemy as sa
from alembic import op

revision = "001_storefront"
down_revision = None


def upgrade():
    conn = op.get_bind()
    existing = set(sa.inspect(conn).get_table_names())
    # Existing installations have no revision table and a two-column cart key.
    if "users" in existing:
        types = dict(address_label=sa.String(), lat=sa.Float(), lon=sa.Float(), prep_minutes=sa.Integer(),
                     host_user_id=sa.Integer(), share_code=sa.String(), promo=sa.String())
        for table, names in {"users": ["address_label", "lat", "lon"],
                             "dishes": ["prep_minutes"],
                             "carts": ["host_user_id", "share_code", "promo"]}.items():
            present = {c["name"] for c in sa.inspect(conn).get_columns(table)}
            for name in names:
                if name not in present:
                    op.add_column(table, sa.Column(name, types[name]))
        if "added_by_user_id" not in {c["name"] for c in sa.inspect(conn).get_columns("cart_items")}:
            op.add_column("cart_items", sa.Column("added_by_user_id", sa.Integer))
            op.add_column("cart_items", sa.Column("note", sa.String(120)))
            op.execute("UPDATE cart_items SET added_by_user_id=user_id, note=''")
            with op.batch_alter_table("cart_items", naming_convention={"pk": "pk_%(table_name)s"}) as batch:
                pk = sa.inspect(conn).get_pk_constraint("cart_items")["name"] or "pk_cart_items"
                batch.drop_constraint(pk, type_="primary")
                batch.alter_column("added_by_user_id", nullable=False, existing_type=sa.Integer)
                batch.create_primary_key("pk_cart_items", ["user_id", "dish_id", "added_by_user_id"])
                batch.create_foreign_key("fk_item_author", "users", ["added_by_user_id"], ["id"])
        with op.batch_alter_table("carts") as batch:
            batch.create_unique_constraint("uq_share_code", ["share_code"])
            batch.create_foreign_key("fk_group_host", "users", ["host_user_id"], ["id"])
    else:
        create_original_tables()
    create_new_tables()
    op.execute("INSERT INTO promos (code,minimum,percent,flat) VALUES ('SAVE10',150,10,0),('FLAT30',300,0,30)")


def create_original_tables():
    op.create_table('restaurants',
    sa.Column('id', sa.String(), nullable=False),
    sa.Column('name', sa.String(), nullable=True),
    sa.Column('city', sa.String(), nullable=True),
    sa.Column('description', sa.String(), nullable=True),
    sa.Column('lat', sa.Float(), nullable=True),
    sa.Column('lon', sa.Float(), nullable=True),
    sa.Column('prep_minutes', sa.Integer(), nullable=True),
    sa.Column('is_open', sa.Boolean(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_restaurants_city'), 'restaurants', ['city'], unique=False)
    op.create_table('users',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('email', sa.String(), nullable=False),
    sa.Column('password_hash', sa.String(), nullable=False),
    sa.Column('city', sa.String(), nullable=True),
    sa.Column('diet', sa.String(), nullable=True),
    sa.Column('allergens', sa.JSON(), nullable=True),
    sa.Column('budget', sa.Integer(), nullable=True),
    sa.Column('address_label', sa.String(), nullable=True),
    sa.Column('lat', sa.Float(), nullable=True),
    sa.Column('lon', sa.Float(), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('email')
    )
    op.create_table('carts',
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('allergens', sa.JSON(), nullable=True),
    sa.Column('share_code', sa.String(), nullable=True),
    sa.Column('host_user_id', sa.Integer(), nullable=True),
    sa.Column('promo', sa.String(), nullable=True),
    sa.ForeignKeyConstraint(['host_user_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('user_id'),
    sa.UniqueConstraint('share_code')
    )
    op.create_table('chats',
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('messages', sa.JSON(), nullable=True),
    sa.Column('state', sa.JSON(), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('user_id')
    )
    op.create_table('confirmations',
    sa.Column('id', sa.String(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=True),
    sa.Column('cart_hash', sa.String(), nullable=True),
    sa.Column('warnings', sa.JSON(), nullable=True),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('used', sa.Boolean(), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('dishes',
    sa.Column('id', sa.String(), nullable=False),
    sa.Column('restaurant_id', sa.String(), nullable=True),
    sa.Column('name', sa.String(), nullable=True),
    sa.Column('description', sa.String(), nullable=True),
    sa.Column('cuisine', sa.String(), nullable=True),
    sa.Column('prep_minutes', sa.Integer(), nullable=True),
    sa.Column('price', sa.Integer(), nullable=True),
    sa.Column('spice', sa.Integer(), nullable=True),
    sa.Column('food_type', sa.String(), nullable=True),
    sa.Column('jain', sa.Boolean(), nullable=True),
    sa.Column('allergens', sa.JSON(), nullable=True),
    sa.ForeignKeyConstraint(['restaurant_id'], ['restaurants.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_dishes_restaurant_id'), 'dishes', ['restaurant_id'], unique=False)
    op.create_table('orders',
    sa.Column('id', sa.String(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=True),
    sa.Column('snapshot', sa.JSON(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('cancelled', sa.Boolean(), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_orders_user_id'), 'orders', ['user_id'], unique=False)
    op.create_table('cart_items',
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('dish_id', sa.String(), nullable=False),
    sa.Column('quantity', sa.Integer(), nullable=True),
    sa.Column('added_by_user_id', sa.Integer(), nullable=False),
    sa.Column('note', sa.String(length=120), nullable=True),
    sa.ForeignKeyConstraint(['added_by_user_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['dish_id'], ['dishes.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['carts.user_id'], ),
    sa.PrimaryKeyConstraint('user_id', 'dish_id', 'added_by_user_id')
    )


def create_new_tables():
    op.create_table('audit_events',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=True),
    sa.Column('source', sa.String(), nullable=True),
    sa.Column('action', sa.String(), nullable=True),
    sa.Column('detail', sa.JSON(), nullable=True),
    sa.Column('ts', sa.DateTime(timezone=True), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('promos',
    sa.Column('code', sa.String(), nullable=False),
    sa.Column('minimum', sa.Integer(), nullable=True),
    sa.Column('percent', sa.Integer(), nullable=True),
    sa.Column('flat', sa.Integer(), nullable=True),
    sa.Column('expiry', sa.DateTime(timezone=True), nullable=True),
    sa.PrimaryKeyConstraint('code')
    )
    op.create_table('login_sessions',
    sa.Column('id', sa.String(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=True),
    sa.Column('access_id', sa.String(), nullable=True),
    sa.Column('refresh_id', sa.String(), nullable=True),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('revoked', sa.Boolean(), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('cart_members',
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('cart_id', sa.Integer(), nullable=True),
    sa.Column('joined_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['cart_id'], ['carts.user_id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('user_id')
    )
    op.create_index(op.f('ix_cart_members_cart_id'), 'cart_members', ['cart_id'], unique=False)


def downgrade():
    raise RuntimeError("Restore the pre-upgrade backup to preserve attributed orders.")
