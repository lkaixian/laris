-- Cross-border phase 3: the shipping company directory. Platform-wide and curated by the platform admin only: these tables belong to no business (policy system_only,
-- like opportunity_posts). A business reads the active companies only through shipping_directory(); it can never read applications or the admin log.
-- "verified by LARIS" is the licences_verified_on date, set only by the admin routes. No payment for placement; referral_fee only labels a company the card must flag.
create table if not exists shipping_companies (
  id uuid primary key default gen_random_uuid(),
  name text not null check (length(name) between 2 and 120),
  legal_entity text check (length(legal_entity) <= 160),
  country char(2) not null check (country ~ '^[A-Z]{2}$'),
  reg_no text check (length(reg_no) <= 40),
  website text check (website ~ '^https://[A-Za-z0-9.-]+(/[^[:space:]<>"]*)?$' and length(website) <= 200),
  contact_name text check (length(contact_name) <= 80),
  contact_email text check (length(contact_email) <= 254),
  contact_phone text check (length(contact_phone) <= 30),
  services text[] not null default '{}' check (services <@ array['sea_fcl','sea_lcl','air','courier','road_sg_jb','rail']),
  lanes text[] not null default '{}' check (cardinality(lanes) <= 20),
  handles text check (length(handles) <= 300),
  licences text[] not null default '{}' check (cardinality(licences) <= 10),   -- what the company says it holds
  licences_verified_on date,                                                   -- set only by the admin: "verified by LARIS on <date>"
  languages text[] not null default '{}' check (cardinality(languages) <= 6),
  min_shipment text check (length(min_shipment) <= 80),
  referral_fee boolean not null default false,                                 -- LARIS may receive a fee: shown on the card; never changes any ranking
  synthetic boolean not null default false,
  status text not null default 'paused' check (status in ('active','paused','removed')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create table if not exists shipping_company_log (
  id bigint generated always as identity primary key,
  company_id uuid references shipping_companies on delete cascade,
  actor text not null,
  event text not null check (length(event) <= 300),
  at timestamptz not null default now()
);
create table if not exists shipping_applications (
  id uuid primary key default gen_random_uuid(),
  name text not null check (length(name) between 2 and 120),
  legal_entity text check (length(legal_entity) <= 160),
  country char(2) not null check (country ~ '^[A-Z]{2}$'),
  reg_no text check (length(reg_no) <= 40),
  website text check (length(website) <= 200),
  contact_name text check (length(contact_name) <= 80),
  contact_email text not null check (length(contact_email) <= 254),
  services text[] not null default '{}' check (services <@ array['sea_fcl','sea_lcl','air','courier','road_sg_jb','rail']),
  lanes text[] not null default '{}' check (cardinality(lanes) <= 20),
  handles text check (length(handles) <= 300),
  licences text[] not null default '{}' check (cardinality(licences) <= 10),
  languages text[] not null default '{}' check (cardinality(languages) <= 6),
  min_shipment text check (length(min_shipment) <= 80),
  status text not null default 'pending' check (status in ('pending','approved','rejected')),
  decision_note text check (length(decision_note) <= 300),
  company_id uuid references shipping_companies,
  created_at timestamptz not null default now(),
  decided_at timestamptz
);
create index if not exists shipping_companies_status_idx on shipping_companies (status);
create index if not exists shipping_applications_status_idx on shipping_applications (status, created_at);
do $$
declare t text;
begin
  foreach t in array array['shipping_companies','shipping_company_log','shipping_applications'] loop
    execute format('alter table %I enable row level security', t);
    execute format('alter table %I force row level security', t);
    execute format('drop policy if exists system_only on %I', t);
    execute format('create policy system_only on %I using (laris_system_only()) with check (laris_system_only())', t);
  end loop;
end $$;

-- The directory a business sees: active companies only, no internal fields. NULL-safe: nothing for a caller with no business.
create or replace function shipping_directory() returns jsonb
language plpgsql security definer stable set search_path = public, pg_temp
as $$
declare o text := coalesce(current_setting('laris.tenant', true), ''); res jsonb;
begin
  if o = '' or o = '*' then return '[]'::jsonb; end if;
  perform set_config('laris.tenant', '*', true);
  select coalesce(jsonb_agg(jsonb_build_object('id', id, 'name', name, 'legal_entity', legal_entity, 'country', country, 'reg_no', reg_no, 'website', website,
           'contact_name', contact_name, 'contact_email', contact_email, 'contact_phone', contact_phone, 'services', services, 'lanes', lanes, 'handles', handles,
           'licences', licences, 'licences_verified_on', licences_verified_on, 'languages', languages, 'min_shipment', min_shipment, 'referral_fee', referral_fee,
           'synthetic', synthetic) order by name), '[]'::jsonb)
    into res from shipping_companies where status = 'active';
  perform set_config('laris.tenant', o, true);
  return res;
end $$;
