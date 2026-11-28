-- Migration an toan (idempotent) cho bang studentdb.students dang chay tren MariaDB 11
-- Chay: docker exec -i relational-database-server mariadb -uroot -proot < db/migrate_students.sql
USE studentdb;

ALTER TABLE students CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

ALTER TABLE students
  MODIFY COLUMN student_id VARCHAR(20) NOT NULL,
  MODIFY COLUMN fullname VARCHAR(100) NOT NULL,
  MODIFY COLUMN major VARCHAR(80) DEFAULT 'Công nghệ thông tin',
  ADD COLUMN IF NOT EXISTS gender VARCHAR(15) DEFAULT 'Nam' AFTER dob,
  ADD COLUMN IF NOT EXISTS class_name VARCHAR(30) DEFAULT '' AFTER major,
  ADD COLUMN IF NOT EXISTS gpa DECIMAL(3,2) DEFAULT NULL AFTER class_name,
  ADD COLUMN IF NOT EXISTS email VARCHAR(120) DEFAULT '' AFTER gpa,
  ADD COLUMN IF NOT EXISTS phone VARCHAR(25) DEFAULT '' AFTER email,
  ADD COLUMN IF NOT EXISTS status VARCHAR(30) DEFAULT 'Đang học' AFTER phone,
  ADD COLUMN IF NOT EXISTS notes TEXT AFTER status,
  ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP AFTER notes,
  ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP AFTER created_at;

-- Cap nhat du lieu phong phu cho cac ban ghi mau neu chua co
UPDATE students
SET fullname = 'Phạm Hoài Thương',
    gender = COALESCE(NULLIF(gender, ''), 'Nam'),
    major = 'Công nghệ thông tin',
    class_name = COALESCE(NULLIF(class_name, ''), '52300262-CNTT'),
    gpa = COALESCE(gpa, 3.90),
    email = COALESCE(NULLIF(email, ''), '52300262@student.tdtu.edu.vn'),
    phone = COALESCE(NULLIF(phone, ''), '0901234567'),
    status = COALESCE(NULLIF(status, ''), 'Đang học'),
    notes = COALESCE(NULLIF(notes, ''), 'Sinh viên thực hiện đồ án MyMiniCloud')
WHERE student_id = '52300262';

UPDATE students
SET gender = COALESCE(NULLIF(gender, ''), 'Nam'),
    class_name = COALESCE(NULLIF(class_name, ''), '23CS01'),
    gpa = COALESCE(gpa, 3.55),
    email = COALESCE(NULLIF(email, ''), 'sv001@student.cloud.local'),
    phone = COALESCE(NULLIF(phone, ''), '0912345678'),
    status = COALESCE(NULLIF(status, ''), 'Đang học'),
    notes = COALESCE(NULLIF(notes, ''), 'Thành viên nhóm Cloud Lab')
WHERE student_id = 'SV001';

UPDATE students
SET gender = 'Nữ',
    class_name = COALESCE(NULLIF(class_name, ''), '23DS02'),
    gpa = COALESCE(gpa, 3.78),
    email = COALESCE(NULLIF(email, ''), 'sv002@student.cloud.local'),
    phone = COALESCE(NULLIF(phone, ''), '0923456789'),
    status = COALESCE(NULLIF(status, ''), 'Đang học'),
    notes = COALESCE(NULLIF(notes, ''), 'Học bổng khuyến khích học tập')
WHERE student_id = 'SV002';

UPDATE students
SET gender = COALESCE(NULLIF(gender, ''), 'Nam'),
    class_name = COALESCE(NULLIF(class_name, ''), '22CS01'),
    gpa = COALESCE(gpa, 3.25),
    email = COALESCE(NULLIF(email, ''), 'sv003@student.cloud.local'),
    phone = COALESCE(NULLIF(phone, ''), '0934567890'),
    status = COALESCE(NULLIF(status, ''), 'Đang học'),
    notes = COALESCE(NULLIF(notes, ''), 'Chuyên đề bảo mật OIDC & IAM')
WHERE student_id = 'SV003';

INSERT INTO students(student_id, fullname, dob, gender, major, class_name, gpa, email, phone, status, notes)
SELECT 'SV004', 'Phạm Thị Dung', '2003-05-18', 'Nữ', 'Software Engineering', '23SE01', 3.62, 'sv004@student.cloud.local', '0945678901', 'Đã tốt nghiệp', 'Hoàn thành chương trình kỹ sư phần mềm'
WHERE NOT EXISTS (SELECT 1 FROM students WHERE student_id = 'SV004');

INSERT INTO students(student_id, fullname, dob, gender, major, class_name, gpa, email, phone, status, notes)
SELECT 'SV005', 'Hoàng Minh Khang', '2004-09-10', 'Nam', 'Cloud Computing', '24CC01', 2.95, 'sv005@student.cloud.local', '0956789012', 'Bảo lưu', 'Tạm bảo lưu 1 học kỳ để thực tập'
WHERE NOT EXISTS (SELECT 1 FROM students WHERE student_id = 'SV005');

-- Tao bang compliance audit_logs cho toan bo thao tac CRUD (least-privilege DML cho appuser)
CREATE TABLE IF NOT EXISTS audit_logs (
  id INT AUTO_INCREMENT PRIMARY KEY,
  actor VARCHAR(80) NOT NULL,
  action VARCHAR(40) NOT NULL,
  target_id VARCHAR(64) DEFAULT '',
  ip_address VARCHAR(64) DEFAULT '',
  detail VARCHAR(255) DEFAULT '',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_audit_created_at (created_at),
  INDEX idx_audit_actor (actor)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

GRANT SELECT, INSERT, UPDATE, DELETE ON studentdb.* TO 'appuser'@'%';
FLUSH PRIVILEGES;
