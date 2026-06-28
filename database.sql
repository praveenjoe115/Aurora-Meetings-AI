/*
=============================================================================
AURORA MEETINGS AI - DATABASE SCHEMA
=============================================================================
ER DIAGRAM EXPLANATION & RELATIONSHIPS:
1. users (1) -> (N) meetings: A user can create multiple meetings.
2. meetings (1) -> (N) agendas: A meeting has multiple agenda items.
3. meetings (1) -> (1) meeting_notes: A meeting has one comprehensive notes document.
4. meetings (1) -> (1) summaries: A meeting has one AI-generated summary.
5. meetings (1) -> (N) action_items: A meeting generates multiple action items.
6. meetings (1) -> (N) email_reminders: A meeting can have multiple scheduled reminders.
7. users (1) -> (N) activity_logs: A user performs multiple trackable actions.
8. admin (1) -> (N) activity_logs: Admins also have activity logs.
=============================================================================
*/

CREATE DATABASE IF NOT EXISTS aurora_meetings_db;
USE aurora_meetings_db;

-- Users Table
CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    phone VARCHAR(20),
    bio TEXT,
    role ENUM('user', 'admin') DEFAULT 'user',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Admin Table (Separate for strict role isolation if needed, though users.role is also used)
CREATE TABLE admin (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Meetings Table
CREATE TABLE meetings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(255) NOT NULL,
    date DATE NOT NULL,
    time TIME NOT NULL,
    participants TEXT,
    description TEXT,
    status ENUM('upcoming', 'in_progress', 'completed', 'cancelled') DEFAULT 'upcoming',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Agendas Table
CREATE TABLE agendas (
    id INT AUTO_INCREMENT PRIMARY KEY,
    meeting_id INT NOT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    order_index INT DEFAULT 0,
    FOREIGN KEY (meeting_id) REFERENCES meetings(id) ON DELETE CASCADE
);

-- Meeting Notes Table
CREATE TABLE meeting_notes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    meeting_id INT UNIQUE NOT NULL,
    content LONGTEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (meeting_id) REFERENCES meetings(id) ON DELETE CASCADE
);

-- AI Summaries Table
CREATE TABLE summaries (
    id INT AUTO_INCREMENT PRIMARY KEY,
    meeting_id INT UNIQUE NOT NULL,
    summary_text LONGTEXT,
    decisions TEXT,
    discussions TEXT,
    sentiment VARCHAR(50),
    insights TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (meeting_id) REFERENCES meetings(id) ON DELETE CASCADE
);

-- Action Items Table
CREATE TABLE action_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    meeting_id INT NOT NULL,
    task VARCHAR(255) NOT NULL,
    priority ENUM('high', 'medium', 'low') DEFAULT 'medium',
    assigned_to VARCHAR(100),
    due_date DATE,
    status ENUM('pending', 'in_progress', 'completed') DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (meeting_id) REFERENCES meetings(id) ON DELETE CASCADE
);

-- Email Reminders Table
CREATE TABLE email_reminders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    meeting_id INT NOT NULL,
    user_id INT NOT NULL,
    scheduled_at DATETIME NOT NULL,
    sent_at DATETIME NULL,
    status ENUM('scheduled', 'sent', 'failed') DEFAULT 'scheduled',
    FOREIGN KEY (meeting_id) REFERENCES meetings(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Activity Logs Table
CREATE TABLE activity_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT,
    action VARCHAR(100) NOT NULL,
    details TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
);

-- Insert Default Admin
INSERT INTO admin (name, email, password_hash) VALUES 
('Super Admin', 'admin@aurora.ai', '$2b$12$EixZaYVK1fsbw1ZfbX3OXePaWxn96p36Kz0dI/A.S7v2Dti3eC/lC'); -- Password: admin123