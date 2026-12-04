CREATE USER IF NOT EXISTS 'braintraining_app'@'localhost'
IDENTIFIED BY 'root';

ALTER USER 'braintraining_app'@'localhost'
IDENTIFIED BY 'root';

GRANT SELECT, INSERT, UPDATE, DELETE ON mydb.*
TO 'braintraining_app'@'localhost';