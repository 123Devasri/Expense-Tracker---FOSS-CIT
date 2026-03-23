# PostgreSQL Schema for Supabase
# Run this SQL in Supabase SQL Editor

-- Create ENUM types
CREATE TYPE expense_status AS ENUM ('pending', 'approved', 'rejected');
CREATE TYPE reimbursement_status AS ENUM ('settled', 'unsettled');
CREATE TYPE task_status AS ENUM ('pending', 'completed');

-- Events table
CREATE TABLE IF NOT EXISTS events (
    event_id BIGSERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    date DATE NOT NULL,
    description TEXT,
    budget NUMERIC(10, 2) NOT NULL DEFAULT 0.00,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Expenses table
CREATE TABLE IF NOT EXISTS expenses (
    expense_id BIGSERIAL PRIMARY KEY,
    event_id BIGINT REFERENCES events(event_id) ON DELETE CASCADE,
    item_name VARCHAR(255) NOT NULL,
    category VARCHAR(100),
    amount NUMERIC(10, 2) NOT NULL,
    date DATE NOT NULL,
    bill_path VARCHAR(255),
    status expense_status DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Reimbursements table
CREATE TABLE IF NOT EXISTS reimbursements (
    reimb_id BIGSERIAL PRIMARY KEY,
    expense_id BIGINT REFERENCES expenses(expense_id) ON DELETE CASCADE,
    member_name VARCHAR(100) NOT NULL,
    amount NUMERIC(10, 2) NOT NULL,
    status reimbursement_status DEFAULT 'unsettled',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tasks table
CREATE TABLE IF NOT EXISTS tasks (
    task_id BIGSERIAL PRIMARY KEY,
    expense_id BIGINT REFERENCES expenses(expense_id) ON DELETE CASCADE,
    assigned_member VARCHAR(100) NOT NULL,
    deadline DATE NOT NULL,
    status task_status DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Inventory table
CREATE TABLE IF NOT EXISTS inventory (
    inventory_id BIGSERIAL PRIMARY KEY,
    item_name VARCHAR(255) NOT NULL,
    quantity INT NOT NULL DEFAULT 0,
    linked_event BIGINT REFERENCES events(event_id) ON DELETE SET NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Board Members table
CREATE TABLE IF NOT EXISTS board_members (
    id BIGSERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    year INT NOT NULL,
    role VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Insert default board members
INSERT INTO board_members (name, email, year, role) VALUES
('Senior Member', 'senior@foss.cit', 3, 'Secretary'),
('Junior Member', 'junior@foss.cit', 2, 'Technical Team Member');

-- Create indexes for better performance
CREATE INDEX idx_expenses_event_id ON expenses(event_id);
CREATE INDEX idx_expenses_status ON expenses(status);
CREATE INDEX idx_reimbursements_expense_id ON reimbursements(expense_id);
CREATE INDEX idx_tasks_expense_id ON tasks(expense_id);
CREATE INDEX idx_inventory_linked_event ON inventory(linked_event);
CREATE INDEX idx_board_members_email ON board_members(email);

-- Create RPC functions for complex queries (if using basic Supabase client)

-- Get pending tasks with details
CREATE OR REPLACE FUNCTION get_pending_tasks()
RETURNS TABLE (
    task_id BIGINT,
    assigned_member VARCHAR,
    deadline DATE,
    item_name VARCHAR,
    event_name VARCHAR
) AS $$
SELECT 
    t.task_id,
    t.assigned_member,
    t.deadline,
    e.item_name,
    ev.name as event_name
FROM tasks t
JOIN expenses e ON t.expense_id = e.expense_id
JOIN events ev ON e.event_id = ev.event_id
WHERE t.status = 'pending'
$$ LANGUAGE SQL;

-- Get unsettled reimbursements with details
CREATE OR REPLACE FUNCTION get_unsettled_reimbursements()
RETURNS TABLE (
    reimb_id BIGINT,
    member_name VARCHAR,
    amount NUMERIC,
    item_name VARCHAR,
    event_name VARCHAR
) AS $$
SELECT 
    r.reimb_id,
    r.member_name,
    r.amount,
    e.item_name,
    ev.name as event_name
FROM reimbursements r
JOIN expenses e ON r.expense_id = e.expense_id
JOIN events ev ON e.event_id = ev.event_id
WHERE r.status = 'unsettled'
$$ LANGUAGE SQL;

-- Enable RLS (Row Level Security) for production
-- ALTER TABLE events ENABLE ROW LEVEL SECURITY;
-- ALTER TABLE expenses ENABLE ROW LEVEL SECURITY;
-- ALTER TABLE reimbursements ENABLE ROW LEVEL SECURITY;
-- ALTER TABLE tasks ENABLE ROW LEVEL SECURITY;
-- ALTER TABLE inventory ENABLE ROW LEVEL SECURITY;
-- ALTER TABLE board_members ENABLE ROW LEVEL SECURITY;
