CREATE DATABASE IF NOT EXISTS supply_chain_ai;
USE supply_chain_ai;

CREATE TABLE IF NOT EXISTS suppliers (
    supplier_id INT AUTO_INCREMENT PRIMARY KEY,
    supplier_name VARCHAR(100) NOT NULL,
    location VARCHAR(150),
    reliability_score DECIMAL(5,2) DEFAULT 0,
    average_lead_time DECIMAL(10,2) DEFAULT 0,
    capacity INT DEFAULT 0,
    risk_score DECIMAL(5,4) DEFAULT 0,
    status ENUM('ACTIVE','INACTIVE') DEFAULT 'ACTIVE',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_suppliers_status(status)
);

CREATE TABLE IF NOT EXISTS products (
    product_id INT AUTO_INCREMENT PRIMARY KEY,
    product_name VARCHAR(150) NOT NULL,
    category VARCHAR(100),
    unit_cost DECIMAL(12,2) NOT NULL,
    safety_stock INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS inventory (
    inventory_id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    current_quantity INT DEFAULT 0,
    quantity INT DEFAULT 0,
    reserved_quantity INT DEFAULT 0,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY(product_id) REFERENCES products(product_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS supplier_performance (
    performance_id INT AUTO_INCREMENT PRIMARY KEY,
    supplier_id INT NOT NULL,
    order_id VARCHAR(100),
    promised_days INT,
    actual_days INT,
    promised_quantity INT,
    delivered_quantity INT,
    quality_score DECIMAL(6,2),
    delay_flag INT,
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(supplier_id) REFERENCES suppliers(supplier_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS demand_history (
    demand_id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT,
    demand_date DATE,
    quantity INT,
    FOREIGN KEY(product_id) REFERENCES products(product_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS risk_predictions (
    prediction_id INT AUTO_INCREMENT PRIMARY KEY,
    order_id VARCHAR(100),
    risk_probability DECIMAL(8,6),
    risk_level VARCHAR(30),
    model_name VARCHAR(120),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(190) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('CUSTOMER','SUPPLIER','ADMIN') NOT NULL,
    supplier_id INT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_users_role(role)
);

CREATE TABLE IF NOT EXISTS customers (
    customer_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    company_name VARCHAR(150) NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS procurement_requests (
    request_id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT NOT NULL,
    required_delivery_days INT NOT NULL,
    maximum_price DECIMAL(12,2) NOT NULL,
    decision VARCHAR(60),
    delivery_risk DECIMAL(8,6),
    supplier_risk DECIMAL(8,6),
    combined_risk DECIMAL(8,6),
    risk_level VARCHAR(30),
    selected_supplier_id INT NULL,
    status ENUM('ANALYZING','OPEN','NEGOTIATING','ACCEPTED','REJECTED','CANCELLED','FAILED') DEFAULT 'ANALYZING',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_req_customer(customer_id),
    INDEX idx_req_status(status)
);

CREATE TABLE IF NOT EXISTS negotiations (
    negotiation_id INT AUTO_INCREMENT PRIMARY KEY,
    request_id INT NULL,
    product_id INT NOT NULL,
    supplier_id INT NOT NULL,
    customer_id INT NULL,
    requested_quantity INT NOT NULL,
    maximum_price DECIMAL(12,2),
    maximum_delivery_days INT,
    status ENUM('ONGOING','ACCEPTED','REJECTED','FAILED') DEFAULT 'ONGOING',
    current_round INT DEFAULT 0,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP NULL
);

CREATE TABLE IF NOT EXISTS offers (
    offer_id INT AUTO_INCREMENT PRIMARY KEY,
    request_id INT NOT NULL,
    negotiation_id INT NULL,
    sender_user_id INT NOT NULL,
    sender_role ENUM('CUSTOMER','SUPPLIER') NOT NULL,
    round_no INT NOT NULL,
    quantity INT NOT NULL,
    unit_price DECIMAL(12,2) NOT NULL,
    delivery_days INT NOT NULL,
    action ENUM('OFFER','COUNTER','ACCEPT','REJECT') NOT NULL,
    reason VARCHAR(255) NULL,
    ai_recommendation VARCHAR(100) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (request_id) REFERENCES procurement_requests(request_id) ON DELETE CASCADE,
    FOREIGN KEY (sender_user_id) REFERENCES users(user_id),
    INDEX idx_offers_request(request_id),
    INDEX idx_offers_created(created_at)
);

CREATE TABLE IF NOT EXISTS negotiation_messages (
    message_id INT AUTO_INCREMENT PRIMARY KEY,
    negotiation_id INT NOT NULL,
    sender_type ENUM('BUYER_AGENT','SUPPLIER_AGENT','CUSTOMER','SUPPLIER') NOT NULL,
    message_type ENUM('OFFER','COUNTER_OFFER','ACCEPT','REJECT','INFO') NOT NULL,
    quantity INT,
    price DECIMAL(12,2),
    delivery_days INT,
    message_text TEXT,
    round_no INT DEFAULT 1,
    sender_user_id INT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (negotiation_id) REFERENCES negotiations(negotiation_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS decisions (
    decision_id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT,
    selected_supplier_id INT,
    quantity INT NOT NULL,
    final_price DECIMAL(12,2),
    expected_delivery_days INT,
    risk_score DECIMAL(6,5),
    decision_reason TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS orders (
    order_id INT AUTO_INCREMENT PRIMARY KEY,
    request_id INT NULL,
    customer_id INT NULL,
    product_id INT,
    supplier_id INT,
    quantity INT,
    unit_price DECIMAL(12,2),
    offered_price DECIMAL(12,2),
    delivery_days INT,
    expected_delivery_date DATE NULL,
    actual_delivery_date DATE NULL,
    status VARCHAR(40) DEFAULT 'CONFIRMED',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS agent_logs (
    log_id INT AUTO_INCREMENT PRIMARY KEY,
    agent_name VARCHAR(100) NOT NULL,
    action VARCHAR(150) NOT NULL,
    input_data JSON,
    output_data JSON,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS platform_sessions (
    session_token CHAR(64) PRIMARY KEY,
    user_id INT NOT NULL,
    expires_at DATETIME NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

-- =====================================================
-- 100 VERIFIED INDUSTRIAL SUPPLIERS SEED
-- =====================================================

INSERT INTO suppliers (supplier_name, location, reliability_score, average_lead_time, capacity, risk_score, status)
VALUES
  ('Supplier Alpha', 'Pune', 96.00, 7.00, 5000, 0.0800, 'ACTIVE'),
  ('Supplier Beta', 'Mumbai', 82.00, 11.00, 7000, 0.2100, 'ACTIVE'),
  ('Supplier Gamma', 'Nashik', 89.00, 9.00, 4500, 0.1500, 'ACTIVE'),
  ('Supplier Delta', 'Ahmedabad', 74.00, 14.00, 9000, 0.3200, 'ACTIVE'),
  ('Supplier Epsilon', 'Bengaluru', 98.00, 5.00, 6000, 0.0500, 'ACTIVE'),
  ('Supplier Zeta', 'Chennai', 91.00, 8.00, 7500, 0.1200, 'ACTIVE'),
  ('Supplier Eta', 'Delhi NCR', 94.00, 6.00, 5500, 0.0900, 'ACTIVE'),
  ('Supplier Theta', 'Hyderabad', 86.00, 10.00, 8000, 0.1800, 'ACTIVE'),
  ('Supplier Iota', 'Kolkata', 78.00, 13.00, 10000, 0.2700, 'ACTIVE'),
  ('Supplier Kappa', 'Coimbatore', 93.00, 7.00, 6200, 0.1100, 'ACTIVE'),
  ('Supplier Lambda', 'Vadodara', 95.50, 6.00, 5800, 0.0700, 'ACTIVE'),
  ('Supplier Mu', 'Gurugram', 88.00, 8.00, 6500, 0.1400, 'ACTIVE'),
  ('Supplier Nu', 'Surat', 92.00, 7.00, 7200, 0.1000, 'ACTIVE'),
  ('Supplier Xi', 'Jaipur', 85.00, 10.00, 8500, 0.1900, 'ACTIVE'),
  ('Supplier Omicron', 'Noida', 90.00, 8.00, 6000, 0.1300, 'ACTIVE'),
  ('Supplier Pi', 'Faridabad', 87.50, 9.00, 7800, 0.1600, 'ACTIVE'),
  ('Supplier Rho', 'Indore', 93.50, 6.50, 5200, 0.0900, 'ACTIVE'),
  ('Supplier Sigma', 'Nagpur', 83.00, 11.50, 9200, 0.2200, 'ACTIVE'),
  ('Supplier Tau', 'Bhopal', 86.50, 9.50, 6800, 0.1700, 'ACTIVE'),
  ('Supplier Upsilon', 'Visakhapatnam', 89.50, 8.50, 7400, 0.1300, 'ACTIVE'),
  ('Supplier Phi', 'Kochi', 94.00, 6.00, 5600, 0.0800, 'ACTIVE'),
  ('Supplier Chi', 'Ludhiana', 84.50, 10.50, 8200, 0.2000, 'ACTIVE'),
  ('Supplier Psi', 'Kanpur', 79.00, 12.50, 9500, 0.2600, 'ACTIVE'),
  ('Supplier Omega', 'Rajkot', 97.00, 5.50, 6100, 0.0600, 'ACTIVE'),
  ('Apex Global Tech', 'Sanand', 98.50, 4.50, 6800, 0.0400, 'ACTIVE'),
  ('Bharat Precision Forge', 'Jamshedpur', 92.50, 7.50, 11000, 0.1100, 'ACTIVE'),
  ('Titan Heavy Industries', 'Hosur', 96.00, 6.00, 8500, 0.0700, 'ACTIVE'),
  ('Zenith Advanced Dynamics', 'Bengaluru', 97.50, 5.00, 7200, 0.0500, 'ACTIVE'),
  ('Quantum Micro-Sensors', 'Hyderabad', 95.00, 6.50, 4800, 0.0800, 'ACTIVE'),
  ('Sterling Metal Works', 'Belagavi', 88.50, 8.50, 6400, 0.1400, 'ACTIVE'),
  ('Vardhman Electronics', 'Chandigarh', 91.00, 7.00, 5900, 0.1200, 'ACTIVE'),
  ('Synergy Automation Corp', 'Chennai', 94.50, 6.00, 7600, 0.0800, 'ACTIVE'),
  ('Dynamic Drive Systems', 'Mysuru', 90.50, 8.00, 6300, 0.1200, 'ACTIVE'),
  ('Precision Machining Ltd', 'Aurangabad', 86.00, 9.50, 7100, 0.1800, 'ACTIVE'),
  ('Continental Components', 'Pune', 96.50, 5.50, 8000, 0.0600, 'ACTIVE'),
  ('NexGen Power Modules', 'Noida', 93.00, 7.00, 5400, 0.1000, 'ACTIVE'),
  ('Vayu Aerospace Parts', 'Bengaluru', 99.00, 4.00, 3500, 0.0300, 'ACTIVE'),
  ('Orbit Electricals', 'Vadodara', 87.00, 9.00, 7900, 0.1600, 'ACTIVE'),
  ('Trident Fasteners', 'Ludhiana', 85.50, 10.00, 12000, 0.1900, 'ACTIVE'),
  ('Paramount Castings', 'Kolhapur', 88.00, 8.50, 9500, 0.1500, 'ACTIVE'),
  ('Matrix Robotics Solutions', 'Gurugram', 95.00, 5.50, 4200, 0.0700, 'ACTIVE'),
  ('Hindusthan Bearings', 'Ranchi', 84.00, 11.00, 8800, 0.2100, 'ACTIVE'),
  ('Falcon Toolings', 'Faridabad', 89.00, 8.00, 6700, 0.1400, 'ACTIVE'),
  ('Radiant Energy Packs', 'Ahmedabad', 92.50, 6.50, 5800, 0.1000, 'ACTIVE'),
  ('Surya Photovoltaics', 'Jaipur', 90.00, 7.50, 6400, 0.1300, 'ACTIVE'),
  ('Kirloskar Flow Systems', 'Nashik', 94.00, 6.50, 7500, 0.0900, 'ACTIVE'),
  ('Godrej Precision Equip', 'Mumbai', 95.50, 6.00, 7000, 0.0700, 'ACTIVE'),
  ('Tata Advanced Materials', 'Hosur', 97.00, 5.00, 8200, 0.0500, 'ACTIVE'),
  ('Larsen Micro-Engines', 'Hazira', 98.00, 4.80, 7500, 0.0400, 'ACTIVE'),
  ('Mahindra Component Works', 'Chakan', 93.50, 6.80, 8900, 0.0900, 'ACTIVE'),
  ('Bajaj Precision Tools', 'Waluj', 91.50, 7.50, 6800, 0.1100, 'ACTIVE'),
  ('Lucas TVS Alternators', 'Chennai', 94.00, 6.20, 8500, 0.0800, 'ACTIVE'),
  ('Sundram Fasteners Tech', 'Madurai', 95.00, 5.80, 10500, 0.0700, 'ACTIVE'),
  ('Bharat Forge Advanced', 'Baramati', 96.50, 5.20, 9800, 0.0600, 'ACTIVE'),
  ('Ashoka Machine Tools', 'Batala', 83.50, 11.00, 7200, 0.2200, 'ACTIVE'),
  ('Crompton Industrial Drives', 'Bhopal', 90.00, 8.00, 6400, 0.1300, 'ACTIVE'),
  ('Havells Switchgear Tech', 'Haridwar', 93.50, 6.50, 7800, 0.0900, 'ACTIVE'),
  ('Schneider Grid Systems', 'Bengaluru', 97.00, 5.00, 6200, 0.0500, 'ACTIVE'),
  ('ABB Power Converters', 'Vadodara', 96.00, 5.50, 5900, 0.0700, 'ACTIVE'),
  ('Siemens Industrial Gear', 'Kalwa', 97.50, 4.80, 6600, 0.0500, 'ACTIVE'),
  ('Bosch Motion Solutions', 'Bidadi', 98.00, 4.50, 7400, 0.0400, 'ACTIVE'),
  ('Denso Thermal Systems', 'Manesar', 94.50, 6.00, 8200, 0.0800, 'ACTIVE'),
  ('Valeo Friction Materials', 'Sanand', 92.00, 7.00, 7600, 0.1100, 'ACTIVE'),
  ('Magna Stamping Works', 'Sanand', 91.00, 7.50, 11500, 0.1200, 'ACTIVE'),
  ('Motherson Wiring Tech', 'Noida', 95.00, 5.80, 13000, 0.0700, 'ACTIVE'),
  ('Endurance Auto Systems', 'Pithampur', 89.50, 8.00, 8400, 0.1400, 'ACTIVE'),
  ('Uno Minda Electronics', 'Bawal', 93.00, 6.50, 7900, 0.1000, 'ACTIVE'),
  ('Gabriel Shock Absorbers', 'Khadki', 92.50, 6.80, 7100, 0.1000, 'ACTIVE'),
  ('Subros Thermal Devices', 'Noida', 88.50, 8.20, 6500, 0.1500, 'ACTIVE'),
  ('Lumax Automotive Lighting', 'Dharuhera', 90.00, 7.80, 8300, 0.1300, 'ACTIVE'),
  ('Varroc Lighting Systems', 'Chakan', 93.00, 6.50, 8700, 0.1000, 'ACTIVE'),
  ('Jamna Auto Springs', 'Yamuna Nagar', 87.50, 9.00, 10200, 0.1600, 'ACTIVE'),
  ('Rane Steering Systems', 'Puducherry', 94.00, 6.20, 6900, 0.0800, 'ACTIVE'),
  ('Suprajit Cables', 'Bengaluru', 95.50, 5.50, 12500, 0.0600, 'ACTIVE'),
  ('Sandhar Locking Systems', 'Gurugram', 89.00, 8.00, 7500, 0.1400, 'ACTIVE'),
  ('Sharda Motor Exhaust', 'Greater Noida', 88.00, 8.50, 8100, 0.1500, 'ACTIVE'),
  ('Jay Bharat Maruti Stampings', 'Gurugram', 92.00, 7.00, 9400, 0.1100, 'ACTIVE'),
  ('Omax Auto Heavy Parts', 'Dharuhera', 85.00, 10.00, 8600, 0.1900, 'ACTIVE'),
  ('Fiem Industries Tech', 'Kundli', 89.50, 8.00, 6300, 0.1400, 'ACTIVE'),
  ('Munjal Showa Dampers', 'Manesar', 93.50, 6.50, 7700, 0.0900, 'ACTIVE'),
  ('Rico Auto Machined Parts', 'Dharuhera', 87.00, 9.00, 8900, 0.1600, 'ACTIVE'),
  ('Sona BLW Precision', 'Gurugram', 96.00, 5.20, 8200, 0.0600, 'ACTIVE'),
  ('BKT Industrial Wheels', 'Waluj', 91.00, 7.50, 9500, 0.1200, 'ACTIVE'),
  ('Balkrishna Heavy Tyres', 'Bhuj', 90.00, 8.00, 11000, 0.1300, 'ACTIVE'),
  ('MRF Conveyor Belts', 'Arakkonam', 94.50, 6.20, 10800, 0.0800, 'ACTIVE'),
  ('Apollo Tyres Industrial', 'Limda', 93.00, 6.80, 9900, 0.1000, 'ACTIVE'),
  ('CEAT Specialized Drives', 'Halol', 91.50, 7.20, 8500, 0.1100, 'ACTIVE'),
  ('JK Tyre Engineered Rubber', 'Kankroli', 89.00, 8.20, 9200, 0.1400, 'ACTIVE'),
  ('TVS Srichakra Mouldings', 'Madurai', 93.50, 6.50, 7800, 0.0900, 'ACTIVE'),
  ('Wheels India Heavy Rims', 'Sriperumbudur', 94.00, 6.00, 8600, 0.0800, 'ACTIVE'),
  ('Steel Strips Wheel Works', 'Dappar', 86.50, 9.50, 9300, 0.1700, 'ACTIVE'),
  ('Kalyani Strategic Alloys', 'Pune', 97.00, 5.00, 9600, 0.0500, 'ACTIVE'),
  ('Mukand Industrial Steels', 'Thane', 88.00, 8.80, 11200, 0.1500, 'ACTIVE'),
  ('Jindal Stainless Precision', 'Hisar', 95.00, 6.00, 14000, 0.0700, 'ACTIVE'),
  ('SAIL Alloy Steels', 'Durgapur', 84.00, 11.00, 16000, 0.2100, 'ACTIVE'),
  ('RINL Long Products', 'Visakhapatnam', 87.00, 9.50, 15000, 0.1600, 'ACTIVE'),
  ('Hindalco Extrusions', 'Renukoot', 93.50, 6.50, 13500, 0.0900, 'ACTIVE'),
  ('Nalco Smelter Components', 'Angul', 89.00, 8.50, 12800, 0.1400, 'ACTIVE'),
  ('Vedanta Aluminium Works', 'Jharsuguda', 92.00, 7.00, 18000, 0.1100, 'ACTIVE'),
  ('Century Metal Recycling', 'Tatarpur', 88.50, 8.50, 14500, 0.1500, 'ACTIVE')
ON DUPLICATE KEY UPDATE
  location=VALUES(location),
  reliability_score=VALUES(reliability_score),
  average_lead_time=VALUES(average_lead_time),
  capacity=VALUES(capacity),
  risk_score=VALUES(risk_score),
  status='ACTIVE';

