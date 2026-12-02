"""Structural signature for an App database at a pinned migration boundary."""

import json
from hashlib import sha256

from sqlalchemy import text


# Keep UNION identities as text: a schema name in the first arm would otherwise
# coerce qualified names to PostgreSQL's 63-byte name type.
_CATALOG_QUERY = """
WITH namespaces AS (
    SELECT oid, nspname
    FROM pg_namespace
    WHERE nspname NOT LIKE 'pg_%' AND nspname <> 'information_schema'
), relations AS (
    SELECT c.*, n.nspname
    FROM pg_class c JOIN namespaces n ON n.oid = c.relnamespace
    WHERE c.relkind IN ('r','p','f','v','m','S','c')
), objects AS (
    SELECT 'schema' AS kind, nspname::text AS identity, '{}'::jsonb AS definition
    FROM namespaces
    UNION ALL
    SELECT 'relation', format('%I.%I', nspname, relname),
           jsonb_build_array(relkind, relpersistence, relrowsecurity, relforcerowsecurity,
               relreplident, reloptions, pg_get_partkeydef(oid),
               pg_get_expr(relpartbound, oid),
               CASE WHEN relkind IN ('v','m') THEN pg_get_viewdef(oid) END)
    FROM relations
    UNION ALL
    SELECT 'inheritance', format('%I.%I/%I.%I', c.nspname,c.relname,p.nspname,p.relname),
           to_jsonb(i.inhseqno)
    FROM pg_inherits i JOIN relations c ON c.oid=i.inhrelid
    JOIN relations p ON p.oid=i.inhparent
    UNION ALL
    SELECT 'column', format('%I.%I.%I', r.nspname, r.relname, a.attname),
           jsonb_build_array(a.attnum, format_type(a.atttypid,a.atttypmod),
               a.attnotnull, a.attidentity, a.attgenerated, col.collname,
               pg_get_expr(d.adbin,d.adrelid))
    FROM relations r JOIN pg_attribute a ON a.attrelid=r.oid
    LEFT JOIN pg_attrdef d ON d.adrelid=r.oid AND d.adnum=a.attnum
    LEFT JOIN pg_collation col ON col.oid=a.attcollation
    WHERE a.attnum>0 AND NOT a.attisdropped
    UNION ALL
    SELECT 'constraint', format('%I.%I.%I', r.nspname, r.relname, c.conname),
           jsonb_build_array(pg_get_constraintdef(c.oid),c.convalidated)
    FROM pg_constraint c JOIN relations r ON r.oid=c.conrelid
    UNION ALL
    SELECT 'index', format('%I.%I', r.nspname, i.relname),
           jsonb_build_array(pg_get_indexdef(x.indexrelid),x.indisvalid,x.indisready)
    FROM pg_index x JOIN relations r ON r.oid=x.indrelid
    JOIN pg_class i ON i.oid=x.indexrelid
    UNION ALL
    SELECT 'trigger', format('%I.%I.%I', r.nspname,r.relname,t.tgname),
           jsonb_build_array(pg_get_triggerdef(t.oid),t.tgenabled)
    FROM pg_trigger t JOIN relations r ON r.oid=t.tgrelid WHERE NOT t.tgisinternal
    UNION ALL
    SELECT 'routine', format('%I.%I(%s)',n.nspname,p.proname,pg_get_function_identity_arguments(p.oid)),
           to_jsonb(pg_get_functiondef(p.oid))
    FROM pg_proc p JOIN namespaces n ON n.oid=p.pronamespace WHERE p.prokind IN ('f','p','w')
    UNION ALL
    SELECT 'sequence',format('%I.%I',r.nspname,r.relname),
           jsonb_build_array(format_type(s.seqtypid,NULL),s.seqstart,s.seqincrement,
               s.seqmax,s.seqmin,s.seqcache,s.seqcycle)
    FROM pg_sequence s JOIN relations r ON r.oid=s.seqrelid
    UNION ALL
    SELECT 'policy',format('%I.%I.%I',r.nspname,r.relname,p.polname),
           jsonb_build_array(p.polcmd,p.polpermissive,
               pg_get_expr(p.polqual,p.polrelid),pg_get_expr(p.polwithcheck,p.polrelid),
               ARRAY(SELECT CASE WHEN role_id=0 THEN 'PUBLIC' ELSE pg_get_userbyid(role_id)::text END
                   FROM unnest(p.polroles) AS role_id ORDER BY 1))
    FROM pg_policy p JOIN relations r ON r.oid=p.polrelid
    UNION ALL
    SELECT 'type',format('%I.%I',n.nspname,t.typname),
           jsonb_build_array(t.typtype,format_type(t.typbasetype,t.typtypmod),t.typnotnull,
               t.typdefault,(SELECT jsonb_agg(e.enumlabel ORDER BY e.enumsortorder)
               FROM pg_enum e WHERE e.enumtypid=t.oid))
    FROM pg_type t JOIN namespaces n ON n.oid=t.typnamespace
    WHERE t.typtype IN ('e','d')
    UNION ALL
    SELECT 'extension',extname,jsonb_build_array(extversion,n.nspname)
    FROM pg_extension e JOIN pg_namespace n ON n.oid=e.extnamespace
)
SELECT kind, identity, definition::text
FROM objects ORDER BY kind COLLATE "C", identity COLLATE "C"
"""


def app_catalog_digest(conn):
    """Hash schema definitions and enforcement state without reading App rows."""
    rows = [tuple(row) for row in conn.execute(text(_CATALOG_QUERY))]
    return sha256(json.dumps(rows, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
