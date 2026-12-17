"""Author explicit native DDL from audited SQLite definitions, never data rows.

The generated dialect files are checked in and used by native builders. SQLite is
the schema authoring reference, not a SQL dialect sent to another server.
"""

import re
from contextlib import closing

from ahatadb.backends.sqlite import connect, schema_sql
from ahatadb.distributions import MODULE_ORDER, SCHEMA_PATHS
from ahatadb.resources import sha256

ENGINES = ("postgresql", "mysql", "mariadb")
MARKER = "-- ahatadb:statement\n"
SQL_MODE = (
    "STRICT_ALL_TABLES,ONLY_FULL_GROUP_BY,NO_ZERO_DATE,NO_ZERO_IN_DATE,ERROR_FOR"
    "_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION,NO_BACKSLASH_ESCAPES"
)


def statements(text):
    """Read our framed SQL, including native routines with internal semicolons."""
    for part in text.split(MARKER)[1:]:
        value = part.strip()
        if value.startswith("DELIMITER //\n"):
            value = (
                value.removeprefix("DELIMITER //\n")
                .removesuffix("\nDELIMITER ;")
                .removesuffix("//")
            )
        else:
            value = value.removesuffix(";")
        yield value.strip()


def frame(sql, engine):
    if engine != "postgresql" and sql.startswith("CREATE TRIGGER"):
        return MARKER + "DELIMITER //\n" + sql + "//\nDELIMITER ;\n\n"
    return MARKER + sql + ";\n\n"


def checks(sql):
    result = []
    for match in re.finditer(r"\bCHECK\s*\(", sql, re.I):
        start = match.end()
        depth, quoted, i = 1, False, start
        while depth:
            char = sql[i]
            if char == "'":
                if quoted and sql[i + 1 : i + 2] == "'":
                    i += 2
                    continue
                quoted = not quoted
            elif not quoted:
                depth += (char == "(") - (char == ")")
            i += 1
        result.append(sql[start : i - 1])
    return result


def glob_regex(pattern):
    out, i = "^", 0
    while i < len(pattern):
        char = pattern[i]
        if char == "*":
            out += ".*"
        elif char == "?":
            out += "."
        elif char == "[":
            end = pattern.index("]", i + 1)
            out += pattern[i : end + 1]
            i = end
        else:
            out += "[.]" if char == "." else (char if char in "-_ /:" else re.escape(char))
        i += 1
    return out + "$"


def expression(sql, engine):
    op = "~" if engine == "postgresql" else "REGEXP"
    atom = r"(?:[a-zA-Z_][\w.]*|substr\([^()]*\))"
    pattern = rf"({atom})\s+(NOT\s+)?GLOB\s+'([^']*)'"

    def glob(match):
        value, negate, original = match.groups()
        regex = glob_regex(original)
        # A dot-all end guard is absolute even for a final newline, and avoids
        # MySQL CHECK's backslash reparsing bug (Oracle bug #112179).
        regex = "(?s)^" + regex[1:-1] + "$(?!.)"
        expr = f"{value} {op} '{regex}'"
        return f"NOT ({expr})" if negate else f"({expr})"

    sql = re.sub(pattern, glob, sql, flags=re.I)
    if engine == "postgresql":
        sql = re.sub(r"\bIS NOT\b(?!\s+NULL)", "IS DISTINCT FROM", sql, flags=re.I)
        sql = re.sub(r"json_valid\((\w+)\)", r"(\1 IS JSON)", sql)
    else:
        operand = r"(?:\([^()]*\)|[a-zA-Z_][\w.]*|'[^']*')"
        sql = re.sub(
            rf"({operand})\s+IS NOT\s+(?!NULL\b)({operand})", r"NOT (\1 <=> \2)", sql, flags=re.I
        )
        sql = re.sub(r"\blength\(", "char_length(", sql, flags=re.I)
    return sql.replace("length(content)", "octet_length(content)").replace(
        "char_octet_length", "octet_length"
    )


def catalogue():
    objects, ownership = [], {}
    with closing(connect()) as connection:
        for module in ("core", *MODULE_ORDER):
            before = {(r["type"], r["name"]) for r in objects}
            connection.executescript(schema_sql(module))
            for row in connection.execute(
                "SELECT type,name,tbl_name,sql FROM sqlite_master WHERE name NOT LIKE "
                "'sqlite_%' ORDER BY rowid"
            ):
                if (row["type"], row["name"]) not in before:
                    entry = dict(row)
                    objects.append(entry)
                    ownership[row["name"]] = module
        tables = {}
        for obj in objects:
            if obj["type"] != "table":
                continue
            name = obj["name"]
            columns = [dict(r) for r in connection.execute(f"PRAGMA table_info({name})")]
            indexes = []
            for idx in connection.execute(f"PRAGMA index_list({name})"):
                value = dict(idx)
                value["columns"] = [
                    r["name"] for r in connection.execute(f"PRAGMA index_info({idx['name']})")
                ]
                if idx["origin"] == "u":
                    indexes.append(value["columns"])
            groups = {}
            for fk in connection.execute(f"PRAGMA foreign_key_list({name})"):
                groups.setdefault(fk["id"], []).append(dict(fk))
            tables[name] = {
                "columns": columns,
                "unique": indexes,
                "foreign_keys": list(groups.values()),
                "sql": obj["sql"],
            }
    return objects, tables, ownership


