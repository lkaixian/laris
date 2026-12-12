-- An owner can delete their business (src/api/closing.py): scheduled 7 days ahead, then erased by the scheduler.
alter table tenants add column if not exists delete_after timestamptz;
alter table email_codes drop constraint if exists email_codes_purpose_check;
alter table email_codes add constraint email_codes_purpose_check check (purpose in ('verify', 'reset', 'delete'));

-- Erases one business, only once its date has passed. Runs as the schema owner because it must switch off the append-only triggers
-- (audit log, payments, stock moves) inside this transaction. Tables are found from the catalogue, so new ones are covered.
create or replace function laris_purge_tenant(t uuid) returns void language plpgsql security definer set search_path = public as $$
declare
  tbls regclass[] := array['tenants'::regclass];
  conds text[] := array[format('id = %L', t)];
  r record; i int; n bigint; done bigint; failed int; tb regclass; prior text := current_setting('laris.tenant', true);
begin
  if not exists (select 1 from tenants where id = t and delete_after <= now()) then
    raise exception 'business is not due for deletion';
  end if;
  perform set_config('laris.tenant', '*', true);
  for r in select c.oid::regclass as tbl from pg_class c join pg_attribute a on a.attrelid = c.oid and a.attname = 'tenant_id' and not a.attisdropped
           where c.relnamespace = 'public'::regnamespace and c.relkind in ('r', 'p') loop
    tbls := tbls || r.tbl; conds := conds || format('tenant_id = %L', t);
  end loop;
  -- child tables with no tenant_id of their own (document lines and the like), found through their foreign keys, however deep
  i := 1;
  while i <= array_length(tbls, 1) loop
    for r in select k.conrelid::regclass as child,
                    (select string_agg(quote_ident(attname), ',' order by o) from unnest(k.conkey) with ordinality u(num, o) join pg_attribute on attrelid = k.conrelid and attnum = num) as cc,
                    (select string_agg(quote_ident(attname), ',' order by o) from unnest(k.confkey) with ordinality u(num, o) join pg_attribute on attrelid = k.confrelid and attnum = num) as pc
             from pg_constraint k where k.contype = 'f' and k.confrelid = tbls[i] and k.conrelid <> k.confrelid
                  and not exists (select 1 from pg_attribute where attrelid = k.conrelid and attname = 'tenant_id' and not attisdropped) loop
      tbls := tbls || r.child; conds := conds || format('(%s) in (select %s from %s where %s)', r.cc, r.pc, tbls[i], conds[i]);
    end loop;
    i := i + 1;
  end loop;
  foreach tb in array tbls loop execute format('alter table %s disable trigger user', tb); end loop;
  loop  -- foreign keys decide the order: keep passing over the list until nothing is refused
    done := 0; failed := 0;
    for i in reverse array_length(tbls, 1)..2 loop
      begin
        execute format('delete from %s where %s', tbls[i], conds[i]);
        get diagnostics n = row_count; done := done + n;
      exception when foreign_key_violation or restrict_violation then failed := failed + 1;
      end;
    end loop;
    exit when failed = 0;
    if done = 0 then raise exception 'business data is still referenced'; end if;
  end loop;
  delete from tenants where id = t;
  foreach tb in array tbls loop execute format('alter table %s enable trigger user', tb); end loop;
  perform set_config('laris.tenant', coalesce(prior, ''), true);
end $$;
