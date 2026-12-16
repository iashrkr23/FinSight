from app.db.base import Base
from app.db.seed import seed_demo_data
from app.db.session import SessionLocal, engine
import app.models  # noqa: F401


def main() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        user = seed_demo_data(db)
        print(f"Seeded demo user: {user.email} (id={user.id})")
    finally:
        db.close()


if __name__ == "__main__":
    main()
