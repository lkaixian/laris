-- An owner may give single owner powers to a staff-class role (src/perms.py, group "Owner powers"). The guard on document moves reads the person's own
-- role row, so the app cannot claim a power that the owner did not switch on.
CREATE OR REPLACE FUNCTION laris_may(who text, tenant uuid, what text) RETURNS boolean LANGUAGE sql STABLE AS $$
  SELECT EXISTS (SELECT 1 FROM users u JOIN roles r ON r.id = u.role_id AND r.tenant_id = u.tenant_id
                  WHERE u.id::text = who AND u.tenant_id = tenant AND u.active AND r.class = 'staff' AND what = ANY (r.permissions))
$$;

CREATE OR REPLACE FUNCTION documents_transition_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE need user_role; r text := nullif(current_setting('laris.role', true), '');
        power text := CASE WHEN OLD.direction = 'out' THEN 'approve_quotes' ELSE 'promote_to_cost_book' END;
BEGIN
  IF NEW.status = OLD.status THEN RETURN NEW; END IF;
  SELECT needs_role INTO need FROM doc_transitions
   WHERE direction=OLD.direction AND from_status=OLD.status AND to_status=NEW.status;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'illegal transition % % -> %', OLD.direction, OLD.status, NEW.status;
  END IF;
  IF r IS NULL OR (need = 'owner' AND r <> 'owner' AND NOT laris_may(current_setting('laris.actor', true), OLD.tenant_id, power)) THEN
    RAISE EXCEPTION 'role % may not do % -> % (needs %)', coalesce(r,'none'), OLD.status, NEW.status, need;
  END IF;
  IF NEW.direction='out' AND NEW.status='approved' AND NOT laris_may(NEW.approved_by::text, NEW.tenant_id, 'approve_quotes') AND NOT EXISTS
     (SELECT 1 FROM users WHERE id=NEW.approved_by AND role='owner' AND tenant_id=NEW.tenant_id) THEN
    RAISE EXCEPTION 'approval needs approved_by = an owner of this tenant, or a person whose role may approve quotes';
  END IF;
  RETURN NEW;
END $$;
