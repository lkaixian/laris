-- Cross-border phase 5: what happened to a shipment, and fair reviews. Numbers come only from shipments recorded on LARIS (created when the owner chose a company).
-- Per-company figures are published only from 5 or more finished, non-excluded shipments; hiding a review hides text only, never a number.
alter table shipments add column if not exists excluded boolean not null default false;      -- the owner's email domain matches the company's: never counted
alter table shipments add column if not exists total_paid numeric(14,2) check (total_paid > 0);
alter table shipments add column if not exists paid_currency char(3) check (paid_currency ~ '^[A-Z]{3}$');
alter table shipments add column if not exists problems text[] not null default '{}' check (problems <@ array['late','damaged','extra_charges','paperwork','communication','other']);
alter table shipments add column if not exists outcome_at timestamptz;
create table if not exists shipment_reviews (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references tenants,
  shipment_id uuid not null,
  company_id uuid not null references shipping_companies,
  rating smallint check (rating between 1 and 5),
  body text check (length(body) between 2 and 300),
  hidden_at timestamptz,                               -- set only by the platform admin; the rating still counts
  reply text check (length(reply) between 2 and 300),  -- one public reply, by the company, through its private link
  replied_at timestamptz,
  reply_token_hash text unique,
  reply_expires_at timestamptz,
  created_at timestamptz not null default now(),
  check (rating is not null or body is not null),
  unique (tenant_id, shipment_id),
  foreign key (tenant_id, shipment_id) references shipments (tenant_id, id) on delete cascade
);
alter table shipment_reviews enable row level security;
alter table shipment_reviews force row level security;
drop policy if exists tenant_scope on shipment_reviews;
create policy tenant_scope on shipment_reviews using (laris_tenant_ok(tenant_id)) with check (laris_tenant_ok(tenant_id));

-- reliability now ignores excluded shipments
create or replace function shipping_reliability(p_ids uuid[]) returns jsonb
language plpgsql security definer stable set search_path = public, pg_temp
as $$
declare o text := coalesce(current_setting('laris.tenant', true), ''); res jsonb;
begin
  if o = '' then return '{}'::jsonb; end if;
  perform set_config('laris.tenant', '*', true);
  select coalesce(jsonb_object_agg(company_id::text, jsonb_build_object('n', n, 'on_time', ok)), '{}'::jsonb) into res
    from (select company_id, count(*) n, count(*) filter (where quoted_transit_days is not null and delivered_on <= ship_on + quoted_transit_days) ok from shipments
          where company_id = any(p_ids) and delivered_on is not null and ship_on is not null and not excluded group by company_id having count(distinct tenant_id) >= 3) x;  -- one business cannot build a record alone
  perform set_config('laris.tenant', o, true);
  return res;
end $$;

-- What a business may see about a company: only companies with 5 or more finished shipments from at least 3 different businesses appear, with counts and shares (rating and extra-charge shares only from 5 answers), and visible review text (no date, no tenant, no person).
create or replace function shipping_stats() returns jsonb
language plpgsql security definer stable set search_path = public, pg_temp
as $$
declare o text := coalesce(current_setting('laris.tenant', true), ''); res jsonb;
begin
  if o = '' or o = '*' then return '{}'::jsonb; end if;
  perform set_config('laris.tenant', '*', true);
  select coalesce(jsonb_object_agg(s.company_id::text, jsonb_build_object(
      'n', s.n, 'on_time_pct', round(100.0 * s.ok / s.n, 1), 'extra_charges_pct', case when s.ec_n >= 5 then round(100.0 * s.ec / s.ec_n, 1) end,
      'rating_avg', case when r.n >= 5 then r.avg end, 'rating_n', r.n,
      'reviews', coalesce(r.items, '[]'::jsonb))), '{}'::jsonb) into res
    from (select company_id, count(*) n, count(*) filter (where quoted_transit_days is not null and delivered_on <= ship_on + quoted_transit_days) ok,
                 count(*) filter (where extra_charges is not null) ec_n, count(*) filter (where extra_charges) ec
            from shipments where delivered_on is not null and ship_on is not null and not excluded group by company_id having count(*) >= 5 and count(distinct tenant_id) >= 3) s
    left join lateral (select round(avg(v.rating), 1) avg, count(v.rating) n,
                              jsonb_agg(jsonb_build_object('rating', v.rating, 'text', v.body, 'reply', v.reply) order by v.created_at desc)
                                filter (where v.hidden_at is null and v.body is not null) items
                         from shipment_reviews v join shipments sh on sh.id = v.shipment_id and sh.tenant_id = v.tenant_id
                        where v.company_id = s.company_id and not sh.excluded) r on true;
  perform set_config('laris.tenant', o, true);
  return res;
end $$;
