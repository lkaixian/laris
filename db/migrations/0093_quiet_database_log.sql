-- When the database refuses a row, its log would add the row itself ("Failing row contains (...)"): a customer's name or phone number in a log file.
-- Terse leaves out that detail; the error, the table and the rule stay. A server whose login may not set this keeps what it has.
do $$
begin
  execute format('alter role %I set log_error_verbosity = ''terse''', session_user);
exception when insufficient_privilege then
  raise notice 'log_error_verbosity stays as it is: this login may not set it';
end $$;
