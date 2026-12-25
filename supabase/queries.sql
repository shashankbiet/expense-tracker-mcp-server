-- Expense tracker schema for a new Supabase project.
-- Run this entire script once in the Supabase SQL editor.

-- =====================================================================
-- 1. Tables
-- =====================================================================

create table if not exists public.categories (
    id          bigint generated always as identity primary key,
    name        text not null unique check (length(btrim(name)) > 0),
    created_at  timestamptz not null default now()
);

create table if not exists public.expenses (
    id              bigint generated always as identity primary key,
    user_id         text not null check (length(btrim(user_id)) > 0),
    category_id     bigint not null references public.categories (id),
    amount          numeric(12, 2) not null check (amount > 0),
    description     text,
    spent_at        date not null default current_date,
    confirmation_id uuid not null,
    created_at      timestamptz not null default now(),
    updated_at      timestamptz not null default now(),
    unique (user_id, confirmation_id)
);

-- =====================================================================
-- 2. Indexes
-- =====================================================================

create index if not exists expenses_user_spent_at_idx
    on public.expenses (user_id, spent_at desc, id desc);

create index if not exists expenses_category_id_idx
    on public.expenses (category_id);

-- =====================================================================
-- 3. Row-level security
-- =====================================================================

alter table public.categories enable row level security;
alter table public.expenses enable row level security;

create policy "Authenticated users can read categories"
    on public.categories
    for select
    to authenticated
    using (true);

create policy "Users can read own expenses"
    on public.expenses
    for select
    to authenticated
    using (auth.uid()::text = user_id);

create policy "Users can create own expenses"
    on public.expenses
    for insert
    to authenticated
    with check (auth.uid()::text = user_id);

create policy "Users can update own expenses"
    on public.expenses
    for update
    to authenticated
    using (auth.uid()::text = user_id)
    with check (auth.uid()::text = user_id);

create policy "Users can delete own expenses"
    on public.expenses
    for delete
    to authenticated
    using (auth.uid()::text = user_id);

grant select on public.categories to authenticated;
grant select, insert, update, delete on public.expenses to authenticated;
grant usage, select on sequence public.expenses_id_seq to authenticated;

-- =====================================================================
-- 4. Server privileges
-- =====================================================================

grant usage on schema public to service_role;
grant select, insert, update, delete on public.categories to service_role;
grant select, insert, update, delete on public.expenses to service_role;
grant usage, select on all sequences in schema public to service_role;
