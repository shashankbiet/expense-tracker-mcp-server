-- Optional sample data for a new Supabase project.
-- Replace <USER_UID> with a real UUID from Authentication > Users.
-- Run after supabase/queries.sql.

insert into public.categories (name)
values
    ('food'),
    ('transport'),
    ('shopping'),
    ('utilities'),
    ('entertainment'),
    ('health'),
    ('education'),
    ('travel'),
    ('rent'),
    ('subscriptions')
on conflict (name) do nothing;

insert into public.expenses (
    user_id,
    category_id,
    amount,
    description,
    spent_at,
    confirmation_id
)
values
    (
        '<USER_UID>',
        (select id from public.categories where name = 'food'),
        450.00,
        'Lunch',
        current_date - 2,
        gen_random_uuid()
    ),
    (
        '<USER_UID>',
        (select id from public.categories where name = 'transport'),
        120.50,
        'Taxi',
        current_date - 1,
        gen_random_uuid()
    ),
    (
        '<USER_UID>',
        (select id from public.categories where name = 'utilities'),
        899.00,
        'Electricity bill',
        current_date,
        gen_random_uuid()
    ),
    (
        '<USER_UID>',
        (select id from public.categories where name = 'food'),
        320.00,
        'Groceries',
        current_date - 3,
        gen_random_uuid()
    ),
    (
        '<USER_UID>',
        (select id from public.categories where name = 'shopping'),
        1499.99,
        'Running shoes',
        current_date - 4,
        gen_random_uuid()
    ),
    (
        '<USER_UID>',
        (select id from public.categories where name = 'entertainment'),
        650.00,
        'Movie tickets and snacks',
        current_date - 5,
        gen_random_uuid()
    ),
    (
        '<USER_UID>',
        (select id from public.categories where name = 'health'),
        750.00,
        'Pharmacy',
        current_date - 6,
        gen_random_uuid()
    ),
    (
        '<USER_UID>',
        (select id from public.categories where name = 'education'),
        1299.00,
        'Online course',
        current_date - 7,
        gen_random_uuid()
    ),
    (
        '<USER_UID>',
        (select id from public.categories where name = 'travel'),
        4500.00,
        'Weekend train tickets',
        current_date - 10,
        gen_random_uuid()
    ),
    (
        '<USER_UID>',
        (select id from public.categories where name = 'rent'),
        18000.00,
        'Monthly rent',
        current_date - 15,
        gen_random_uuid()
    ),
    (
        '<USER_UID>',
        (select id from public.categories where name = 'subscriptions'),
        199.00,
        'Music subscription',
        current_date - 18,
        gen_random_uuid()
    ),
    (
        '<USER_UID>',
        (select id from public.categories where name = 'food'),
        85.00,
        'Coffee with colleagues',
        current_date - 20,
        gen_random_uuid()
    ),
    (
        '<USER_UID>',
        (select id from public.categories where name = 'transport'),
        1800.00,
        'Fuel',
        current_date - 22,
        gen_random_uuid()
    ),
    (
        '<USER_UID>',
        (select id from public.categories where name = 'utilities'),
        699.00,
        'Internet bill',
        current_date - 25,
        gen_random_uuid()
    ),
    (
        '<USER_UID>',
        (select id from public.categories where name = 'health'),
        500.00,
        'Doctor consultation',
        current_date - 28,
        gen_random_uuid()
    );
