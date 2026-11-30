CREATE TABLE manual_reads (
    movement text PRIMARY KEY REFERENCES movements(code), scan text NOT NULL REFERENCES scans(code),
    physical_stamp text NOT NULL UNIQUE, verified_tag text NOT NULL, lane text NOT NULL REFERENCES lanes(code),
    recorded_by text NOT NULL
);
CREATE TABLE route_receipts (
    movement text PRIMARY KEY REFERENCES movements(code),
    assessment bigint NOT NULL REFERENCES scan_assessments(id), confirmed_by text NOT NULL,
    document text NOT NULL UNIQUE, verification text NOT NULL CHECK(verification IN('auto_fit','manual_check')),
    processed_at timestamptz NOT NULL DEFAULT now()
);
