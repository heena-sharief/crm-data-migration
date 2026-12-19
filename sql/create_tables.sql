-- The new CRM. The rules here are the last line of defense:
-- a bad row makes the whole load fail instead of slipping in.

CREATE TABLE customers (
    customer_id     TEXT PRIMARY KEY,
    name            TEXT NOT NULL,
    phone           TEXT NOT NULL CHECK (length(phone) = 10),
    city            TEXT NOT NULL,
    state           TEXT NOT NULL CHECK (length(state) = 2),
    zip             TEXT NOT NULL CHECK (length(zip) = 5),
    customer_since  TEXT NOT NULL CHECK (customer_since GLOB '[12][0-9][0-9][0-9]-[01][0-9]-[0-3][0-9]'),
    do_not_contact  INTEGER NOT NULL CHECK (do_not_contact IN (0, 1))
);

CREATE TABLE contacts (
    contact_id   TEXT PRIMARY KEY,
    customer_id  TEXT NOT NULL REFERENCES customers (customer_id),
    first_name   TEXT NOT NULL,
    last_name    TEXT NOT NULL,
    email        TEXT NOT NULL CHECK (email LIKE '%_@_%._%')
);

CREATE TABLE quotes (
    quote_id      TEXT PRIMARY KEY,
    customer_id   TEXT NOT NULL REFERENCES customers (customer_id),
    amount_cents  INTEGER NOT NULL CHECK (amount_cents > 0),
    stage         TEXT NOT NULL CHECK (stage IN ('Lead', 'Quote Sent', 'Won', 'Lost')),
    quote_date    TEXT NOT NULL CHECK (quote_date GLOB '[12][0-9][0-9][0-9]-[01][0-9]-[0-3][0-9]')
);

-- One line for every row in the old export, saying what happened to it
CREATE TABLE migration_log (
    file    TEXT NOT NULL,
    row_id  TEXT NOT NULL,
    result  TEXT NOT NULL CHECK (result IN ('loaded', 'merged', 'held', 'excluded')),
    detail  TEXT,
    PRIMARY KEY (file, row_id)
);

-- Quote amounts as they were in the export, for checking totals
CREATE TABLE raw_quotes (
    quote_id      TEXT PRIMARY KEY,
    amount_cents  INTEGER
);
