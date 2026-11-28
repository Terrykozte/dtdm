-- Mo rong 3: CSDL studentdb + bang students day du truong cho He thong Quan ly Sinh vien
CREATE DATABASE IF NOT EXISTS studentdb CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE studentdb;

CREATE TABLE IF NOT EXISTS students(
  id INT PRIMARY KEY AUTO_INCREMENT,
  student_id VARCHAR(20) NOT NULL UNIQUE,
  fullname VARCHAR(100) NOT NULL,
  dob DATE DEFAULT NULL,
  gender VARCHAR(15) DEFAULT 'Nam',
  major VARCHAR(80) DEFAULT 'Công nghệ thông tin',
  class_name VARCHAR(30) DEFAULT '',
  gpa DECIMAL(3,2) DEFAULT NULL,
  email VARCHAR(120) DEFAULT '',
  phone VARCHAR(25) DEFAULT '',
  status VARCHAR(30) DEFAULT 'Đang học',
  notes TEXT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT INTO students(student_id, fullname, dob, gender, major, class_name, gpa, email, phone, status, notes) VALUES
  ('52300262', 'Phạm Hoài Thương', '2004-01-01', 'Nam', 'Công nghệ thông tin',  '52300262-CNTT', 3.90, '52300262@student.tdtu.edu.vn', '0901234567', 'Đang học',      'Sinh viên thực hiện đồ án MyMiniCloud'),
  ('SV001',    'Nguyễn Văn An',    '2003-03-15', 'Nam', 'Computer Science',     '23CS01',        3.55, 'sv001@student.cloud.local',    '0912345678', 'Đang học',      'Thành viên nhóm Cloud Lab'),
  ('SV002',    'Trần Thị Bình',    '2003-11-02', 'Nữ',  'Data Science',         '23DS02',        3.78, 'sv002@student.cloud.local',    '0923456789', 'Đang học',      'Học bổng khuyến khích học tập'),
  ('SV003',    'Lê Văn Cường',     '2002-07-20', 'Nam', 'Cybersecurity',        '22CS01',        3.25, 'sv003@student.cloud.local',    '0934567890', 'Đang học',      'Chuyên đề bảo mật OIDC & IAM'),
  ('SV004',    'Phạm Thị Dung',    '2003-05-18', 'Nữ',  'Software Engineering', '23SE01',        3.62, 'sv004@student.cloud.local',    '0945678901', 'Đã tốt nghiệp', 'Hoàn thành chương trình kỹ sư phần mềm'),
  ('SV005',    'Hoàng Minh Khang', '2004-09-10', 'Nam', 'Cloud Computing',      '24CC01',        2.95, 'sv005@student.cloud.local',    '0956789012', 'Bảo lưu',       'Tạm bảo lưu 1 học kỳ để thực tập');

-- Compliance Audit Log table (populated by application-backend-server on mutations)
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

-- User rieng cho Application Server (Principle of Least Privilege: DML only, no DDL)
CREATE USER IF NOT EXISTS 'appuser'@'%' IDENTIFIED BY 'apppass';
GRANT SELECT, INSERT, UPDATE, DELETE ON studentdb.* TO 'appuser'@'%';
GRANT SELECT ON minicloud.* TO 'appuser'@'%';
FLUSH PRIVILEGES;
