create table if not exists public.recommendations (
  id bigint generated always as identity primary key,
  user_id text not null,
  type text not null check (type in ('book','movie','series','podcast')),
  title text not null,
  description text not null,
  created_at timestamp with time zone not null default now()
);

create index if not exists recommendations_user_id_created_at_idx
  on public.recommendations (user_id, created_at desc);