def key_columns(tables, objects):
    keys = set()
    for name, table in tables.items():
        keys.update((name, c["name"]) for c in table["columns"] if c["pk"])
        for key in table["unique"]:
            keys.update((name, c) for c in key)
    for obj in objects:
        if obj["type"] == "index":
            cols = re.search(r"\(([^)]+)\)", obj["sql"])[1].split(",")
            keys.update((obj["tbl_name"], c.strip()) for c in cols)
    for name, table in tables.items():
        for fk in table["foreign_keys"]:
            parent = fk[0]["table"]
            parent_pk = [
                c["name"]
                for c in sorted(tables[parent]["columns"], key=lambda c: c["pk"])
                if c["pk"]
            ]
            for i, row in enumerate(sorted(fk, key=lambda r: r["seq"])):
                keys.add((name, row["from"]))
                keys.add((parent, row["to"] or parent_pk[i]))
    return keys


def native_table(name, table, tables, engine, keys, partials):
    primary = [c["name"] for c in sorted(table["columns"], key=lambda c: c["pk"]) if c["pk"]]
    lines = []
    for column in table["columns"]:
        key, kind = column["name"], column["type"]
        types = {
            "INTEGER": "BIGINT",
            "REAL": "DOUBLE PRECISION" if engine == "postgresql" else "DOUBLE",
            "BLOB": "BYTEA" if engine == "postgresql" else "LONGBLOB",
        }
        if kind == "TEXT":
            sql_type = (
                'TEXT COLLATE "C"'
                if engine == "postgresql"
                else ("VARCHAR(191)" if (name, key) in keys else "LONGTEXT")
            )
        else:
            sql_type = types[kind]
        lines.append(
            f"    {key} {sql_type}" + (" NOT NULL" if column["notnull"] or column["pk"] else "")
        )
    for index in partials:
        helper = "uq_guard_" + sha256(index["name"].encode())[:10]
        condition = re.search(r" WHERE (.+)$", index["sql"], re.S)[1]
        lines.append(
            f"    {helper} BIGINT GENERATED ALWAYS AS "
            f"(CASE WHEN {condition} THEN 1 ELSE NULL END) STORED INVISIBLE"
        )
    lines.append("    PRIMARY KEY (" + ", ".join(primary) + ")")
    for i, key in enumerate(table["unique"]):
        lines.append(f"    CONSTRAINT uq_{name}_{i} UNIQUE (" + ", ".join(key) + ")")
    for i, fk in enumerate(table["foreign_keys"]):
        fk = sorted(fk, key=lambda r: r["seq"])
        parent = fk[0]["table"]
        parent_pk = [
            c["name"] for c in sorted(tables[parent]["columns"], key=lambda c: c["pk"]) if c["pk"]
        ]
        src = ", ".join(r["from"] for r in fk)
        dst = ", ".join(r["to"] or parent_pk[j] for j, r in enumerate(fk))
        lines.append(
            f"    CONSTRAINT fk_{name}_{i} FOREIGN KEY ({src}) REFERENCES {parent} ({dst}) "
            f"ON DELETE {fk[0]['on_delete']}"
        )
    for i, check in enumerate(checks(table["sql"])):
        lines.append(f"    CONSTRAINT ck_{name}_{i} CHECK (" + expression(check, engine) + ")")
    suffix = (
        ""
        if engine == "postgresql"
        else (
            " ENGINE=InnoDB ROW_FORMAT=DYNAMIC DEFAULT CHARSET=utf8mb4 COLLATE="
            + ("utf8mb4_0900_bin" if engine == "mysql" else "utf8mb4_nopad_bin")
        )
    )
    return f"CREATE TABLE {name} (\n" + ",\n".join(lines) + "\n)" + suffix


