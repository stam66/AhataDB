"""Native PostgreSQL and MySQL/MariaDB sessions. Credentials stay in the environment."""

import json
import os
import re
from importlib.metadata import version

from ahatadb.backends.render import ENGINES, SQL_MODE, statements
from ahatadb.distributions import SCHEMA_PATHS
from ahatadb.resources import canonical_json, resource_text, sha256

CONNECTION_ENV = {
    "postgresql": "AHATADB_POSTGRES_DSN",
    "mysql": "AHATADB_MYSQL_JSON",
    "mariadb": "AHATADB_MARIADB_JSON",
}


class ServerError(ValueError):
    """Public errors deliberately exclude DSNs and server authentication messages."""


def namespace_name(value):
    if not isinstance(value, str) or re.fullmatch(r"[a-z][a-z0-9_]{0,47}", value) is None:
        raise ValueError(
            "namespace must use 1–48 lowercase ASCII letters/digits/underscores, "
            "starting with a letter"
        )
    return value


def native_sql(engine, module="core"):
    if engine not in ENGINES or module not in SCHEMA_PATHS:
        raise ValueError("unsupported native engine/module")
    return resource_text("schema", f"{engine}/{SCHEMA_PATHS[module]}")


def dialect_identity(engine, modules):
    return sha256(
        canonical_json(
            [(name, sha256(native_sql(engine, name).encode())) for name in ("core", *modules)]
        ).encode()
    )


