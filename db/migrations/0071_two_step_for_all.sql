-- The owner can ask everybody in the business for two-step sign-in. Whoever has none on can only open the pages that set it up (src/api/deps.py).
alter table tenants add column if not exists two_step_required boolean not null default false;
