CREATE DATABASE IF NOT EXISTS foss_events;
USE foss_events;

CREATE TABLE IF NOT EXISTS events (
    event_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    date DATE NOT NULL,
    description TEXT,
    budget DECIMAL(10, 2) NOT NULL DEFAULT 0.00
);

CREATE TABLE IF NOT EXISTS expenses (
    expense_id INT AUTO_INCREMENT PRIMARY KEY,
    event_id INT,
    item_name VARCHAR(255) NOT NULL,
    category VARCHAR(100),
    amount DECIMAL(10, 2) NOT NULL,
    date DATE NOT NULL,
    bill_path VARCHAR(255),
    FOREIGN KEY (event_id) REFERENCES events(event_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS reimbursements (
    reimb_id INT AUTO_INCREMENT PRIMARY KEY,
    expense_id INT,
    member_name VARCHAR(100) NOT NULL,
    amount DECIMAL(10, 2) NOT NULL,
    status ENUM('settled', 'unsettled') DEFAULT 'unsettled',
    FOREIGN KEY (expense_id) REFERENCES expenses(expense_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS tasks (
    task_id INT AUTO_INCREMENT PRIMARY KEY,
    expense_id INT,
    assigned_member VARCHAR(100) NOT NULL,
    deadline DATE NOT NULL,
    status ENUM('pending', 'completed') DEFAULT 'pending',
    FOREIGN KEY (expense_id) REFERENCES expenses(expense_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS inventory (
    inventory_id INT AUTO_INCREMENT PRIMARY KEY,
    item_name VARCHAR(255) NOT NULL,
    quantity INT NOT NULL DEFAULT 0,
    linked_event INT,
    FOREIGN KEY (linked_event) REFERENCES events(event_id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS board_members (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    year INT NOT NULL,
    role VARCHAR(100)
);

INSERT INTO board_members (name, email, year, role) VALUES
('Senior Member', 'senior@foss.cit', 3, 'Secretary'),
('Junior Member', 'junior@foss.cit', 2, 'Technical Team Member');

set sql_safe_updates=0;
ALTER TABLE expenses
ADD COLUMN status ENUM('pending', 'approved', 'rejected') DEFAULT 'pending';
select * from inventory;
select * from tasks;
select * from reimbursements;
select * from expenses;
select * from events;
select * from board_members;