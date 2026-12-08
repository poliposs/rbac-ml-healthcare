DROP TABLE IF EXISTS alerts;               -- references users
DROP TABLE IF EXISTS access_logs;          -- references users, patients
DROP TABLE IF EXISTS login_attempts;       -- references users
DROP TABLE IF EXISTS patient_assignments;  -- references users, patients
DROP TABLE IF EXISTS patients;             -- may reference departments
DROP TABLE IF EXISTS users;                -- references departments
DROP TABLE IF EXISTS departments;          -- parent of everything

CREATE TABLE departments (
    id   INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE            -- e.g. Cardiology, Oncology, A&E
);

CREATE TABLE users (
    id            INTEGER PRIMARY KEY,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,          -- argon2/bcrypt, never plaintext
    role          TEXT NOT NULL CHECK (role IN ('doctor','nurse','admin')),
    department_id INTEGER REFERENCES departments(id),
    is_active     INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT NOT NULL
);

CREATE TABLE patients (
    id            INTEGER PRIMARY KEY,
    department_id INTEGER NOT NULL REFERENCES departments(id),
    -- Sensitive fields stored as encrypted BLOBs from Phase 1b
    name_enc      BLOB NOT NULL,
    dob_enc       BLOB NOT NULL,
    diagnosis_enc BLOB NOT NULL,
    created_at    TEXT NOT NULL
);

-- Which clinicians are responsible for which patients
CREATE TABLE patient_assignments (
    user_id     INTEGER NOT NULL REFERENCES users(id),
    patient_id  INTEGER NOT NULL REFERENCES patients(id),
    assigned_at TEXT NOT NULL,
    PRIMARY KEY (user_id, patient_id)
);

-- Every login attempt, success or failure (feature: failed-login counts)
CREATE TABLE login_attempts (
    id                 INTEGER PRIMARY KEY,
    timestamp          TEXT NOT NULL,     -- ISO 8601 UTC
    username_attempted TEXT NOT NULL,
    user_id            INTEGER REFERENCES users(id),  -- NULL if the user doesn't exist
    success            INTEGER NOT NULL,
    ip_address         TEXT
);

-- Foundation for detection and ML
CREATE TABLE access_logs (
    id                    INTEGER PRIMARY KEY,
    timestamp             TEXT NOT NULL,   -- ISO 8601 UTC
    user_id               INTEGER NOT NULL REFERENCES users(id),
    role                  TEXT NOT NULL,   -- copied at log time
    user_department_id    INTEGER REFERENCES departments(id),
    patient_id            INTEGER REFERENCES patients(id),  -- NULL for non-patient actions
    patient_department_id INTEGER REFERENCES departments(id),
    action                TEXT NOT NULL CHECK (action IN
                          ('view','edit','export','download','login','logout',
                           'view_audit','manage_user')),
    session_id            TEXT NOT NULL,
    success               INTEGER NOT NULL,
    failure_reason        TEXT,            -- 'permission_denied', 'bad_password', ...
    ip_address            TEXT
);
CREATE INDEX idx_logs_user_time ON access_logs(user_id, timestamp);
CREATE INDEX idx_logs_session   ON access_logs(session_id);

-- Detection output: one row per alert raised by a rule
CREATE TABLE alerts (
    id         INTEGER PRIMARY KEY,
    created_at TEXT NOT NULL,              -- ISO 8601 UTC
    user_id    INTEGER NOT NULL REFERENCES users(id),
    rule       TEXT NOT NULL,              -- e.g. 'high_volume_access'
    detail     TEXT NOT NULL,              -- plain-English explanation
    status     TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','resolved'))
);