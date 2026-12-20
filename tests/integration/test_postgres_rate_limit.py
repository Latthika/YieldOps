"""Shared request budgets on a disposable PostgreSQL database."""

import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

DSN = os.environ.get("YIELDOPS_TEST_POSTGRES_DSN")
pytestmark = pytest.mark.skipif(
    not DSN, reason="dedicated PostgreSQL test DSN not configured"
)


def test_shared_rate_limit_is_atomic_across_store_instances():
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import make_conninfo

    from yieldops.api.shared_rate_limit import PostgresRateLimitStore

    schema = "yieldops_rate_test_" + uuid4().hex
    with psycopg.connect(DSN, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    try:
        isolated = make_conninfo(DSN, options=f"-c search_path={schema}")
        stores = [PostgresRateLimitStore(isolated) for _ in range(2)]
        assert all(store.ready() for store in stores)
        with ThreadPoolExecutor(max_workers=4) as executor:
            results = list(
                executor.map(
                    lambda n: stores[n % 2].consume("client", 3, 86400), range(8)
                )
            )
        assert sum(allowed for allowed, _ in results) == 3
        assert all(retry > 0 for _, retry in results)
        assert stores[1].consume("different-client", 3, 86400)[0]
    finally:
        with psycopg.connect(DSN, autocommit=True) as connection:
            connection.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema))
            )
