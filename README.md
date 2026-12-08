# Reliable Multi-Agent Supply Chain with Risk-Aware Negotiation

A comprehensive, production-grade, research-backed Multi-Agent AI system designed to automate procurement feasibility analysis, ML-driven delivery risk prediction, supplier performance scoring, and authentic two-sided commercial negotiations.

---

## 1. Project Overview

Modern supply chains face severe friction from unpredictable logistics delays, supplier capacity bottlenecks, and adversarial pricing negotiations. **Reliable Multi-Agent Supply Chain with Risk-Aware Negotiation** solves this challenge by deploying seven specialized AI agents working together:

1. **Supply Chain Orchestrator**: Centrally coordinates agent interactions and workflow execution.
2. **Demand Forecasting Agent**: Employs HistGradientBoosting models on historical sales datasets to project daily demand and demand volatility.
3. **Inventory Agent**: Checks current warehouse stock levels, shortfall, and safety buffers in MySQL.
4. **Supplier Agent**: Evaluates supplier historical delay rates, quality scores, capacities, and unit pricing.
5. **Risk Assessment Agent**: Runs trained machine learning models on 180,519 DataCo supply chain records to predict late delivery risk probability.
6. **Negotiation Agent**: Enforces round-based bargaining rules, turn validation, pricing bounds, and records real human-in-the-loop decisions.
7. **Decision Agent**: Synthesizes delivery risk, supplier reliability, inventory feasibility, and budgetary constraints into actionable operational decisions (`PROCEED`, `MONITOR_AND_NEGOTIATE`, `NEGOTIATION_REQUIRED`).

---

## 2. Architecture

```text
                                 [ Web Browser ]
                          (Customer / Supplier / Admin)
                                       │
                                       ▼
                     [ FastAPI REST API & Static Server ]
                          (http://127.0.0.1:8000)
                                       │
                                       ▼
                       [ Supply Chain Orchestrator ]
         ┌───────────────┬─────────────┼───────────────┬──────────────┐
         ▼               ▼             ▼               ▼              ▼
  [ Demand Agent ] [ Inventory ] [ Risk Agent ] [ Supplier ] [ Decision Agent ]
  (HistGradBoost)  (Warehouse)   (DataCo ML)    (Reliability) (Multi-Criteria)
                                                       │
                                                       ▼
                                            [ Negotiation Agent ]
                                         (Controller & Advisor Box)
                                                       │
                                       ▼               ▼
                              [ MySQL Database: supply_chain_ai ]
               (users, products, inventory, procurement_requests, negotiations,
                 offers, negotiation_messages, orders, supplier_performance)
```

---

## 3. Features

- **Enterprise Website-First Interface**: 100% usable directly in modern web browsers without requiring Swagger.
- **Role-Based Access Control (RBAC)**: Secure SHA-256 / PBKDF2 password hashing with JWT Bearer token authentication for **Customer**, **Supplier**, and **Admin** roles.
- **Genuine Two-Sided Negotiation**: Real human-in-the-loop bargaining. Offers and counter-offers are persisted to MySQL with turn enforcement (parties cannot counter themselves consecutively) and max-round limits (5 rounds).
- **AI Supplier Advisor**: During negotiations, suppliers receive intelligent recommendation guidance including cost floor, minimum delivery lead time, and dynamic counter-price calculation.
- **Transparent Multi-Agent Feasibility**: Real-time evaluation of stock levels, demand spikes, delivery risk, and supplier feasibility before procurement requests are issued.
- **Admin Command Telemetry**: Live operational dashboards tracking active negotiations, completed contracts, rejection ratios, and agent audit logs.

---

## 4. Technologies

- **Backend**: Python 3.12+ / 3.14, FastAPI, Uvicorn, Pydantic v2, HTTPX.
- **Machine Learning**: Scikit-Learn (HistGradientBoostingRegressor, LogisticRegression), XGBoost, Pandas, NumPy, Joblib.
- **Database**: MySQL 8.0+ / MariaDB (`mysql-connector-python`).
- **Frontend**: Responsive Single-Page Application (HTML5, Vanilla CSS3 with glassmorphism/dark theme tokens, Vanilla ES6+ JavaScript, Font Awesome, Google Fonts Inter & Outfit).

