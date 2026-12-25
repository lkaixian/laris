-- The customer list looks up the quotes of each enquiry; without this it read every document once per enquiry.
create index if not exists documents_enquiry_idx on documents (enquiry_id);