def trigger(sql, engine):
    match = re.fullmatch(
        (
            "CREATE TRIGGER (\\w+)\\s+BEFORE (INSERT|UPDATE)(?: OF \\w+)? ON (\\w+)\\s+WHEN "
            "(.*?)\\s+BEGIN\\s+SELECT RAISE\\(ABORT, '([^']*)'\\)(.*?)\\s*;\\s*END"
        ),
        sql,
        re.S,
    )
    if not match:
        raise ValueError("unrecognised trigger definition")
    name, event, table, condition, message, where = match.groups()
    if where.strip():
        condition = f"({condition}) AND ({where.strip().removeprefix('WHERE').strip()})"
    condition = expression(condition, engine)
    if engine == "postgresql":
        function = "fn_" + sha256(name.encode())[:24]
        body = (
            f"CREATE FUNCTION {function}() RETURNS trigger LANGUAGE plpgsql "
            "SET search_path FROM CURRENT AS $ahatadb$\nBEGIN\n"
            f"    IF {condition} THEN\n"
            f"        RAISE EXCEPTION USING ERRCODE = '23514', MESSAGE = '{message}';\n"
            "    END IF;\n    RETURN NEW;\nEND;\n$ahatadb$"
        )
        return [
            body,
            f"CREATE TRIGGER {name} BEFORE {event} ON {table} "
            f"FOR EACH ROW EXECUTE FUNCTION {function}()",
        ]
    return [
        f"CREATE TRIGGER {name} BEFORE {event} ON {table} FOR EACH ROW\nBEGIN\n"
        f"    IF {condition} THEN\n"
        f"        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '{message}';\n"
        "    END IF;\nEND"
    ]


def render(engine):
    if engine not in ENGINES:
        raise ValueError("unsupported engine")
    objects, tables, ownership = catalogue()
    keys = key_columns(tables, objects)
    rendered = {
        m: f"-- AhataDB {engine} dialect 0.1.0; generated by scripts/render_server_schemas.py.\n\n"
        for m in ("core", *MODULE_ORDER)
    }
    if engine != "postgresql":
        rendered["core"] += frame(f"SET SESSION sql_mode = '{SQL_MODE}'", engine)
    for obj in objects:
        module = ownership[obj["name"]]
        sql = obj["sql"]
        if obj["type"] == "table":
            partials = (
                []
                if engine == "postgresql"
                else [
                    i
                    for i in objects
                    if i["type"] == "index"
                    and i["tbl_name"] == obj["name"]
                    and " WHERE " in i["sql"]
                ]
            )
            output = [
                native_table(obj["name"], tables[obj["name"]], tables, engine, keys, partials)
            ]
        elif obj["type"] == "trigger":
            output = trigger(sql, engine)
        elif obj["type"] == "index" and " WHERE " in sql and engine != "postgresql":
            match = re.fullmatch(
                r"CREATE UNIQUE INDEX (\w+)\s+ON (\w+)\(([^)]+)\) WHERE (.+)", sql, re.S
            )
            if not match:
                raise ValueError("unrecognised partial index")
            name, table, cols, _ = match.groups()
            output = [
                f"CREATE UNIQUE INDEX {name} ON {table} "
                f"({cols}, uq_guard_{sha256(name.encode())[:10]})"
            ]
        else:
            sql = expression(sql, engine)
            if obj["type"] == "view":
                # Explicit projections keep MySQL's generated uniqueness helpers
                # out of public views and preserve identical column order.
                for alias in set(re.findall(r"\b(\w+)\.\*", sql)):
                    source = re.search(rf"(?:FROM|JOIN)\s+(\w+)\s+{alias}\b", sql)
                    if source is None or source[1] not in tables:
                        raise ValueError("cannot resolve view wildcard")
                    columns = ", ".join(
                        f"{alias}.{c['name']}" for c in tables[source[1]]["columns"]
                    )
                    sql = sql.replace(alias + ".*", columns)
            if engine == "postgresql" and obj["type"] == "view":
                sql = re.sub(
                    r"\((\w+\.content_sha256 IS NOT NULL)\) AS is_embedded",
                    r"CASE WHEN \1 THEN 1 ELSE 0 END AS is_embedded",
                    sql,
                )
            output = [sql]
        for stmt in output:
            rendered[module] += frame(stmt, engine)
    text_type = 'TEXT COLLATE "C"' if engine == "postgresql" else "VARCHAR(191)"
    metadata = (
        "CREATE TABLE meta_backend (build_id BIGINT PRIMARY KEY CHECK (build_id = 1), "
        f"backend_name {text_type} NOT NULL, backend_schema_version {text_type} NOT NULL, "
        f"dialect_sha256 {text_type} NOT NULL, catalogue_sha256 {text_type} NOT NULL, "
        f"server_version {text_type} NOT NULL, driver_version {text_type} NOT NULL, "
        f"adapter_identity {text_type} NOT NULL, driver_lock_sha256 {text_type} NOT NULL)"
    )
    if engine != "postgresql":
        metadata += " ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=" + (
            "utf8mb4_0900_bin" if engine == "mysql" else "utf8mb4_nopad_bin"
        )
    rendered["core"] += frame(metadata, engine)
    return {SCHEMA_PATHS[m]: text for m, text in rendered.items()}
