-- PostgreSQL / Supabase schema for Reliable Multi-Agent Supply Chain

CREATE TABLE IF NOT EXISTS suppliers (
    supplier_id SERIAL PRIMARY KEY,
    supplier_name VARCHAR(100) NOT NULL,
    location VARCHAR(150),
    reliability_score NUMERIC(5,2) DEFAULT 0,
    average_lead_time NUMERIC(10,2) DEFAULT 0,
    capacity INT DEFAULT 0,
    risk_score NUMERIC(5,4) DEFAULT 0,
    status VARCHAR(20) DEFAULT 'ACTIVE',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_suppliers_status ON suppliers(status);

CREATE TABLE IF NOT EXISTS products (
    product_id SERIAL PRIMARY KEY,
    product_name VARCHAR(150) NOT NULL,
    category VARCHAR(100),
    unit_cost NUMERIC(12,2) NOT NULL,
    safety_stock INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS inventory (
    inventory_id SERIAL PRIMARY KEY,
    product_id INT NOT NULL REFERENCES products(product_id) ON DELETE CASCADE,
    current_quantity INT DEFAULT 0,
    quantity INT DEFAULT 0,
    reserved_quantity INT DEFAULT 0,
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_inventory_product ON inventory(product_id);

CREATE TABLE IF NOT EXISTS supplier_performance (
    performance_id SERIAL PRIMARY KEY,
    supplier_id INT NOT NULL REFERENCES suppliers(supplier_id) ON DELETE CASCADE,
    order_id VARCHAR(100),
    promised_days INT,
    actual_days INT,
    promised_quantity INT,
    delivered_quantity INT,
    quality_score NUMERIC(6,2),
    delay_flag INT,
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_sp_supplier ON supplier_performance(supplier_id);

CREATE TABLE IF NOT EXISTS demand_history (
    demand_id SERIAL PRIMARY KEY,
    product_id INT REFERENCES products(product_id) ON DELETE SET NULL,
    demand_date DATE,
    quantity INT
);

CREATE TABLE IF NOT EXISTS risk_predictions (
    risk_id SERIAL PRIMARY KEY,
    supplier_id INT,
    order_id VARCHAR(100),
    delay_probability NUMERIC(6,5),
    disruption_probability NUMERIC(6,5),
    overall_risk_score NUMERIC(6,5),
    risk_level VARCHAR(30),
    prediction_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS users (
    user_id SERIAL PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(190) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL,
    supplier_id INT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);

CREATE TABLE IF NOT EXISTS customers (
    customer_id SERIAL PRIMARY KEY,
    user_id INT NOT NULL UNIQUE REFERENCES users(user_id) ON DELETE CASCADE,
    company_name VARCHAR(150) NOT NULL
);

CREATE TABLE IF NOT EXISTS procurement_requests (
    request_id SERIAL PRIMARY KEY,
    customer_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT NOT NULL,
    required_delivery_days INT NOT NULL,
    maximum_price NUMERIC(12,2) NOT NULL,
    decision VARCHAR(60),
    delivery_risk NUMERIC(8,6),
    supplier_risk NUMERIC(8,6),
    combined_risk NUMERIC(8,6),
    risk_level VARCHAR(30),
    selected_supplier_id INT NULL,
    status VARCHAR(30) DEFAULT 'ANALYZING',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_req_customer ON procurement_requests(customer_id);
CREATE INDEX IF NOT EXISTS idx_req_status ON procurement_requests(status);

CREATE TABLE IF NOT EXISTS negotiations (
    negotiation_id SERIAL PRIMARY KEY,
    request_id INT NULL,
    product_id INT NOT NULL,
    supplier_id INT NOT NULL,
    customer_id INT NULL,
    requested_quantity INT NOT NULL,
    maximum_price NUMERIC(12,2),
    maximum_delivery_days INT,
    status VARCHAR(30) DEFAULT 'ONGOING',
    current_round INT DEFAULT 0,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP NULL
);
CREATE INDEX IF NOT EXISTS idx_neg_request ON negotiations(request_id);

CREATE TABLE IF NOT EXISTS offers (
    offer_id SERIAL PRIMARY KEY,
    request_id INT NOT NULL REFERENCES procurement_requests(request_id) ON DELETE CASCADE,
    negotiation_id INT NULL,
    sender_user_id INT NOT NULL REFERENCES users(user_id),
    sender_role VARCHAR(20) NOT NULL,
    round_no INT NOT NULL,
    quantity INT NOT NULL,
    unit_price NUMERIC(12,2) NOT NULL,
    delivery_days INT NOT NULL,
    action VARCHAR(20) NOT NULL,
    reason VARCHAR(255) NULL,
    ai_recommendation VARCHAR(100) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_offers_request ON offers(request_id);

CREATE TABLE IF NOT EXISTS negotiation_messages (
    message_id SERIAL PRIMARY KEY,
    negotiation_id INT NOT NULL REFERENCES negotiations(negotiation_id) ON DELETE CASCADE,
    sender_type VARCHAR(30) NOT NULL,
    message_type VARCHAR(30) NOT NULL,
    quantity INT,
    price NUMERIC(12,2),
    delivery_days INT,
    message_text TEXT,
    round_no INT DEFAULT 1,
    sender_user_id INT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_nm_neg ON negotiation_messages(negotiation_id);

CREATE TABLE IF NOT EXISTS decisions (
    decision_id SERIAL PRIMARY KEY,
    product_id INT,
    selected_supplier_id INT,
    quantity INT NOT NULL,
    final_price NUMERIC(12,2),
    expected_delivery_days INT,
    risk_score NUMERIC(6,5),
    decision_reason TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS orders (
    order_id SERIAL PRIMARY KEY,
    request_id INT NULL,
    customer_id INT NULL,
    product_id INT,
    supplier_id INT,
    quantity INT,
    unit_price NUMERIC(12,2),
    offered_price NUMERIC(12,2),
    delivery_days INT,
    expected_delivery_date DATE NULL,
    actual_delivery_date DATE NULL,
    status VARCHAR(40) DEFAULT 'CONFIRMED',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_orders_product ON orders(product_id);
CREATE INDEX IF NOT EXISTS idx_orders_supplier ON orders(supplier_id);

CREATE TABLE IF NOT EXISTS agent_logs (
    log_id SERIAL PRIMARY KEY,
    agent_name VARCHAR(100) NOT NULL,
    action VARCHAR(150) NOT NULL,
    input_data JSONB,
    output_data JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS platform_sessions (
    session_token CHAR(64) PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    expires_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
