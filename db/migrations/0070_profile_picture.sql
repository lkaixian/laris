-- A person's own picture, shown to the people of their business instead of their initials: a small square data URL the server drew itself, like contacts.photo.
alter table users add column if not exists photo text check (length(photo) < 60000);
