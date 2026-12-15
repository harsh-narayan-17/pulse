-- Separate database for the pytest suite so tests never touch development data.
CREATE DATABASE pulse_test OWNER pulse;
