-- Smart Bonafide Certificate System with Intelligent Error Detection and Certificate Reuse
-- MySQL 8 Schema
-- Note: Uses existing database `smart_bonafide` without dropping or deleting it.

CREATE DATABASE IF NOT EXISTS `smart_bonafide`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `smart_bonafide`;

-- 1. Users table (Students, Class Incharges, Admins)
CREATE TABLE IF NOT EXISTS `users` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `username` VARCHAR(80) NOT NULL,
  `email` VARCHAR(120) NOT NULL,
  `password_hash` VARCHAR(255) NOT NULL,
  `full_name` VARCHAR(120) NOT NULL,
  `role` ENUM('student', 'incharge', 'admin') NOT NULL,
  `department` VARCHAR(100) NULL,
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_users_username` (`username`),
  UNIQUE KEY `uq_users_email` (`email`),
  KEY `idx_users_role` (`role`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Student profiles table
CREATE TABLE IF NOT EXISTS `student_profiles` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NOT NULL,
  `register_number` VARCHAR(32) NOT NULL,
  `department` VARCHAR(100) NOT NULL,
  `academic_year` VARCHAR(20) NOT NULL,
  `semester` VARCHAR(20) NULL,
  `phone` VARCHAR(20) NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_student_user_id` (`user_id`),
  UNIQUE KEY `uq_student_register_number` (`register_number`),
  KEY `idx_student_department` (`department`),
  CONSTRAINT `fk_student_profile_user`
    FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Bonafide requests table
CREATE TABLE IF NOT EXISTS `bonafide_requests` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `student_user_id` INT NOT NULL,
  `student_name` VARCHAR(120) NOT NULL,
  `register_number` VARCHAR(32) NOT NULL,
  `department` VARCHAR(100) NOT NULL,
  `academic_year` VARCHAR(20) NOT NULL,
  `purpose` VARCHAR(150) NOT NULL,
  `purpose_normalized` VARCHAR(150) NOT NULL,
  `letter_details` TEXT NOT NULL,
  `status` ENUM('Pending Incharge', 'Pending Admin', 'Issued', 'Rejected') NOT NULL DEFAULT 'Pending Incharge',
  `incharge_id` INT NULL,
  `incharge_remarks` TEXT NULL,
  `incharge_reviewed_at` TIMESTAMP NULL,
  `admin_id` INT NULL,
  `admin_remarks` TEXT NULL,
  `admin_reviewed_at` TIMESTAMP NULL,
  `rejection_remarks` TEXT NULL,
  `rejected_by_role` ENUM('incharge', 'admin') NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_requests_student_user` (`student_user_id`),
  KEY `idx_requests_status` (`status`),
  KEY `idx_requests_dup_lookup` (`register_number`, `purpose_normalized`, `academic_year`),
  CONSTRAINT `fk_request_student_user`
    FOREIGN KEY (`student_user_id`) REFERENCES `users` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_request_incharge`
    FOREIGN KEY (`incharge_id`) REFERENCES `users` (`id`)
    ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT `fk_request_admin`
    FOREIGN KEY (`admin_id`) REFERENCES `users` (`id`)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Issued certificates table
-- Enforces database-level uniqueness to prevent duplicate issued certificates
-- for the same student (register_number), purpose (purpose_normalized), and academic_year.
CREATE TABLE IF NOT EXISTS `certificates` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `request_id` INT NOT NULL,
  `certificate_number` VARCHAR(50) NOT NULL,
  `student_user_id` INT NOT NULL,
  `student_name` VARCHAR(120) NOT NULL,
  `register_number` VARCHAR(32) NOT NULL,
  `department` VARCHAR(100) NOT NULL,
  `academic_year` VARCHAR(20) NOT NULL,
  `purpose` VARCHAR(150) NOT NULL,
  `purpose_normalized` VARCHAR(150) NOT NULL,
  `issue_date` DATE NOT NULL,
  `issued_by_admin_id` INT NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_certificates_request_id` (`request_id`),
  UNIQUE KEY `uq_certificates_number` (`certificate_number`),
  UNIQUE KEY `uq_issued_certificate_reuse` (`register_number`, `purpose_normalized`, `academic_year`),
  KEY `idx_certificates_student_user` (`student_user_id`),
  CONSTRAINT `fk_cert_request`
    FOREIGN KEY (`request_id`) REFERENCES `bonafide_requests` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_cert_student_user`
    FOREIGN KEY (`student_user_id`) REFERENCES `users` (`id`)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_cert_admin`
    FOREIGN KEY (`issued_by_admin_id`) REFERENCES `users` (`id`)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Audit logs table
CREATE TABLE IF NOT EXISTS `audit_logs` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NULL,
  `user_role` VARCHAR(30) NULL,
  `action` VARCHAR(100) NOT NULL,
  `entity_type` VARCHAR(50) NOT NULL,
  `entity_id` INT NULL,
  `details` TEXT NULL,
  `ip_address` VARCHAR(45) NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_audit_user` (`user_id`),
  KEY `idx_audit_entity` (`entity_type`, `entity_id`),
  KEY `idx_audit_created` (`created_at`),
  CONSTRAINT `fk_audit_user`
    FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