---

## 5. Folder Structure

```text
reliable-multi-agent-supply-chain/
├── agents/                       # Specialized AI Agent implementations
│   ├── orchestrator.py           # Master Supply Chain Orchestrator
│   ├── demand_agent.py           # Demand Forecasting Agent (HistGradientBoosting)
│   ├── inventory_agent.py        # Warehouse Inventory & Stockout Agent
│   ├── risk_agent.py             # Late Delivery Risk Agent (ML Classifier)
│   ├── supplier_agent.py         # Supplier Scoring & Feasibility Agent
│   ├── decision_agent.py         # Multi-Criteria Decision Agent
│   └── negotiation_agent.py      # Negotiation Controller & State Machine
├── backend/                      # FastAPI Application
│   ├── main.py                   # REST API routes & Static Web Server
│   ├── config.py                 # Centralized environment & database configuration
│   ├── schemas.py                # Pydantic request/response models
│   ├── schemas_platform.py       # Platform authentication & negotiation schemas
│   └── platform.py               # Shared helpers & database utilities
├── database/                     # MySQL Database Assets
│   ├── setup_db.py               # Safe, idempotent DB initialization & seeder
│   └── platform_schema.sql       # Complete relational schema
├── data/                         # Data directory
│   ├── raw/                      # Raw datasets (DataCo Supply Chain)
│   └── processed/                # Preprocessed features and historical records
├── frontend/                     # Modern Enterprise Web Interface
│   ├── index.html                # Unified Single-Page Application layout
│   ├── style.css                 # Dark theme, glassmorphism, responsive styles
│   └── app.js                    # API client, state management, UI rendering
├── models/                       # Trained ML models (.joblib)
├── tests/                        # Automated Test Suites
│   ├── test_impossible_and_rejections.py # Edge cases, validation, rejection tests
├── test_complete_platform.py     # Comprehensive 19-point end-to-end test suite
├── requirements.txt              # Python package dependencies
├── .env.example                  # Environment configuration template
└── README.md                     # Complete project documentation
```

---

## 6. Database Setup

Ensure your local MySQL service is active. The database setup script automatically creates the database if missing, adds required tables and indexes, and seeds demo accounts without duplicating records:

```powershell
# Run the database setup script
python database/setup_db.py
```

### Supported Tables:
- `users`: User profiles with hashed credentials and role assignments.
- `customers` & `suppliers`: Role-specific business profile attributes.
- `products`: Catalog items, baseline unit costs, and categories.
- `inventory`: Real-time stock levels, allocated units, and safety stock.
- `procurement_requests`: Initial purchase inquiries and target constraints.
- `negotiations`: State machine tracking rounds, current turn, and final status.
- `offers`: Audit trail of every unit price, quantity, and delivery days bid.
- `negotiation_messages`: Commercial messages, counter explanations, and rejection reasons.
- `orders`: Confirmed, legally binding purchase orders upon accepted negotiations.
- `supplier_performance`: 65,752 historical delivery track records.
- `decisions`: Persistent audit log of Decision Agent recommendations.

---

## 7. Python Environment & Installation

```powershell
# 1. Navigate to project root
cd reliable-multi-agent-supply-chain

# 2. Create virtual environment
python -m venv venv

# 3. Activate virtual environment
venv\Scripts\activate

# 4. Upgrade pip and install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt
```

---

## 8. Environment Variables

Create a `.env` file in the project root if your MySQL settings differ from default:

```ini
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=YourPasswordHere
DB_NAME=supply_chain_ai
```

If `.env` is omitted, `backend/config.py` safely falls back to standard local credentials.

---

## 9. How to Start the Application

Start the FastAPI application directly using Uvicorn or the startup runner:

```powershell
# Option A: Run via uvicorn directly
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload

# Option B: Run via root runner
python run_backend.py
```

Open your web browser at:
👉 **`http://127.0.0.1:8000/`** (or `http://127.0.0.1:8000/app/`)

Swagger Interactive API Documentation is also available at:
`http://127.0.0.1:8000/docs`

---

## 10. Demo Login Accounts

Pre-seeded demo credentials for instant testing:

