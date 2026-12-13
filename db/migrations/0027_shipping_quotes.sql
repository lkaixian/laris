-- Cross-border phase 4: shipping quote requests from an overseas PO, company replies through a hashed expiring link (no company login), and the LARIS-recorded shipments
-- that the reliability figure is counted from. Business tables carry tenant_id and tenant_scope. LARIS does not book, pay or track: it records which company the owner chose.
create table if not exists shipping_requests (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references tenants,
  po_id uuid not null,
  service text not null check (service in ('sea_fcl','sea_lcl','air','courier','road_sg_jb','rail')),
  origin text not null check (length(origin) between 2 and 80),
  destination text not null check (length(destination) between 2 and 80),
  incoterm text check (incoterm in ('EXW','FCA','FOB','CFR','CIF','CPT','CIP','DAP','DPU','DDP')),
  weight_kg numeric(12,2) not null check (weight_kg > 0),
  cbm numeric(10,3) not null check (cbm > 0),
  packages int not null check (packages between 1 and 100000),
  goods_description text not null check (length(goods_description) between 2 and 300),
  hs_code text check (hs_code ~ '^[0-9]{8,10}$'),
  dangerous_goods boolean not null default false,
  ready_on date not null,
  needs_clearance boolean not null default false,
  fx jsonb not null default '{}',                      -- {"CNY": {"rate": "0.62", "on": "2026-12-13", "source": "..."}}: MYR per 1 unit, typed by the owner
  chosen_target_id uuid,
  chosen_at timestamptz,
  created_by uuid references users,
  created_at timestamptz not null default now(),
  unique (tenant_id, id),
  foreign key (tenant_id, po_id) references chain_docs (tenant_id, id)
);
create table if not exists shipping_request_targets (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references tenants,
  request_id uuid not null,
  company_id uuid not null references shipping_companies,
  company_name text not null,                          -- a snapshot, so the request still reads if the company is later renamed or removed
  token_hash text not null unique,
  expires_at timestamptz not null,
  mailed_at timestamptz,
  last_used_at timestamptz,
  unique (tenant_id, id),
  unique (request_id, company_id),
  foreign key (tenant_id, request_id) references shipping_requests (tenant_id, id) on delete cascade
);
create table if not exists shipping_quotes (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references tenants,
  request_id uuid not null,
  target_id uuid not null unique,                      -- one quote per company; the first one stands (no later edit can improve its tie-break)
  price numeric(14,2) not null check (price > 0),
  currency char(3) not null check (currency ~ '^[A-Z]{3}$'),
  inclusions text check (length(inclusions) <= 300),
  transit_days int check (transit_days between 1 and 365),
  valid_until date not null,
  notes text check (length(notes) <= 300),
  received_at timestamptz not null default now(),
  foreign key (tenant_id, request_id) references shipping_requests (tenant_id, id) on delete cascade,
  foreign key (tenant_id, target_id) references shipping_request_targets (tenant_id, id) on delete cascade
);
alter table shipping_requests add constraint shipping_requests_chosen_fk foreign key (tenant_id, chosen_target_id) references shipping_request_targets (tenant_id, id);
-- a shipment LARIS recorded: created when the owner chooses a company; the dates are filled in after delivery (phase 5)
create table if not exists shipments (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references tenants,
  request_id uuid not null,
  company_id uuid not null references shipping_companies,
  service text not null,
  quoted_transit_days int,
  ship_on date,
  delivered_on date,
  extra_charges boolean,
  created_at timestamptz not null default now(),
  unique (tenant_id, request_id),
  unique (tenant_id, id),
  foreign key (tenant_id, request_id) references shipping_requests (tenant_id, id)
);
do $$
declare t text;
begin
  foreach t in array array['shipping_requests','shipping_request_targets','shipping_quotes','shipments'] loop
    execute format('alter table %I enable row level security', t);
    execute format('alter table %I force row level security', t);
    execute format('drop policy if exists tenant_scope on %I', t);
    execute format('create policy tenant_scope on %I using (laris_tenant_ok(tenant_id)) with check (laris_tenant_ok(tenant_id))', t);
  end loop;
end $$;

-- Per company: how many LARIS-recorded shipments have both dates, and how many arrived within the quoted transit days. Counts only: no business, no PO, no amount.
create or replace function shipping_reliability(p_ids uuid[]) returns jsonb
language plpgsql security definer stable set search_path = public, pg_temp
as $$
declare o text := coalesce(current_setting('laris.tenant', true), ''); res jsonb;
begin
  if o = '' then return '{}'::jsonb; end if;
  perform set_config('laris.tenant', '*', true);
  select coalesce(jsonb_object_agg(company_id::text, jsonb_build_object('n', n, 'on_time', ok)), '{}'::jsonb) into res
    from (select company_id, count(*) n, count(*) filter (where quoted_transit_days is not null and delivered_on <= ship_on + quoted_transit_days) ok from shipments
          where company_id = any(p_ids) and delivered_on is not null and ship_on is not null group by company_id) x;
  perform set_config('laris.tenant', o, true);
  return res;
end $$;
