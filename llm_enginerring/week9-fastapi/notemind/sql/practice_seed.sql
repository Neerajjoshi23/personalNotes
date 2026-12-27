-- file: sql/practice_seed.sql
-- A fixed practice dataset in its own schema. Safe to re-run: it starts from scratch.
SET TIME ZONE 'UTC';
DROP SCHEMA IF EXISTS practice CASCADE;
CREATE SCHEMA practice;
SET search_path TO practice;

CREATE TABLE users (
  id         int PRIMARY KEY,
  email      text NOT NULL UNIQUE,
  created_at timestamptz NOT NULL
);

CREATE TABLE tags (
  id   int PRIMARY KEY,
  name text NOT NULL UNIQUE
);

CREATE TABLE notes (
  id         int PRIMARY KEY,
  owner_id   int NOT NULL REFERENCES users(id),
  title      text NOT NULL,
  body       text NOT NULL DEFAULT '',
  pinned     boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL
);

CREATE TABLE note_tags (
  note_id int REFERENCES notes(id) ON DELETE CASCADE,
  tag_id  int REFERENCES tags(id) ON DELETE CASCADE,
  PRIMARY KEY (note_id, tag_id)
);

CREATE TABLE summaries (
  id          int PRIMARY KEY,
  note_id     int NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
  owner_id    int NOT NULL REFERENCES users(id),
  status      text NOT NULL,          -- succeeded | failed | running
  duration_ms int,                    -- NULL when not finished successfully
  created_at  timestamptz NOT NULL
);

INSERT INTO users VALUES
  (1, 'asha@example.com',  '2026-10-01 10:00+00'),
  (2, 'ravi@example.com',  '2026-10-03 10:00+00'),
  (3, 'meera@example.com', '2026-10-05 10:00+00'),
  (4, 'john@example.com',  '2026-10-10 10:00+00'),
  (5, 'zoe@example.com',   '2026-10-20 10:00+00');

INSERT INTO tags VALUES (1,'work'), (2,'home'), (3,'ideas'), (4,'food'), (5,'travel'), (6,'urgent');

INSERT INTO notes VALUES
  (1,  1, 'Q4 plan',       'Targets, hiring and budget for Q4. Review on Friday.', true,  '2026-11-01 09:00+00', '2026-11-03 10:00+00'),
  (2,  1, 'Groceries',     'milk, eggs',                                           false, '2026-11-01 18:00+00', '2026-11-01 18:00+00'),
  (3,  1, 'App ideas',     'Habit tracker; recipe scaler; offline notes sync.',    false, '2026-11-02 08:30+00', '2026-11-05 12:00+00'),
  (4,  1, 'Goa trip',      'Flights booked. Hotel near Baga beach.',               false, '2026-11-04 20:00+00', '2026-11-04 20:00+00'),
  (5,  2, 'Standup notes', 'Blocked on API keys. Demo moved to Thursday.',         false, '2026-11-01 10:00+00', '2026-11-01 10:00+00'),
  (6,  2, 'Recipes',       'Dal tadka, paneer tikka, lemon rice.',                 true,  '2026-11-02 19:00+00', '2026-11-06 09:00+00'),
  (7,  2, 'Book list',     '',                                                     false, '2026-11-03 21:00+00', '2026-11-03 21:00+00'),
  (8,  3, 'Sprint retro',  'Went well: deploys. Improve: flaky tests.',            false, '2026-11-02 15:00+00', '2026-11-02 15:00+00'),
  (9,  3, 'Paint colours', 'Living room: sage green. Bedroom: warm white.',        false, '2026-11-05 11:00+00', '2026-11-05 11:00+00'),
  (10, 3, 'Startup idea',  'AI that turns HAR files into typed SDKs.',             true,  '2026-11-05 22:00+00', '2026-11-07 08:00+00'),
  (11, 3, 'Untitled',      '',                                                     false, '2026-11-06 07:00+00', '2026-11-06 07:00+00'),
  (12, 4, 'Groceries',     'bread',                                                false, '2026-11-03 17:00+00', '2026-11-03 17:00+00');
    
INSERT INTO note_tags VALUES
  (1,1), (2,2), (2,4), (3,3), (3,1), (4,5), (5,1), (6,4), (6,2), (8,1), (9,2), (10,3), (12,4);

INSERT INTO summaries VALUES
  (1,  1,  1, 'succeeded', 1200, '2026-11-03 10:05+00'),
  (2,  1,  1, 'succeeded',  900, '2026-11-04 09:00+00'),
  (3,  3,  1, 'failed',     NULL, '2026-11-05 12:10+00'),
  (4,  5,  2, 'succeeded', 1500, '2026-11-01 10:30+00'),
  (5,  6,  2, 'succeeded', 2100, '2026-11-06 09:10+00'),
  (6,  6,  2, 'failed',     NULL, '2026-11-06 09:15+00'),
  (7,  8,  3, 'succeeded',  800, '2026-11-02 15:30+00'),
  (8,  10, 3, 'succeeded', 3000, '2026-11-07 08:10+00'),
  (9,  10, 3, 'running',    NULL, '2026-11-07 08:20+00'),
  (10, 12, 4, 'succeeded', 1000, '2026-11-03 17:30+00');
