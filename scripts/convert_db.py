"""Copy the data of one LARIS database into a new one with the layout of another version (docs/ENTERPRISE.md, "Update channels"). Run by `laris.cmd channel release --now`, never by hand.
  convert_db.py --code FOLDER_OF_THAT_VERSION --to NEW_DATABASE       DATABASE_URL: the database that is copied. LARIS must be off
The new database is empty and gets the layout that version makes itself. Then every table and column both know is copied and compared, content and all. It prints what stays behind:
names of tables and columns and how many rows, never a row. Any difference or refusal ends with an error, and the old database is only ever read."""
import argparse
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import psycopg
from psycopg import sql

OWN = {"schema_migrations"}  # says which changes this layout has had: always the new database's own


def tables(c) -> dict[str, dict[str, str]]:
    """table -> {column: its type}, without columns the database works out itself."""
    out: dict = {}
    for t, col, typ in c.execute("""select c.relname, a.attname, format_type(a.atttypid, null) from pg_class c join pg_attribute a on a.attrelid = c.oid
                                    where c.relnamespace = 'public'::regnamespace and c.relkind in ('r', 'p') and not c.relispartition and a.attnum > 0 and not a.attisdropped and a.attgenerated = ''
                                    order by c.relname, a.attnum"""):
        out.setdefault(t, {})[col] = typ
    return {t: v for t, v in out.items() if t not in OWN}


def print_of(c, table: str, cols: list[str]) -> tuple:
    """How many rows, and a sum over the content of all of them that does not depend on their order."""
    return c.execute(sql.SQL("select count(*), coalesce(sum(hashtextextended(row({})::text, 0)::numeric), 0) from {}").format(sql.SQL(", ").join(map(sql.Identifier, cols)), sql.Identifier(table))).fetchone()


def convert(old, new) -> list[str]:
    """Two open connections -> what stayed behind, in words. Everything in one transaction on the new side."""
    old.execute("set transaction isolation level repeatable read, read only")
    for c in old, new:
        c.execute("select set_config('laris.tenant', '*', true), set_config('laris.role', 'owner', true), set_config('timezone', 'UTC', true), set_config('datestyle', 'ISO', true), set_config('extra_float_digits', '3', true)")
    new.execute("set local session_replication_role = replica")  # no triggers and no order to keep: the rows were right where they come from
    have, want, left = tables(old), tables(new), []
    both = [t for t in want if t in have]
    if both:
        new.execute(sql.SQL("truncate {}").format(sql.SQL(", ").join(map(sql.Identifier, both))) + sql.SQL(" cascade"))  # what a new database brings along is in the old one too
    for t in both:
        cols = [x for x in want[t] if x in have[t]]
        names = sql.SQL(", ").join(map(sql.Identifier, cols))
        try:
            with old.cursor().copy(sql.SQL("copy (select {} from {}) to stdout").format(names, sql.Identifier(t))) as src, new.cursor().copy(sql.SQL("copy {} ({}) from stdin").format(sql.Identifier(t), names)) as dst:
                for chunk in src:
                    dst.write(chunk)
        except psycopg.Error as e:  # its text can hold a row: only its kind and the names
            raise SystemExit(f"ERROR: {t} holds something that version does not know ({e.diag.constraint_name or e.diag.column_name or type(e).__name__}). Nothing was changed.") from None
        if print_of(old, t, cols) != print_of(new, t, cols):
            raise SystemExit(f"ERROR: the copy of {t} is not the same as the original. Nothing was changed.")
        for x in [x for x in have[t] if x not in want[t]]:
            usual = old.execute("select pg_get_expr(d.adbin, d.adrelid) from pg_attrdef d join pg_attribute a on a.attrelid = d.adrelid and a.attnum = d.adnum where d.adrelid = %s::regclass and a.attname = %s", (f'public."{t}"', x)).fetchone()
            if n := old.execute(sql.SQL("select count(*) from {} where {c} is not null and {c} is distinct from ({})").format(sql.Identifier(t), sql.SQL(usual[0] if usual else "null"), c=sql.Identifier(x))).fetchone()[0]:
                left.append(f"{t}.{x}: {n} values")
    for t in [t for t in have if t not in want]:
        if n := old.execute(sql.SQL("select count(*) from {}").format(sql.Identifier(t))).fetchone()[0]:
            left.append(f"{t}: {n} rows")
    seqs = lambda c: {r[0] for r in c.execute("select relname from pg_class where relnamespace = 'public'::regnamespace and relkind = 'S'")}  # noqa: E731
    for s in sorted(seqs(old) & seqs(new)):  # so that the next number is not one that is taken
        at, used = old.execute(sql.SQL("select last_value, is_called from {}").format(sql.Identifier(s))).fetchone()
        new.execute("select setval(%s::regclass, %s, %s)", (f'public."{s}"', at, used))
    print(f"{len(both)} tables copied and compared.")
    return left


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="convert_db")
    p.add_argument("--code", required=True)
    p.add_argument("--to", required=True)
    a = p.parse_args(argv)
    source = os.environ["DATABASE_URL"]
    target = urlunsplit(urlsplit(source)._replace(path="/" + a.to))
    sys.path.insert(0, str(Path(a.code).resolve()))  # that version's own program makes its layout
    os.environ.pop("SEED", None)
    from src import db
    db.apply_schema(seed=False, at=target)
    with psycopg.connect(source, connect_timeout=15) as old, psycopg.connect(target, connect_timeout=15) as new:
        left = convert(old, new)
        old.rollback()
    for x in left:
        print("STAYS BEHIND " + x)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
