select json_build_object('business', w.business, 'owner', w.owner, 'email', w.email, 'plan', w.plan, 'key', w.key, 'more', w.more,
  'text', w.business || case when w.more > 0 then ' and ' || w.more || ' more' else '' end || coalesce(', owner ' || w.owner, '')
          || case when w.key is null then '. No licence key yet.' else '. Licence issued to ' || coalesce(w.email, 'nobody') || ', key ending in ' || w.key || '.' end)
from (select coalesce(t.display_name, t.name) as business, t.license_plan as plan, right(t.license_token, 6) as key, (select count(*) - 1 from tenants) as more,
        (select u.name from users u where u.tenant_id = t.id and u.role = 'owner' and u.active order by u.created_at limit 1) as owner,
        coalesce(t.license_email, (select lower(u.email) from users u where u.tenant_id = t.id and u.role = 'owner' and u.active and u.email_verified_at is not null order by u.created_at limit 1)) as email
      from tenants t order by t.license_token is null, t.name limit 1) w
