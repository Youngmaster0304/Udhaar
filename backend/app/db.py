"""Database engine, session factory and demo seed."""
from datetime import datetime, timezone

from sqlalchemy import create_engine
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


def init_db() -> None:
    """Create tables and seed the demo shop + five clearly fake customers."""
    from .models import Customer, Shop

    Base.metadata.create_all(bind=engine)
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
                        created_at=datetime.now(timezone.utc).replace(tzinfo=None),
                    )
                )
            db.commit()
