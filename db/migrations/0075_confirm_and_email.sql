-- "Confirm it's you" before account details, bank details and the like change, and changing one's own sign-in address (src/api/account.py).
alter table sessions add column if not exists confirmed_at timestamptz;  -- this sign-in passed a second proof then; it counts for a few minutes
-- A question on the phone is either a sign-in or a confirmation; the answer to one never counts as the other. secret_hash of a confirmation is its session's own hash.
alter table app_challenges add column if not exists purpose text not null default 'signin';
alter table app_challenges drop constraint if exists app_challenges_purpose;
alter table app_challenges add constraint app_challenges_purpose check (purpose in ('signin', 'confirm'));
alter table email_codes drop constraint if exists email_codes_purpose_check;
alter table email_codes add constraint email_codes_purpose_check check (purpose in ('verify', 'reset', 'delete', 'login', 'confirm', 'email'));
-- Addresses this account has proven before. A licence key carries the address it was signed for, so a key issued to an earlier one still works for its owner.
alter table users add column if not exists past_emails text[] not null default '{}';
