-- Cross-border phase 2: one import file per overseas supplier PO (what the person typed and recorded: HS code, rates, FX with its date and source, K1, actuals),
-- and room in the e-invoice log for a self-billed e-invoice. LARIS stores what is entered; it decides no rate and classifies no goods.
-- the foreign key below needs a key on (tenant_id, id); chain_docs only has one on (tenant_id, doc_no)
create unique index if not exists chain_docs_tenant_id_key on chain_docs (tenant_id, id);
create table if not exists import_files (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references tenants,
  po_id uuid not null,
  hs_code text check (hs_code ~ '^[0-9]{10}$'),          -- Malaysian import code, 10 digits (the person types it; LARIS never chooses one)
  hs_code_export text check (hs_code_export ~ '^[0-9]{8}$'), -- Singapore export code, 8 digits
  prohibited_checked boolean not null default false,
  asked_docs boolean not null default false,
  form_e_received_on date,
  goods_amount numeric(14,2) check (goods_amount >= 0),
  insurance_amount numeric(14,2) check (insurance_amount >= 0),
  freight_amount numeric(14,2) check (freight_amount >= 0),
  fx_rate numeric(14,6) check (fx_rate > 0),
  fx_on date,
  fx_source text check (length(fx_source) <= 120),
  duty_pct numeric(6,2) check (duty_pct between 0 and 1000),
  excise_pct numeric(6,2) check (excise_pct between 0 and 1000),
  sales_pct numeric(6,2) check (sales_pct between 0 and 1000),
  rate_source text check (length(rate_source) <= 200),
  fees_myr numeric(14,2) check (fees_myr >= 0),
  delivery_myr numeric(14,2) check (delivery_myr >= 0),
  est_ship_on date,
  est_arrival_on date,
  k1_ref text check (length(k1_ref) <= 60),
  cleared_on date,
  actual_duty numeric(14,2) check (actual_duty >= 0),
  actual_tax numeric(14,2) check (actual_tax >= 0),
  reminded jsonb not null default '{}',
  updated_at timestamptz not null default now(),
  created_at timestamptz not null default now(),
  unique (tenant_id, po_id),
  unique (tenant_id, id),
  foreign key (tenant_id, po_id) references chain_docs (tenant_id, id)
);
alter table import_files enable row level security;
alter table import_files force row level security;
drop policy if exists tenant_scope on import_files;
create policy tenant_scope on import_files using (laris_tenant_ok(tenant_id)) with check (laris_tenant_ok(tenant_id));

alter table einvoice_submissions add column if not exists import_file_id uuid;
alter table einvoice_submissions drop constraint if exists einvoice_import_file_fk;
alter table einvoice_submissions add constraint einvoice_import_file_fk foreign key (tenant_id, import_file_id) references import_files (tenant_id, id);
alter table einvoice_submissions drop constraint if exists einvoice_submissions_kind_check;
alter table einvoice_submissions add constraint einvoice_submissions_kind_check check (kind in ('invoice','credit_note','consolidated','self_billed'));
alter table einvoice_submissions drop constraint if exists einvoice_doc_or_consolidated;
alter table einvoice_submissions add constraint einvoice_doc_or_consolidated check ((kind in ('consolidated','self_billed')) = (deal_doc_id is null));
create unique index if not exists einvoice_one_self_billed on einvoice_submissions (import_file_id) where import_file_id is not null and status in ('submitted','valid');
