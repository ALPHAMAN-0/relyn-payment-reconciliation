-- Applied by the app on every run (recon.db.apply_schema), so it must stay re-runnable.
--
-- Facts are stored as received, keyed by their own identity, so storing the same file twice
-- changes nothing. Money is bigint minor units (cents; whole yen for JPY), as in the code.

CREATE TABLE IF NOT EXISTS orders (
    order_id       text        PRIMARY KEY,
    customer_id    text        NOT NULL,
    created_at     timestamptz NOT NULL,
    updated_at     timestamptz NOT NULL,
    currency       text        NOT NULL,
    amount_minor   bigint      NOT NULL,
    status         text        NOT NULL,
    refunded_minor bigint      NOT NULL,
    payment_ref    text
);

CREATE TABLE IF NOT EXISTS processor_events (
    event_id text        PRIMARY KEY,
    type     text        NOT NULL,
    created  timestamptz NOT NULL,
    livemode boolean     NOT NULL,
    body     jsonb       NOT NULL  -- the webhook exactly as received
);

CREATE TABLE IF NOT EXISTS bank_lines (
    value_date   date   NOT NULL,
    reference    text   NOT NULL,
    currency     text   NOT NULL,
    amount_minor bigint NOT NULL,
    occurrence   int    NOT NULL,  -- 2 for an exact repeat of a line within one statement
    description  text   NOT NULL,
    PRIMARY KEY (value_date, reference, currency, amount_minor, occurrence)
);

-- Results of the latest run, replaced as a whole in one transaction. Read by the API.

CREATE TABLE IF NOT EXISTS discrepancies (
    position int   PRIMARY KEY,  -- most urgent first
    id       text  NOT NULL,
    type     text  NOT NULL,
    severity text  NOT NULL,
    currency text  NOT NULL,
    body     jsonb NOT NULL      -- recon.render.finding_to_dict
);

CREATE TABLE IF NOT EXISTS payouts (
    position      int   PRIMARY KEY,
    currency      text  NOT NULL,
    activity_date date  NOT NULL,
    status        text  NOT NULL,
    body          jsonb NOT NULL  -- recon.render.payout_to_dict
);
