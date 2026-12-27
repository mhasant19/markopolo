-- The compose file creates the app database. Tests need their own, so that emptying
-- tables between tests can never touch app data.
CREATE DATABASE markopolo_fde_test;