| Role | Email | Password | Location | Reliability | Lead Time | Capacity |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Customer** | `customer@demo.local` | `Customer@123` | Mumbai | — | — | Procurement Buyer |
| **Supplier Alpha** | `supplier1@demo.local` | `Supplier@123` | Pune | 96% | 7 days | 5,000 units |
| **Supplier Beta** | `supplier2@demo.local` | `Supplier@123` | Bengaluru | 88% | 10 days | 8,000 units |
| **Supplier Gamma**| `supplier3@demo.local` | `Supplier@123` | Delhi NCR | 78% | 14 days | 3,000 units |
| **Supplier Delta**| `supplier4@demo.local` | `Supplier@123` | Chennai | 92% | 8 days | 4,500 units |
| **Supplier Epsilon**| `supplier5@demo.local` | `Supplier@123` | Bengaluru | 98% | 5 days | 6,000 units (Fastest) |
| **Supplier Zeta** | `supplier6@demo.local` | `Supplier@123` | Chennai | 91% | 6 days | 7,500 units |
| **Supplier Eta** | `supplier7@demo.local` | `Supplier@123` | Delhi NCR | 84% | 9 days | 5,500 units |
| **Supplier Theta** | `supplier8@demo.local` | `Supplier@123` | Hyderabad | 95% | 7 days | 9,000 units |
| **Supplier Iota** | `supplier9@demo.local` | `Supplier@123` | Kolkata | 74% | 12 days | 4,000 units |
| **Supplier Kappa** | `supplier10@demo.local`| `Supplier@123` | Coimbatore | 93% | 6 days | 10,000 units (Highest Cap) |
| **System Admin** | `admin@demo.local` | `Admin@123` | HQ | — | — | Full Visibility & Telemetry |

*(Quick 1-Click Login buttons are conveniently available on the login page.)*

---

## 11. Workflows

### A. Customer Workflow
1. Log in as `customer@demo.local`.
2. Click **New Procurement Request**.
3. Select an item (e.g., *Industrial Sensor*), enter quantity (e.g., `100`), and target delivery lead time (e.g., `6` days).
4. Click **Run AI Risk & Feasibility Analysis**.
5. The system displays:
   - Delivery Risk Probability & Risk Level
   - Demand Forecast & Inventory availability
   - Comparative ranking of all active suppliers with reliability metrics
6. Select a supplier (e.g., *Supplier Alpha*), specify your opening offer (e.g., `₹1200.00`), and click **Submit Request & Open Negotiation**.
7. Track live status in the **Negotiations** view.

### B. Supplier Workflow
1. Log in as `supplier1@demo.local` (in another browser or incognito window).
2. The **Incoming Procurement Requests** dashboard displays the customer's request.
3. Click **View & Negotiate** to enter the negotiation room.
4. Review the **AI Negotiation Advisor** recommendations (cost floor, recommended counter price).
5. Choose an action:
   - **Accept**: Agrees to current terms and confirms the order immediately.
   - **Counter**: Proposes revised price and delivery days (e.g., `₹1275.00` / `6` days).
   - **Reject**: Declines with a mandatory audit reason.
6. Submit action; status updates immediately in MySQL.

### C. Negotiation Engine Rules
- **Turn Taking**: Consecutive submissions by the same user role are blocked.
- **Round Enforcement**: Maximum 5 negotiation rounds. If round limit is exceeded, negotiation status transitions to `FAILED`.
- **Constraint Validation**: Negative or zero prices/quantities/delivery days are strictly blocked with HTTP 422/400.
- **Order Generation**: When either party accepts an offer, the negotiation status transitions to `ACCEPTED` and a formal order record is inserted into `orders` with `CONFIRMED` status.

---

## 12. Machine Learning Models & Dataset Handling

### ML Models
1. **Delivery Risk Classifier**: Trained on 180,519 order transactions from the DataCo dataset. Evaluates shipment attributes to predict probability of late delivery (`HIGH`, `MEDIUM`, `LOW`).
2. **Demand Forecasting Regressor**: Uses a `HistGradientBoostingRegressor` trained on historical sales features to forecast expected daily/monthly consumption and demand volatility.