class Session:
    def __init__(self, engine, *, connection_env=None):
        if engine not in ENGINES:
            raise ValueError("unsupported native engine")
        self.engine = engine
        self.namespace = None
        key = connection_env or CONNECTION_ENV[engine]
        if not os.environ.get(key):
            raise ServerError(f"set the {key} connection environment variable")
        self.connection = None
        try:
            if engine == "postgresql":
                import psycopg

                self.connection = psycopg.connect(
                    os.environ[key], autocommit=False, connect_timeout=10
                )
                self.driver_version = "psycopg/" + version("psycopg")
                self.server_version = self.rows("SHOW server_version")[0]["server_version"]
                if self.connection.info.server_version < 170000:
                    raise ServerError("PostgreSQL 17 or newer is required")
                self.execute("SET client_encoding TO 'UTF8'")
            else:
                import pymysql

                options = json.loads(os.environ[key])
                if not isinstance(options, dict):
                    raise ServerError("MySQL/MariaDB connection options must be a JSON object")
                options.update(
                    charset="utf8mb4",
                    autocommit=True,
                    connect_timeout=10,
                    local_infile=False,
                    binary_prefix=True,
                )
                self.connection = pymysql.connect(**options)
                self.driver_version = "PyMySQL/" + version("PyMySQL")
                self.server_version = self.rows("SELECT @@version AS server_version")[0][
                    "server_version"
                ]
                maria = "mariadb" in self.server_version.lower()
                number = tuple(map(int, re.match(r"(\d+)\.(\d+)", self.server_version).groups()))
                if maria != (engine == "mariadb") or number < ((11, 8) if maria else (8, 4)):
                    raise ServerError("use the matching MySQL 8.4+ or MariaDB 11.8+ engine")
                self.execute("SET SESSION sql_mode = %s", (SQL_MODE,))
                self.execute("SET SESSION foreign_key_checks = 1")
                if maria:
                    self.execute("SET SESSION check_constraint_checks = 1")
                if self.rows("SELECT @@session.foreign_key_checks AS enabled")[0]["enabled"] != 1:
                    raise ServerError("foreign-key enforcement is unavailable")
        except ServerError:
            self.close()
            raise
        except ImportError as exc:
            self.close()
            raise ServerError("install the optional ahatadb[servers] dependencies") from exc
        except Exception as exc:
            self.close()
            raise ServerError(
                f"{engine} connection/setup failed ({type(exc).__name__}); "
                "check the connection environment and server availability"
            ) from exc

    def close(self):
        if self.connection is not None:
            self.connection.close()

    def execute(self, sql, params=None):
        with self.connection.cursor() as cursor:
            cursor.execute(sql, params)

    def many(self, sql, values):
        with self.connection.cursor() as cursor:
            cursor.executemany(sql, values)

    def rows(self, sql, params=None):
        with self.connection.cursor() as cursor:
            cursor.execute(sql, params)
            names = [c[0].lower() for c in cursor.description]
            return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]

    def exists(self, name):
        namespace_name(name)
        key = "schema_name"
        return bool(
            self.rows(f"SELECT {key} FROM information_schema.schemata WHERE {key}=%s", (name,))
        )

    def use(self, name):
        namespace_name(name)
        if self.engine == "postgresql":
            self.execute(f'SET search_path TO "{name}", pg_catalog')
        else:
            self.execute(f"USE `{name}`")
        self.namespace = name

    def create(self, name):
        namespace_name(name)
        if self.exists(name):
            raise FileExistsError("target namespace already exists; choose a new name")
        if self.engine == "postgresql":
            self.execute(f'CREATE SCHEMA "{name}"')
        else:
            collation = "utf8mb4_0900_bin" if self.engine == "mysql" else "utf8mb4_nopad_bin"
            self.execute(f"CREATE DATABASE `{name}` CHARACTER SET utf8mb4 COLLATE {collation}")
        self.namespace = name

    def drop_owned(self, name):
        """Call only for a namespace this build successfully created."""
        namespace_name(name)
        self.execute(
            f'DROP SCHEMA "{name}" CASCADE'
            if self.engine == "postgresql"
            else f"DROP DATABASE `{name}`"
        )
        self.connection.commit()

    def apply(self, modules):
        for name in ("core", *modules):
            for sql in statements(native_sql(self.engine, name)):
                self.execute(sql)

    def objects(self):
        schema = self.namespace
        if self.engine == "postgresql":
            tables = self.rows(
                (
                    "SELECT table_name,table_type FROM information_schema.tables WHERE "
                    "table_schema=%s ORDER BY table_name"
                ),
                (schema,),
            )
            triggers = self.rows(
                (
                    "SELECT t.tgname AS name FROM pg_trigger t JOIN pg_class c ON "
                    "c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE "
                    "n.nspname=%s AND NOT t.tgisinternal ORDER BY name"
                ),
                (schema,),
            )
            functions = self.rows(
                (
                    "SELECT p.proname AS name FROM pg_proc p JOIN pg_namespace n ON "
                    "n.oid=p.pronamespace WHERE n.nspname=%s ORDER BY name"
                ),
                (schema,),
            )
        else:
            tables = self.rows(
                (
                    "SELECT table_name,table_type FROM information_schema.tables WHERE "
                    "table_schema=%s ORDER BY table_name"
                ),
                (schema,),
            )
            triggers = self.rows(
                (
                    "SELECT trigger_name AS name FROM information_schema.triggers WHERE "
                    "trigger_schema=%s ORDER BY trigger_name"
                ),
                (schema,),
            )
            functions = self.rows(
                (
                    "SELECT routine_name AS name FROM information_schema.routines WHERE "
                    "routine_schema=%s ORDER BY routine_name"
                ),
                (schema,),
            )
        return {
            "tables": sorted(r["table_name"] for r in tables if r["table_type"] == "BASE TABLE"),
            "views": sorted(r["table_name"] for r in tables if r["table_type"] == "VIEW"),
            "triggers": sorted(r["name"] for r in triggers),
            "functions": sorted(r["name"] for r in functions),
        }

    def catalogue(self):
        schema = self.namespace
        if self.engine == "postgresql":
            queries = {
                "columns": (
                    "SELECT c.relname,a.attname,format_type(a.atttypid,a.atttypmod) AS "
                    "data_type,a.attnotnull,a.attgenerated,pg_get_expr(d.adbin,d.adrelid) AS "
                    "default_expr FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                    "JOIN pg_attribute a ON a.attrelid=c.oid LEFT JOIN pg_attrdef d ON "
                    "d.adrelid=c.oid AND d.adnum=a.attnum WHERE n.nspname=%s AND c.relkind IN "
                    "('r','v') AND a.attnum>0 AND NOT a.attisdropped ORDER BY c.relname,a.attnum"
                ),
                "constraints": (
                    "SELECT t.relname,c.conname,c.contype,pg_get_constraintdef(c.oid,true) AS "
                    "definition FROM pg_constraint c JOIN pg_class t ON t.oid=c.conrelid JOIN "
                    "pg_namespace n ON n.oid=t.relnamespace WHERE n.nspname=%s ORDER BY "
                    "t.relname,c.conname"
                ),
                "indexes": (
                    "SELECT tablename,indexname,indexdef FROM pg_indexes WHERE schemaname=%s "
                    "ORDER BY tablename,indexname"
                ),
                "views": (
                    "SELECT viewname,definition FROM pg_views WHERE schemaname=%s ORDER BY viewname"
                ),
                "triggers": (
                    "SELECT t.tgname,pg_get_triggerdef(t.oid,true) AS definition FROM "
                    "pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON "
                    "n.oid=c.relnamespace WHERE n.nspname=%s AND NOT t.tgisinternal ORDER BY "
                    "t.tgname"
                ),
                "functions": (
                    "SELECT p.proname,pg_get_functiondef(p.oid) AS definition FROM pg_proc p "
                    "JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname=%s ORDER BY "
                    "p.proname"
                ),
            }
        else:
            queries = {
                "tables": (
                    "SELECT table_name,table_type,engine,row_format,table_collation FROM "
                    "information_schema.tables WHERE table_schema=%s ORDER BY table_name"
                ),
                "columns": (
                    "SELECT table_name,column_name,column_type,is_nullable,column_default,collat"
                    "ion_name,extra,generation_expression FROM information_schema.columns WHERE "
                    "table_schema=%s ORDER BY table_name,ordinal_position"
                ),
                "keys": (
                    "SELECT table_name,constraint_name,column_name,ordinal_position,referenced_t"
                    "able_name,referenced_column_name FROM information_schema.key_column_usage "
                    "WHERE constraint_schema=%s ORDER BY "
                    "table_name,constraint_name,ordinal_position"
                ),
                "foreign_keys": (
                    "SELECT table_name,constraint_name,referenced_table_name,update_rule,delete_"
                    "rule FROM information_schema.referential_constraints WHERE "
                    "constraint_schema=%s ORDER BY table_name,constraint_name"
                ),
                "checks": (
                    "SELECT t.table_name,c.constraint_name,c.check_clause FROM "
                    "information_schema.check_constraints c JOIN "
                    "information_schema.table_constraints t ON "
                    "t.constraint_schema=c.constraint_schema AND "
                    "t.constraint_name=c.constraint_name WHERE c.constraint_schema=%s ORDER BY "
                    "t.table_name,c.constraint_name"
                ),
                "indexes": (
                    "SELECT table_name,index_name,seq_in_index,column_name,non_unique,collation,"
                    "sub_part,index_type FROM information_schema.statistics WHERE "
                    "table_schema=%s ORDER BY table_name,index_name,seq_in_index"
                ),
                "views": (
                    "SELECT table_name,view_definition,check_option,security_type FROM "
                    "information_schema.views WHERE table_schema=%s ORDER BY table_name"
                ),
                "triggers": (
                    "SELECT trigger_name,event_manipulation,event_object_table,action_statement,"
                    "action_orientation,action_timing,sql_mode FROM information_schema.triggers "
                    "WHERE trigger_schema=%s ORDER BY trigger_name"
                ),
            }
        return {name: self.rows(query, (schema,)) for name, query in queries.items()}

    def catalogue_digest(self):
        return sha256(canonical_json(self.catalogue()).encode())


def expected_objects(engine, modules):
    result = {"tables": [], "views": [], "triggers": [], "functions": []}
    for module in ("core", *modules):
        for sql in statements(native_sql(engine, module)):
            match = re.match(r"CREATE (TABLE|VIEW|TRIGGER|FUNCTION) (\w+)", sql)
            if match:
                kind, name = match.groups()
                result[
                    {
                        "TABLE": "tables",
                        "VIEW": "views",
                        "TRIGGER": "triggers",
                        "FUNCTION": "functions",
                    }[kind]
                ].append(name)
    return {key: sorted(names) for key, names in result.items()}
