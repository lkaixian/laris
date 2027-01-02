-- Customers erased earlier kept a second phone field and the Telegram name (erase_party in src/api/routes.py clears them since this version).
UPDATE parties SET phone = null, tg_username = null, pending_enquiry = null, pending_info = null, pending_info_at = null, bank_details = null
WHERE role = 'customer' AND name = 'Erased customer ' || left(id::text, 8);