### Dataset Integrity & Research Separation
> **Important Distinction**:
> The DataCo dataset contains comprehensive order and shipment logs, but does *not* provide realistic vendor-specific IDs.
> To ensure academic and empirical integrity, the system **strictly separates**:
> - **Delivery Risk Prediction**: Modeled from DataCo logistics attributes.
> - **Supplier Risk Assessment**: Derived from historical supplier performance records (`supplier_performance` table).

---

## 13. API Documentation Reference

| Method | Endpoint | Description | Role Required |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | Service health & agent status | Public |
| `POST` | `/api/auth/login` | User authentication & JWT issuance | Public |
| `GET` | `/api/me` | Current authenticated user profile | Authenticated |
| `GET` | `/api/products` | Retrieve catalog products & inventory | Authenticated |
| `GET` | `/api/suppliers` | Retrieve active suppliers (all 10 suppliers) | Authenticated |
| `GET` | `/api/suppliers/recommendations` | AI Top Supplier Recommendations for Customer Order | Customer / Admin |
| `GET` | `/api/supplier/order-recommendations`| AI Customer Opportunity Matcher for Supplier | Supplier / Admin |
| `GET` | `/api/case-studies` | 6 Operational & Research Case Studies | Authenticated |
| `GET` | `/api/dataset/categories` | DataCo categories with sales & delay statistics | Authenticated |
| `GET` | `/api/dataset/records` | Paginated DataCo records with multi-criteria filters | Authenticated |
| `GET` | `/api/analytics/filtered` | Analytics Studio multi-filter aggregation engine | Authenticated |
| `POST` | `/api/orders/analyze` | Multi-agent risk, feasibility & top supplier check | Customer / Admin |
| `POST` | `/api/procurement-requests` | Create request & initiate negotiation | Customer |
| `GET` | `/api/requests` | List procurement requests | Authenticated |
| `GET` | `/api/requests/{id}` | Detailed negotiation state & timeline | Authenticated |
| `POST` | `/api/requests/{id}/offer` | Submit offer / counter / accept / reject | Authenticated |
| `GET` | `/api/orders` | View confirmed purchase orders | Authenticated |
| `GET` | `/api/admin/dashboard` | Administrative metrics & telemetry | Admin |
| `GET` | `/api/admin/agent-logs` | Agent audit log stream | Admin |

---

## 14. Testing & Verification

Run the automated test suites using the active environment:

```powershell
# 1. Run Complete Platform 19-Point End-to-End Test Suite
python test_complete_platform.py

# 2. Run New Feature Verification Suite (Case Studies, Dataset, Analytics, Recommendations)
python tests/test_new_features.py

# 3. Run Edge Cases, Impossible Constraints & Rejection Test Suite
python tests/test_impossible_and_rejections.py
```

### Verified Test Cases:
✔ Health check & 7-Agent initialization  
✔ Invalid credential rejection  
✔ Customer, Supplier, and Admin authentication  
✔ Product catalog & real-time inventory queries  
✔ 180k-row DataCo ML delivery risk prediction  
✔ Supplier performance & multi-criteria decision matrix  
✔ Procurement request creation & opening offers  
✔ Supplier counter-offers & AI Guidance Advisor  
✔ Strict turn enforcement (consecutive counter prevention)  
✔ Customer counter-offer submission  
✔ Supplier accept & confirmed order generation in MySQL  
✔ Orders visibility in both Customer & Supplier dashboards  
✔ Formal rejection flow with audit reasons persisted in MySQL  
✔ Zero and negative value input validation  
✔ Impossible delivery constraint detection  
✔ Admin dashboard analytics and telemetry  

---

## 15. Troubleshooting

- **MySQL Connection Refused**: Verify that your MySQL server is running on port 3306 and check credentials in `.env`.
- **ModuleNotFoundError**: Ensure you have activated the virtual environment (`venv\Scripts\activate`) and installed all dependencies from `requirements.txt`.
- **Database Schema Updates**: If tables need refresh, re-run `python database/setup_db.py`. The script is safe and non-destructive.

---

## 16. Known Limitations

1. **Local Single-Instance Storage**: File-based session management and direct MySQL connection pooling are optimized for single-node / demonstration deployment.
2. **Synchronous ML Inference**: Model predictions run synchronously within request lifecycles. For high-volume multi-tenant scaling, task queues (e.g. Celery / Redis) can be added.
