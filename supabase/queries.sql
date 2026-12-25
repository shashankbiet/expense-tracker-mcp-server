-- Expense tracker required Supabase SQL (PostgreSQL).
-- Run in order in the Supabase SQL editor.

-- =====================================================================
-- 1. Tables
-- =====================================================================

create table if not exists public.categories (
    id          bigint generated always as identity primary key,
    name        text not null unique check (length(btrim(name)) > 0),
    created_at  timestamptz not null default now()
);

create table if not exists public.expenses (
    id           bigint generated always as identity primary key,
    user_id      text not null check (length(btrim(user_id)) > 0),
    category_id  bigint not null references public.categories (id),
    amount       numeric(12, 2) not null check (amount > 0),
    description  text,
    spent_at     date not null default current_date,
    confirmation_id uuid not null,
    created_at   timestamptz not null default now(),
    updated_at   timestamptz not null default now(),
    unique (user_id, confirmation_id)
);

-- =====================================================================
-- 2. Indexes
-- =====================================================================

-- Matches list/report queries: filter by user, order by spent_at desc, id desc.
create index if not exists expenses_user_spent_at_idx
    on public.expenses (user_id, spent_at desc, id desc);

create index if not exists expenses_category_id_idx
    on public.expenses (category_id);

-- =====================================================================
-- 3. Grants for the server's service_role key
-- =====================================================================
-- Fixes: "permission denied for table categories" (SQLSTATE 42501).

grant usage on schema public to service_role;
grant select, insert, update, delete on public.categories to service_role;
grant select, insert, update, delete on public.expenses to service_role;
grant usage, select on all sequences in schema public to service_role;
