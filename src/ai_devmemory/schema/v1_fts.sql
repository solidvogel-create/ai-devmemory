-- Full-text index for schema version 1 (external content, keyed by entry.seq).
-- Applied only when SQLite provides FTS5; otherwise search uses LIKE (ADR-0003).
-- Safe to apply to a database that already holds entries: the last statement rebuilds
-- the index from the entry table.
CREATE VIRTUAL TABLE entry_fts USING fts5(
    title, body, content='entry', content_rowid='seq', tokenize='unicode61'
);

CREATE TRIGGER entry_fts_ai AFTER INSERT ON entry BEGIN
    INSERT INTO entry_fts(rowid, title, body) VALUES (new.seq, new.title, new.body);
END;

CREATE TRIGGER entry_fts_ad AFTER DELETE ON entry BEGIN
    INSERT INTO entry_fts(entry_fts, rowid, title, body)
    VALUES ('delete', old.seq, old.title, old.body);
END;

CREATE TRIGGER entry_fts_au AFTER UPDATE ON entry BEGIN
    INSERT INTO entry_fts(entry_fts, rowid, title, body)
    VALUES ('delete', old.seq, old.title, old.body);
    INSERT INTO entry_fts(rowid, title, body) VALUES (new.seq, new.title, new.body);
END;

INSERT INTO entry_fts(entry_fts) VALUES ('rebuild');
