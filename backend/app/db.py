"""Database engine, session factory and demo seed."""
from datetime import datetime, timezone

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import DATABASE_URL, SEED_DEMO, SHOP_NAME, SHOP_NAME_HI

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, future=True)
Base = declarative_base()


def get_db():
    """FastAPI dependency: one session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _migrate_sqlite() -> None:
    """Tiny additive migrations so existing demo databases keep working."""
    inspector = inspect(engine)
    if "customers" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("customers")}
    if "whatsapp_opt_in" not in columns:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "ALTER TABLE customers ADD COLUMN whatsapp_opt_in "
                    "BOOLEAN NOT NULL DEFAULT 0"
                )
            )
            # The seeded demo numbers are fake; opt them in once for the demo.
            connection.execute(
                text(
                    "UPDATE customers SET whatsapp_opt_in = 1 "
                    "WHERE phone LIKE '900000000%'"
                )
            )


def init_db() -> None:
    """Create tables and seed the demo shop + five clearly fake customers."""
    from .models import Customer, Shop

    Base.metadata.create_all(bind=engine)
    _migrate_sqlite()
    if not SEED_DEMO:
        return

    with SessionLocal() as db:
        shop = db.query(Shop).first()
        if shop is None:
            shop = Shop(name=SHOP_NAME, name_hi=SHOP_NAME_HI, language="hi")
            db.add(shop)
            db.commit()
            db.refresh(shop)

        if db.query(Customer).count() == 0:
            demo = [
                ("Sharma", "शर्मा", "9000000001", "hi"),
                ("Ramesh", "रमेश", "9000000002", "hi"),
                ("Sunita", "सुनीता", "9000000003", "hi"),
                ("Imran", "इमरान", "9000000004", "hi"),
                ("Lakshmi", "लक्ष्मी", "9000000005", "en"),
            ]
            for name, name_hi, phone, lang in demo:
                db.add(
                    Customer(
                        shop_id=shop.id,
                        name=name,
                        name_hi=name_hi,
                        phone=phone,
                        language=lang,
                        whatsapp_opt_in=True,
                        created_at=datetime.now(timezone.utc).replace(tzinfo=None),
                    )
                )
            db.commit()
