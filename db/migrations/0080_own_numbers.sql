-- Every shop writes its own number format per paper (src/numbering.py): {"invoice": {"format": "INV/{YY}{MM}/{0000}", "restart": "month"}}. Nothing set: as before.
alter table tenants add column if not exists doc_numbers jsonb not null default '{}' check (jsonb_typeof(doc_numbers) = 'object');
-- two kinds of paper may now carry the same number (a plain 1058), as deal_docs already allows
alter table chain_docs drop constraint if exists chain_docs_tenant_id_doc_no_key;
create unique index if not exists chain_docs_no_uq on chain_docs (tenant_id, kind, doc_no);
