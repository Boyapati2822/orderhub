import pytest
from sqlalchemy import create_engine, text
from testcontainers.community.postgres import PostgresContainer

from services.orders.tables import Base


@pytest.fixture(scope="session")
def engine():
    with PostgresContainer("pgvector/pgvector:pg16", driver="psycopg") as postgres:
        engine = create_engine(postgres.get_connection_url())
        Base.metadata.create_all(engine)
        yield engine
        engine.dispose()


@pytest.fixture(autouse=True)
def clean_tables(engine):
    with engine.begin() as conn:
        conn.execute(
            text("TRUNCATE order_items, orders, products, customers RESTART IDENTITY")
        )
