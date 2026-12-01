-- A reading head can cross-read trays that belong to another desk lane.
-- A quarantine pins the reported reader and disturbed window, excludes the
-- reference samples it contributed, isolates readings that cannot be cleared,
-- invalidates every judgement built on that evidence, and flags receipts that
-- were already signed against it. Signed receipts keep their original basis.
CREATE TABLE reader_quarantines (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    reader_key text NOT NULL,
    window_from timestamptz NOT NULL,
    window_to timestamptz NOT NULL,
    status text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'lifted')),
    note text NOT NULL DEFAULT '',
    declared_by text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (window_to > window_from)
);
CREATE INDEX reader_quarantines_open_reader ON reader_quarantines(reader_key) WHERE status = 'open';

ALTER TABLE scans ADD COLUMN recorded_at timestamptz;
CREATE INDEX scans_receiver_time ON scans(receiver_key, recorded_at);

ALTER TABLE healthy_readings
    ADD COLUMN receiver_key text,
    ADD COLUMN recorded_at timestamptz,
    ADD COLUMN quarantined_by bigint REFERENCES reader_quarantines(id);
CREATE INDEX healthy_readings_receiver_time ON healthy_readings(receiver_key, recorded_at);
CREATE INDEX healthy_readings_lane_clean ON healthy_readings(lane) WHERE quarantined_by IS NULL;

CREATE TABLE quarantine_records (
    quarantine bigint NOT NULL REFERENCES reader_quarantines(id) ON DELETE CASCADE,
    scan text NOT NULL REFERENCES scans(code),
    movement text NOT NULL REFERENCES movements(code),
    basis text NOT NULL CHECK (basis IN ('reader_disturbed', 'same_desk_unknown', 'reference_only')),
    state text NOT NULL CHECK (state IN ('pending_rescan', 'pending_reference', 'reassessed', 'rescanned')),
    replacement_scan text REFERENCES scans(code),
    note text,
    PRIMARY KEY (quarantine, scan)
);
CREATE INDEX quarantine_records_movement ON quarantine_records(movement);
CREATE INDEX quarantine_records_state ON quarantine_records(state);

ALTER TABLE scan_assessments
    ADD COLUMN invalidated_by bigint REFERENCES reader_quarantines(id),
    ADD COLUMN supersedes bigint REFERENCES scan_assessments(id);
CREATE INDEX scan_assessments_scan ON scan_assessments(scan);

CREATE TABLE assessment_references (
    assessment bigint NOT NULL REFERENCES scan_assessments(id) ON DELETE CASCADE,
    reference text NOT NULL REFERENCES healthy_readings(code),
    PRIMARY KEY (assessment, reference)
);
CREATE INDEX assessment_references_reference ON assessment_references(reference);

-- One hand-off keeps its historical receipts so the original signing basis
-- stays readable even after a re-sign.  The newest row is the current receipt.
ALTER TABLE route_receipts DROP CONSTRAINT route_receipts_pkey;
ALTER TABLE route_receipts ADD COLUMN id bigint GENERATED ALWAYS AS IDENTITY;
ALTER TABLE route_receipts ADD PRIMARY KEY (id);
CREATE INDEX route_receipts_movement ON route_receipts(movement);
ALTER TABLE route_receipts
    ADD COLUMN status text NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'pending_investigation', 'superseded')),
    ADD COLUMN quarantine bigint REFERENCES reader_quarantines(id),
    ADD COLUMN status_reason text;

-- A replacement scan needs its own physical recheck, so a hand-off can hold
-- one recheck per scan rather than a single recheck in total.
ALTER TABLE manual_reads DROP CONSTRAINT manual_reads_pkey;
ALTER TABLE manual_reads ADD PRIMARY KEY (movement, scan);
