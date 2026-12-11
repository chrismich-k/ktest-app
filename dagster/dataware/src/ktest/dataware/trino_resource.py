from collections.abc import Generator
from contextlib import contextmanager

import dagster as dg
import trino
from trino.dbapi import Connection


class TrinoResource(dg.ConfigurableResource):
    """Trino connection with the same settings dbt uses (dbt/profiles.yml)."""

    host: str
    port: int
    http_scheme: str
    # "ldap" (password, needs https) or "none"
    auth_method: str
    user: str
    password: str
    catalog: str

    @contextmanager
    def connect(self) -> Generator[Connection, None, None]:
        auth = (
            trino.auth.BasicAuthentication(self.user, self.password)
            if self.auth_method == "ldap"
            else None
        )
        connection = trino.dbapi.connect(
            host=self.host,
            port=self.port,
            http_scheme=self.http_scheme,
            user=self.user,
            auth=auth,
            catalog=self.catalog,
        )
        try:
            yield connection
        finally:
            connection.close()
