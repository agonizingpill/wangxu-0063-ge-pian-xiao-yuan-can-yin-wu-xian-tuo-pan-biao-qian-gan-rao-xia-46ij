CREATE TABLE lanes (
    code text PRIMARY KEY, station text NOT NULL, tray_class text NOT NULL
);
CREATE TABLE trays (
    code text PRIMARY KEY, tag text NOT NULL UNIQUE, tray_class text NOT NULL
);
CREATE TABLE movements (
    code text PRIMARY KEY, tray text NOT NULL REFERENCES trays(code),
    from_lane text NOT NULL REFERENCES lanes(code), to_lane text NOT NULL REFERENCES lanes(code),
    roster_cycle text NOT NULL, phase text NOT NULL DEFAULT 'listed' CHECK(phase IN ('listed','received')),
    CHECK(from_lane<>to_lane), UNIQUE(tray,roster_cycle)
);
