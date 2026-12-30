-- Events saved in one moment (an order and its invoice) carry the same time, so the time alone could skip the second one after a failure.
-- sent_key: the last event sent at sent_upto. Empty = everything up to sent_upto was sent (how every address stood before this).
alter table outbound_webhooks add column if not exists sent_key text;
