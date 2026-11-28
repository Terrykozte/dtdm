-- Mo rong 3 (tuy chon): cac truy van CRUD mau
-- Chay:  docker exec -i relational-database-server mariadb -uroot -proot < db/crud-demo.sql
USE studentdb;

-- READ
SELECT * FROM students;

-- CREATE
INSERT INTO students(student_id, fullname, dob, gender, major, class_name, gpa, email, phone, status, notes)
VALUES ('SV099', 'Nguyen Van Demo', '2004-01-09', 'Nam', 'Information Systems', '24IS01', 3.60, 'sv099@student.cloud.local', '0999888777', 'Đang học', 'Ban ghi kiem thu CRUD');
SELECT * FROM students WHERE student_id = 'SV099';

-- UPDATE
UPDATE students SET major = 'Artificial Intelligence', gpa = 3.85 WHERE student_id = 'SV099';
SELECT * FROM students WHERE student_id = 'SV099';

-- DELETE
DELETE FROM students WHERE student_id = 'SV099';
SELECT COUNT(*) AS total_students FROM students;
