CREATE TABLE healthy_readings (
    code text PRIMARY KEY, lane text NOT NULL REFERENCES lanes(code),
    polls int NOT NULL CHECK(polls>0), successes int NOT NULL CHECK(successes BETWEEN 0 AND polls),
    elapsed_gap real NOT NULL CHECK(elapsed_gap>=0), variation real NOT NULL CHECK(variation>=0)
);
CREATE TABLE scans (
    code text PRIMARY KEY, movement text NOT NULL REFERENCES movements(code),
    lane text NOT NULL REFERENCES lanes(code), tag text NOT NULL, receiver_key text NOT NULL,
    polls int NOT NULL CHECK(polls>0), successes int NOT NULL CHECK(successes BETWEEN 0 AND polls),
    elapsed_gap real NOT NULL CHECK(elapsed_gap>=0), variation real NOT NULL CHECK(variation>=0)
);
CREATE TABLE scan_assessments (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, scan text NOT NULL REFERENCES scans(code),
    verdict jsonb NOT NULL, history_sha256 char(64) NOT NULL
);
