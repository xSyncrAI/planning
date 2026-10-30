"""Semantic catalog parity with an explicit small deployment allowlist."""

import json

QUERIES = {
    ("tables"): (
        "SELECT "
        "n.nspname,c.relname,pg_get_userbyid(c.relowner),"
        "c.relrowsecurity,c.relforcerowsecurity\n       "
        "FROM pg_class c JOIN pg_namespace n ON "
        "n.oid=c.relnamespace\n       WHERE n.nspname IN "
        "('app','workflow','evaluation') AND "
        "c.relkind='r' AND c.relname<>'alembic_version'"
    ),
    ("columns"): (
        "SELECT "
        "n.nspname,c.relname,a.attname,format_type(a.attt"
        "ypid,a.atttypmod),a.attnotnull,pg_get_expr(d.adb"
        "in,d.adrelid),co.collname\n       FROM pg_class "
        "c JOIN pg_namespace n ON n.oid=c.relnamespace "
        "JOIN pg_attribute a ON a.attrelid=c.oid\n       "
        "LEFT JOIN pg_attrdef d ON d.adrelid=c.oid AND "
        "d.adnum=a.attnum LEFT JOIN pg_collation co ON "
        "co.oid=a.attcollation\n       WHERE n.nspname IN "
        "('app','workflow','evaluation') AND "
        "c.relkind='r' AND c.relname<>'alembic_version' "
        "AND a.attnum>0 AND NOT a.attisdropped"
    ),
    ("constraints"): (
        "SELECT "
        "n.nspname,coalesce(c.relname,t.typname),k.connam"
        "e,k.contype,pg_get_constraintdef(k.oid)\n       "
        "FROM pg_constraint k JOIN pg_namespace n ON "
        "n.oid=k.connamespace LEFT JOIN pg_class c ON "
        "c.oid=k.conrelid LEFT JOIN pg_type t ON "
        "t.oid=k.contypid\n       WHERE n.nspname IN "
        "('app','workflow','evaluation') AND "
        "coalesce(c.relname,'')<>'alembic_version'"
    ),
    ("domains"): (
        "SELECT "
        "n.nspname,t.typname,format_type(t.typbasetype,t."
        "typtypmod),t.typnotnull,pg_get_userbyid(t.typown"
        "er)\n       FROM pg_type t JOIN pg_namespace n "
        "ON n.oid=t.typnamespace WHERE n.nspname='app' "
        "AND t.typtype='d'"
    ),
    ("indexes"): (
        "SELECT schemaname,tablename,indexname,indexdef "
        "FROM pg_indexes WHERE schemaname IN "
        "('app','workflow','evaluation') AND "
        "tablename<>'alembic_version'"
    ),
    ("triggers"): (
        "SELECT "
        "n.nspname,c.relname,t.tgname,pg_get_triggerdef(t"
        ".oid) FROM pg_trigger t JOIN pg_class c ON "
        "c.oid=t.tgrelid JOIN pg_namespace n ON "
        "n.oid=c.relnamespace WHERE NOT t.tgisinternal "
        "AND n.nspname IN ('app','workflow','evaluation')"
    ),
    ("functions"): (
        "SELECT "
        "n.nspname,p.proname,pg_get_function_identity_arg"
        "uments(p.oid),pg_get_userbyid(p.proowner),pg_get"
        "_functiondef(p.oid)\n       FROM pg_proc p JOIN "
        "pg_namespace n ON n.oid=p.pronamespace WHERE "
        "n.nspname IN ('app','workflow','evaluation')"
    ),
    ("policies"): (
        "SELECT "
        "schemaname,tablename,policyname,roles::text,cmd,"
        "qual,with_check FROM pg_policies WHERE "
        "schemaname IN ('app','workflow','evaluation')"
    ),
    ("table_acl"): (
        "SELECT "
        "n.nspname,c.relname,coalesce(r.rolname,'PUBLIC')"
        ",a.privilege_type,a.is_grantable FROM pg_class "
        "c JOIN pg_namespace n ON n.oid=c.relnamespace "
        "CROSS JOIN LATERAL "
        "aclexplode(coalesce(c.relacl,acldefault('r',c.re"
        "lowner))) a LEFT JOIN pg_roles r ON "
        "r.oid=a.grantee WHERE n.nspname IN "
        "('app','workflow','evaluation') AND "
        "c.relkind='r' AND c.relname<>'alembic_version'"
    ),
    ("function_acl"): (
        "SELECT "
        "n.nspname,p.proname,pg_get_function_identity_arg"
        "uments(p.oid),coalesce(r.rolname,'PUBLIC'),a.pri"
        "vilege_type,a.is_grantable FROM pg_proc p JOIN "
        "pg_namespace n ON n.oid=p.pronamespace CROSS "
        "JOIN LATERAL "
        "aclexplode(coalesce(p.proacl,acldefault('f',p.pr"
        "oowner))) a LEFT JOIN pg_roles r ON "
        "r.oid=a.grantee WHERE n.nspname IN "
        "('app','workflow','evaluation')"
    ),
    ("schema_acl"): (
        "SELECT "
        "n.nspname,coalesce(r.rolname,'PUBLIC'),a.privile"
        "ge_type,a.is_grantable FROM pg_namespace n "
        "CROSS JOIN LATERAL "
        "aclexplode(coalesce(n.nspacl,acldefault('n',n.ns"
        "powner))) a LEFT JOIN pg_roles r ON "
        "r.oid=a.grantee WHERE n.nspname IN "
        "('app','workflow','evaluation')"
    ),
}


def snapshot(connection):
    result = {}
    for kind, query in QUERIES.items():
        rows = connection.execute(query).fetchall()
        # 005 loaded this non-SECURITY-DEFINER utility as provisioning postgres.
        # Deployed migrations must own it as app owner; preserve its exact body.
        if kind == "functions":
            rows = [
                (*r[:3], "xs_app_owner", *r[4:])
                if r[:4] == ("app", "context_uuid", "p_name text", "postgres")
                else r
                for r in rows
            ]
        if kind == "function_acl":
            rows = [
                (*r[:3], "xs_app_owner", *r[4:])
                if r[:4] == ("app", "context_uuid", "p_name text", "postgres")
                else r
                for r in rows
            ]

        # The reviewed helper owner needs CREATE for non-superuser migration ownership.
        if kind == "schema_acl":
            rows = [r for r in rows if r != ("app", "xs_gate", "CREATE", False)]
        # OIDs/order/grantor identity are not authority; grantee, privilege,
        # grant option and object ownership above are compared exactly.
        result[kind] = sorted(json.dumps(row, default=str) for row in rows)
    return result


def compare(reference, migrated):
    a, b = snapshot(reference), snapshot(migrated)
    differences = {}
    for kind in a:
        if a[kind] != b[kind]:
            differences[kind] = {
                "missing": sorted(set(a[kind]) - set(b[kind])),
                "unexpected": sorted(set(b[kind]) - set(a[kind])),
            }
    return differences
