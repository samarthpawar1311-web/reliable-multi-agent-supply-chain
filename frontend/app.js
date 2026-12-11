/**
 * Reliable Multi-Agent Supply Chain with Risk-Aware Negotiation
 * Frontend Single Page Application (SPA)
 */

const API_BASE = '';
let token = localStorage.getItem('sc_token');
let currentUser = JSON.parse(localStorage.getItem('sc_user') || 'null');
let productsCache = [];
let suppliersCache = [];
let currentRequestData = null;
let lastAnalysisResult = null;

// DOM Helpers
const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => document.querySelectorAll(selector);
const esc = (x) => String(x ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;' }[m]));

// Toast Notification
function showToast(message, type = 'info') {
    const container = $('#toast-container');
    if (!container) return;
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `<span>${esc(message)}</span>`;
    container.appendChild(toast);
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(100%)';
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

// API Client
async function api(path, options = {}) {
    options.headers = { ...(options.headers || {}) };
    if (token) {
        options.headers['Authorization'] = `Bearer ${token}`;
    }
    if (options.body && typeof options.body !== 'string') {
        options.headers['Content-Type'] = 'application/json';
        options.body = JSON.stringify(options.body);
    }
    try {
        const res = await fetch(API_BASE + path, options);
        const data = await res.json().catch(() => ({ detail: res.statusText }));
        if (res.status === 401) {
            logout();
            throw new Error(data.detail || 'Session expired. Please sign in again.');
        }
        if (!res.ok) {
            throw new Error(data.detail || 'An error occurred during request processing.');
        }
        return data;
    } catch (err) {
        showToast(err.message, 'danger');
        throw err;
    }
}

// Authentication
function logout() {
    if (token) {
        fetch(API_BASE + '/api/auth/logout', {
            method: 'POST',
            headers: { 'Authorization': `Bearer ${token}` }
        }).catch(() => {});
    }
    localStorage.removeItem('sc_token');
    localStorage.removeItem('sc_user');
    token = null;
    currentUser = null;
    if (typeof unmountAiAssistant === 'function') unmountAiAssistant();
    renderLanding();
}

async function doLogin(email, password) {
    try {
        const res = await api('/api/auth/login', {
            method: 'POST',
            body: { email: email.trim(), password }
        });
        token = res.token;
        currentUser = res.user;
        localStorage.setItem('sc_token', token);
        localStorage.setItem('sc_user', JSON.stringify(currentUser));
        showToast(`Welcome back, ${currentUser.name}!`, 'success');
        await bootApp();
    } catch (e) {
        const errEl = $('#login-error');
        if (errEl) errEl.textContent = e.message;
    }
}

// Application Boot
async function bootApp() {
    try {
        productsCache = await api('/api/products');
        suppliersCache = await api('/api/suppliers');
        renderShell();
        if (currentUser.role === 'ADMIN') {
            navigate('admin');
        } else if (currentUser.role === 'SUPPLIER') {
            navigate('supplier_dashboard');
        } else {
            navigate('dashboard');
        }
    } catch (e) {
        console.error('Boot error:', e);
    }
}

// App Shell Render
// App Shell Render
function renderShell() {
    $('#app').innerHTML = `
        <div class="shell">
            <header class="top-nav">
                <div class="flex items-center gap-3">
                    <div class="brand" onclick="navigate('dashboard')">
                        <div class="brand-icon-box">⚡</div>
                        <div>
                            SupplyChain <span class="gradient-text">AI</span>
                            <span class="brand-tag">Enterprise</span>
                        </div>
                    </div>
                    <div class="system-status-pill">
                        <span class="live-pulse-dot"></span> 7 AI Agents Online · MySQL Connected · 100 Suppliers Active · ML Risk Engine Active
                    </div>
                </div>
                <div class="flex items-center gap-2">
                    <button class="btn-sm" onclick="navigate('graphical_analysis')" style="background: linear-gradient(135deg, #12345A 0%, #3182CE 100%); color: #FFFFFF; border: 1px solid #0B2545; box-shadow: 0 3px 12px rgba(18, 52, 90, 0.25); font-weight: 700; display: inline-flex; align-items: center; gap: 0.4rem; padding: 0.42rem 0.95rem; cursor: pointer;">
                        <span>📈</span>
                        <span>Graphical Analysis</span>
                        <span style="background: #EAF4FC; color: #12345A; font-size: 0.68rem; font-weight: 900; padding: 0.1rem 0.4rem; border-radius: 9999px;">PRO</span>
                    </button>
                    <div class="user-badge">
                        <div class="user-info">
                            <span class="user-name">${esc(currentUser.name)}</span>
                            <span class="user-role-badge role-${currentUser.role}">${currentUser.role}</span>
                        </div>
                        <button class="secondary btn-sm" onclick="logout()">Sign Out</button>
                    </div>
                </div>
            </header>
            <div class="layout">
                <aside class="sidebar">
                    <nav class="nav-menu" id="nav-menu">
                        ${currentUser.role === 'ADMIN' ? `
                            <div class="nav-section-title">CONTROL CENTER</div>
                            <button data-page="admin" onclick="navigate('admin')">📊 Admin Dashboard</button>
                            <button data-page="graphical_analysis" onclick="navigate('graphical_analysis')">📈 Graphical Analysis <span class="nav-badge new">PRO</span></button>
                            <button data-page="analytics" onclick="navigate('analytics')">⚡ Analytics Studio</button>
                            <button data-page="dataset" onclick="navigate('dataset')">📑 DataCo Dataset (180k)</button>

                            <div class="nav-section-title">OPERATIONS & WORKFLOWS</div>
                            <button data-page="requests" onclick="navigate('requests')">💬 Active Negotiations</button>
                            <button data-page="orders" onclick="navigate('orders')">📦 Confirmed Orders</button>

                            <div class="nav-section-title">ECOSYSTEM DIRECTORY</div>
                            <button data-page="suppliers" onclick="navigate('suppliers')">🏢 100 Verified Suppliers <span class="nav-badge count">100</span></button>
                            <button data-page="products" onclick="navigate('products')">📦 Catalog & Stock</button>
                            <button data-page="case_studies" onclick="navigate('case_studies')">📚 Case Studies (6)</button>
                        ` : currentUser.role === 'SUPPLIER' ? `
                            <div class="nav-section-title">SUPPLIER PORTAL</div>
                            <button data-page="supplier_dashboard" onclick="navigate('supplier_dashboard')">📥 Supplier Dashboard</button>
                            <button data-page="graphical_analysis" onclick="navigate('graphical_analysis')">📈 Graphical Analysis <span class="nav-badge new">PRO</span></button>
                            <button data-page="requests" onclick="navigate('requests')">💬 Active Negotiations</button>
                            <button data-page="orders" onclick="navigate('orders')">✅ Confirmed Orders</button>

                            <div class="nav-section-title">INTELLIGENCE & DATA</div>
                            <button data-page="analytics" onclick="navigate('analytics')">⚡ Analytics Studio</button>
                            <button data-page="dataset" onclick="navigate('dataset')">📑 DataCo Dataset (180k)</button>
                            <button data-page="case_studies" onclick="navigate('case_studies')">📚 Case Studies (6)</button>
                        ` : `
                            <div class="nav-section-title">BUYER OPERATIONS</div>
                            <button data-page="dashboard" onclick="navigate('dashboard')">🏠 Buyer Dashboard</button>
                            <button data-page="new_procurement" onclick="navigate('new_procurement')">➕ New Procurement</button>
                            <button data-page="requests" onclick="navigate('requests')">💬 Negotiations</button>
                            <button data-page="orders" onclick="navigate('orders')">📦 Finalized Orders</button>

                            <div class="nav-section-title">VISUAL INTELLIGENCE</div>
                            <button data-page="graphical_analysis" onclick="navigate('graphical_analysis')">📈 Graphical Analysis <span class="nav-badge new">PRO</span></button>
                            <button data-page="analytics" onclick="navigate('analytics')">⚡ Analytics Studio</button>
                            <button data-page="dataset" onclick="navigate('dataset')">📑 DataCo Dataset (180k)</button>

                            <div class="nav-section-title">SUPPLIER DIRECTORY</div>
                            <button data-page="suppliers" onclick="navigate('suppliers')">🏢 100 Verified Suppliers <span class="nav-badge count">100</span></button>
                            <button data-page="case_studies" onclick="navigate('case_studies')">📚 Case Studies (6)</button>
                        `}
                    </nav>
                    <div class="sidebar-footer">
                        <b>Reliable Multi-Agent AI</b><br>
                        7 Agents · 100 Suppliers · 180k Orders
                    </div>
                </aside>
                <main class="main-content" id="main-content"></main>
            </div>
        </div>
    `;
    if (typeof mountAiAssistant === 'function') mountAiAssistant(currentUser);
}

// Router & Page Navigation
function navigate(page, param = null) {
    $$('#nav-menu button').forEach(btn => {
        const isMatch = btn.dataset.page === page || 
                        ((page === 'visuals' || page === 'graphical_analysis') && 
                         (btn.dataset.page === 'visuals' || btn.dataset.page === 'graphical_analysis'));
        btn.classList.toggle('active', isMatch);
    });

    if (page === 'dashboard') renderCustomerDashboard();
    else if (page === 'supplier_dashboard') renderSupplierDashboard();
    else if (page === 'new_procurement') renderNewProcurement(param);
    else if (page === 'requests') renderRequestsList();
    else if (page === 'negotiation') renderNegotiationPage(param);
    else if (page === 'orders') renderOrdersPage();
    else if (page === 'admin') renderAdminDashboard();
    else if (page === 'suppliers') renderSuppliersCatalog();
    else if (page === 'products') renderProductsCatalog();
    else if (page === 'dataset') renderDatasetExplorer();
    else if (page === 'analytics') renderAdvancedAnalytics();
    else if (page === 'visuals' || page === 'graphical_analysis') renderGraphicalAnalysis();
    else if (page === 'case_studies') renderCaseStudies();
}

// =========================================================
// SHARED CHART & VISUALIZATION UTILITIES
// =========================================================

let chartWaitRetries = 0;
function ensureChartJsLoaded(callback) {
    if (typeof Chart !== 'undefined') {
        callback();
    } else if (chartWaitRetries < 25) {
        chartWaitRetries++;
        setTimeout(() => ensureChartJsLoaded(callback), 100);
    } else {
        console.warn('Chart.js not detected after 2.5s, using SVG fallback renderers.');
        callback();
    }
}

function safeRenderDualAxisChart(canvasEl, trends) {
    if (!canvasEl) return;
    ensureChartJsLoaded(() => {
        if (typeof Chart === 'undefined') {
            renderSvgDualAxisFallback(canvasEl, trends);
            return;
        }
        const ctx = canvasEl.getContext ? canvasEl.getContext('2d') : null;
        if (!ctx) return;
        
        try {
            const existing = Chart.getChart(canvasEl);
            if (existing) existing.destroy();
        } catch (e) {}

        const months = trends.map(t => t.month);
        const orderCounts = trends.map(t => Number(t.orders || 0));
        const salesAmounts = trends.map(t => Number(t.sales || 0));

        try {
            new Chart(ctx, {
                type: 'bar',
                data: {
                    labels: months,
                    datasets: [
                        {
                            type: 'bar',
                            label: 'Orders Processed',
                            data: orderCounts,
                            backgroundColor: 'rgba(49, 130, 206, 0.72)',
                            borderColor: '#12345A',
                            borderWidth: 1.5,
                            borderRadius: 4,
                            yAxisID: 'y'
                        },
                        {
                            type: 'line',
                            label: 'Revenue (₹)',
                            data: salesAmounts,
                            borderColor: '#12345A',
                            backgroundColor: 'rgba(18, 52, 90, 0.10)',
                            borderWidth: 2.5,
                            tension: 0.35,
                            fill: true,
                            pointBackgroundColor: '#3182CE',
                            pointRadius: 3,
                            yAxisID: 'y1'
                        }
                    ]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    interaction: { mode: 'index', intersect: false },
                    plugins: {
                        legend: { labels: { color: '#172B45', font: { family: 'Inter', size: 11 } } },
                        tooltip: {
                            backgroundColor: '#0B2545',
                            borderColor: '#5BA4E5',
                            titleColor: '#D6EAF8',
                            bodyColor: '#FFFFFF',
                            borderWidth: 1,
                            callbacks: {
                                label: function(c) {
                                    if (c.dataset.yAxisID === 'y1') return 'Sales: ₹' + Number(c.raw).toLocaleString();
                                    return 'Orders: ' + Number(c.raw).toLocaleString();
                                }
                            }
                        }
                    },
                    scales: {
                        x: { grid: { color: 'rgba(18, 52, 90, 0.08)' }, ticks: { color: '#64748B', font: { size: 10 } } },
                        y: {
                            type: 'linear',
                            position: 'left',
                            grid: { color: 'rgba(18, 52, 90, 0.08)' },
                            ticks: { color: '#64748B', font: { size: 10 } },
                            title: { display: false }
                        },
                        y1: {
                            type: 'linear',
                            position: 'right',
                            grid: { drawOnChartArea: false },
                            ticks: {
                                color: '#64748B',
                                font: { size: 10 },
                                callback: v => '₹' + (v >= 1000000 ? (v / 1000000).toFixed(1) + 'M' : (v / 1000).toFixed(0) + 'k')
                            },
                            title: { display: false }
                        }
                    }
                }
            });
        } catch (err) {
            console.error('safeRenderDualAxisChart error:', err);
            renderSvgDualAxisFallback(canvasEl, trends);
        }
    });
}

function safeRenderDonutChart(canvasEl, labels, values) {
    if (!canvasEl) return;
    ensureChartJsLoaded(() => {
        if (typeof Chart === 'undefined') {
            renderSvgDonutFallback(canvasEl, labels, values);
            return;
        }
        const ctx = canvasEl.getContext ? canvasEl.getContext('2d') : null;
        if (!ctx) return;

        try {
            const existing = Chart.getChart(canvasEl);
            if (existing) existing.destroy();
        } catch (e) {}

        try {
            new Chart(ctx, {
                type: 'doughnut',
                data: {
                    labels: labels,
                    datasets: [{
                        data: values,
                        backgroundColor: ['#12345A', '#3182CE', '#5BA4E5', '#B91C1C', '#B45309', '#157347'],
                        borderColor: '#FFFFFF',
                        borderWidth: 2,
                        hoverOffset: 6
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    cutout: '65%',
                    plugins: {
                        legend: { position: 'bottom', labels: { color: '#172B45', padding: 8, font: { family: 'Inter', size: 10 } } },
                        tooltip: {
                            backgroundColor: '#0B2545',
                            borderColor: '#5BA4E5',
                            titleColor: '#D6EAF8',
                            bodyColor: '#FFFFFF',
                            borderWidth: 1,
                            callbacks: {
                                label: function(c) {
                                    const total = c.dataset.data.reduce((a, b) => a + Number(b), 0);
                                    const pct = total > 0 ? ((c.raw / total) * 100).toFixed(1) : 0;
                                    return ' ' + c.label + ': ' + Number(c.raw).toLocaleString() + ' (' + pct + '%)';
                                }
                            }
                        }
                    }
                }
            });
        } catch (err) {
            console.error('safeRenderDonutChart error:', err);
            renderSvgDonutFallback(canvasEl, labels, values);
        }
    });
}

function renderSvgDualAxisFallback(canvasEl, trends) {
    if (!canvasEl || !canvasEl.parentElement) return;
    const maxOrders = Math.max(...trends.map(t => t.orders || 1));
    const parent = canvasEl.parentElement;
    parent.innerHTML = `
        <div style="display: flex; align-items: flex-end; justify-content: space-between; height: 100%; gap: 6px; padding: 10px 5px;">
            ${trends.map(t => {
                const heightPct = Math.round(((t.orders || 0) / maxOrders) * 100);
                return `
                    <div style="flex: 1; display: flex; flex-direction: column; align-items: center; height: 100%; justify-content: flex-end;" title="${t.month}: ${t.orders} orders, ₹${(t.sales||0).toLocaleString()}">
                        <div style="width: 100%; height: ${Math.max(6, heightPct)}%; background: linear-gradient(180deg, #3182CE 0%, #12345A 100%); border-radius: 3px;"></div>
                        <span style="font-size: 8px; color: #64748B; margin-top: 4px; white-space: nowrap;">${(t.month || '').slice(-2)}</span>
                    </div>
                `;
            }).join('')}
        </div>
    `;
}

function renderSvgDonutFallback(canvasEl, labels, values) {
    if (!canvasEl || !canvasEl.parentElement) return;
    const colors = ['#12345A', '#3182CE', '#5BA4E5', '#B91C1C', '#B45309'];
    const total = values.reduce((a, b) => a + Number(b), 0);
    const parent = canvasEl.parentElement;
    parent.innerHTML = `
        <div style="display: flex; flex-direction: column; justify-content: center; height: 100%; gap: 8px; padding: 10px;">
            ${labels.map((l, i) => {
                const val = Number(values[i] || 0);
                const pct = total > 0 ? ((val / total) * 100).toFixed(1) : 0;
                return `
                    <div>
                        <div class="flex-between" style="font-size: 0.78rem; margin-bottom: 2px;">
                            <span style="color: #172B45;">${l}</span>
                            <b>${val.toLocaleString()} (${pct}%)</b>
                        </div>
                        <div style="width: 100%; height: 6px; background: #DCE7F1; border-radius: 3px; overflow: hidden;">
                            <div style="width: ${pct}%; height: 100%; background: ${colors[i % colors.length]}; border-radius: 3px;"></div>
                        </div>
                    </div>
                `;
            }).join('')}
        </div>
    `;
}

async function launchVisualAnalysisDirect() {
    if (!currentUser) {
        await doLogin('customer@demo.local', 'Customer@123');
    }
    navigate('graphical_analysis');
}

async function initLandingCharts() {
    try {
        let data = window.lastVisualData;
        if (!data) {
            try {
                data = await api('/api/analytics/filtered');
                window.lastVisualData = data;
            } catch (e) {
                console.warn('Landing data fetch fallback:', e);
            }
        }
        
        const trends = data && data.monthly_trends && data.monthly_trends.length ? data.monthly_trends : [
            { month: '2017-03', orders: 5347, sales: 1048000 },
            { month: '2017-04', orders: 5212, sales: 1038000 },
            { month: '2017-05', orders: 5317, sales: 1105000 },
            { month: '2017-06', orders: 4951, sales: 1032000 },
            { month: '2017-07', orders: 5318, sales: 1104000 },
            { month: '2017-08', orders: 5305, sales: 1109000 },
            { month: '2017-09', orders: 5189, sales: 1143000 },
            { month: '2017-10', orders: 2255, sales: 1073000 },
            { month: '2017-11', orders: 2055, sales: 626000 },
            { month: '2017-12', orders: 2124, sales: 503000 },
            { month: '2018-01', orders: 2123, sales: 331000 }
        ];
        
        const c1 = $('#landing-chart-orders');
        if (c1) safeRenderDualAxisChart(c1, trends);
        
        const sc = (data && data.delivery_status_breakdown) || {};
        const labels = Object.keys(sc).length ? Object.keys(sc) : ['Complete', 'Advance shipping', 'Shipping on time', 'Late delivery', 'Pending'];
        const values = Object.keys(sc).length ? Object.values(sc).map(v => typeof v === 'object' ? v.count : v) : [59491, 41592, 32196, 98977, 20227];
        
        const c2 = $('#landing-chart-delivery');
        if (c2) safeRenderDonutChart(c2, labels, values);
    } catch (err) {
        console.error('initLandingCharts error:', err);
    }
}

// =========================================================
// 1. LANDING & LOGIN PAGE (EXECUTIVE ENTERPRISE PORTAL)
// =========================================================

function renderLanding() {
    $('#app').innerHTML = `
        <div style="min-height: 100vh; display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 3rem 1.5rem;">
            <div style="max-width: 1100px; width: 100%;">
                <!-- Hero Header -->
                <div style="text-align: center; margin-bottom: 2rem; background: linear-gradient(135deg, #EAF4FC 0%, #D6EAF8 50%, #F5F9FD 100%); border: 1px solid #DCE7F1; border-radius: var(--radius-xl); padding: 2.25rem 2rem; box-shadow: var(--shadow-sm);">
                    <div class="inline-flex items-center gap-2 mb-3" style="display: inline-flex; align-items: center; background: #FFFFFF; border: 1px solid #D6EAF8; padding: 0.35rem 1rem; border-radius: 9999px; box-shadow: 0 2px 10px rgba(49, 130, 206, 0.14);">
                        <span class="live-pulse-dot"></span>
                        <span style="font-size: 0.78rem; font-weight: 800; color: #12345A; letter-spacing: 0.06em; text-transform: uppercase;">AUTONOMOUS MULTI-AGENT SUPPLY CHAIN INTELLIGENCE</span>
                    </div>
                    <h1 style="font-size: 2.9rem; font-weight: 800; letter-spacing: -0.03em; margin-bottom: 0.85rem; line-height: 1.15; color: #0B2545;">
                        Industrial Risk Prediction & <span class="gradient-text" style="background: linear-gradient(135deg, #3182CE 0%, #5BA4E5 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">Intelligent Deal Negotiation</span>
                    </h1>
                    <p class="muted" style="font-size: 1.12rem; max-width: 760px; margin: 0 auto; line-height: 1.6; color: #64748B;">
                        Trained on 180,519 DataCo industrial orders. 7 autonomous AI agents score supply chain delivery risk, benchmark 100 verified suppliers, and execute risk-aware two-sided deal negotiations.
                    </p>
                </div>

                <!-- Live Platform Telemetry Metric Strip -->
                <div class="hero-telemetry-strip">
                    <div class="hero-telemetry-badge">
                        <span class="dot"></span>
                        <span><b>180,519</b> Historical Orders Analyzed</span>
                    </div>
                    <div class="hero-telemetry-badge">
                        <span class="dot" style="background: #157347;"></span>
                        <span><b>100</b> Verified Active Suppliers</span>
                    </div>
                    <div class="hero-telemetry-badge">
                        <span class="dot" style="background: #3182CE;"></span>
                        <span><b>7</b> Autonomous Specialized AI Agents</span>
                    </div>
                    <div class="hero-telemetry-badge">
                        <span class="dot" style="background: #12345A;"></span>
                        <span><b>&lt;5ms</b> Real-Time ML Inference</span>
                    </div>
                </div>

                <div class="grid grid-cols-2" style="gap: 2rem; align-items: stretch;">
                    <!-- Manual Sign In Card -->
                    <div class="card card-glow" style="padding: 2.2rem; display: flex; flex-direction: column; justify-content: space-between;">
                        <div>
                            <div class="flex-between mb-3">
                                <div>
                                    <h2 style="margin: 0; font-size: 1.4rem; font-weight: 800;">Sign In</h2>
                                    <p class="muted" style="font-size: 0.85rem; margin-top: 0.2rem;">Access the multi-agent control deck.</p>
                                </div>
                                <span class="pill pill-sm info">Live Instance</span>
                            </div>
                            
                            <div class="form-group" style="margin-top: 1.25rem;">
                                <label>Work Email Address</label>
                                <input id="login-email" type="email" value="customer@demo.local" placeholder="user@demo.local">
                            </div>
                            <div class="form-group">
                                <label>Password</label>
                                <input id="login-password" type="password" value="Customer@123" placeholder="••••••••">
                            </div>
                        </div>

                        <div style="margin-top: 1.5rem;">
                            <button class="w-full" style="padding: 0.95rem; font-size: 1rem;" onclick="doLogin($('#login-email').value, $('#login-password').value)">
                                🚀 Launch Mission Control →
                            </button>
                            <div id="login-error" class="muted" style="color: var(--danger); margin-top: 0.85rem; font-size: 0.85rem; text-align: center;"></div>
                        </div>
                    </div>

                    <!-- Quick 1-Click Demo Profiles Card -->
                    <div class="card" style="padding: 2.2rem; display: flex; flex-direction: column; justify-content: space-between;">
                        <div>
                            <div class="flex-between mb-2">
                                <div>
                                    <h3 style="margin: 0; font-size: 1.2rem; font-weight: 800;">1-Click Quick Demo Profiles</h3>
                                    <p class="muted" style="font-size: 0.82rem; margin-top: 0.2rem;">Select any pre-configured identity to inspect role capabilities:</p>
                                </div>
                                <span class="pill pill-sm success">Instant Access</span>
                            </div>
                            
                            <div class="quick-login-grid" style="grid-template-columns: 1fr 1fr; gap: 0.85rem; margin-top: 1rem;">
                                <div class="quick-login-btn" onclick="quickLogin('customer@demo.local', 'Customer@123')">
                                    <span class="role-tag" style="background: #EAF4FC; color: #12345A;">BUYER</span>
                                    <span class="account-name">🛒 Apex Buyer</span>
                                    <span class="account-email">customer@demo.local</span>
                                </div>
                                <div class="quick-login-btn" onclick="quickLogin('supplier1@demo.local', 'Supplier@123')">
                                    <span class="role-tag" style="background: rgba(21, 115, 71, 0.14); color: #157347;">SUPPLIER #1</span>
                                    <span class="account-name">🏭 Supplier Alpha</span>
                                    <span class="account-email">Pune · 96% Rel · 7d</span>
                                </div>
                                <div class="quick-login-btn" onclick="quickLogin('supplier67@demo.local', 'Supplier@123')" style="border-color: #5BA4E5; background: #EAF4FC;">
                                    <span class="role-tag" style="background: #D6EAF8; color: #0B2545;">SUPPLIER #67</span>
                                    <span class="account-name">🚀 Larsen Micro-Engines</span>
                                    <span class="account-email">Hazira · 98% Rel · 4.8d</span>
                                </div>
                                <div class="quick-login-btn" onclick="quickLogin('admin@demo.local', 'Admin@123')">
                                    <span class="role-tag" style="background: #12345A; color: #FFFFFF;">ADMIN</span>
                                    <span class="account-name">🛡️ System Admin</span>
                                    <span class="account-email">admin@demo.local</span>
                                </div>
                            </div>
                        </div>

                        <div style="margin-top: 1.25rem; padding-top: 0.9rem; border-top: 1px solid var(--border); font-size: 0.78rem; line-height: 1.5;" class="muted">
                            <b>Active Multi-Agent Swarm:</b> Orchestrator · Risk Agent · Supplier Agent · Decision Agent · Demand Forecasting Agent · Inventory Agent · Negotiation Agent.
                        </div>
                    </div>
                </div>
            </div>
        </div>
    `;
}

function quickLogin(email, password) {
    $('#login-email').value = email;
    $('#login-password').value = password;
    doLogin(email, password);
}

// =========================================================
// 2. CUSTOMER DASHBOARD
// =========================================================

async function renderCustomerDashboard() {
    const summary = await api('/api/dashboard/summary');
    const recentRequests = await api('/api/requests');

    $('#main-content').innerHTML = `
        <div class="flex-between mb-4">
            <div>
                <h1>Procurement Dashboard</h1>
                <p class="muted">AI-assisted demand evaluation, ML risk scoring, and real supplier negotiation.</p>
            </div>
            <button onclick="navigate('new_procurement')">➕ Create Procurement Request</button>
        </div>

        <div class="grid grid-cols-4 mb-4">
            <div class="card stat-card info">
                <div class="stat-icon">📑</div>
                <div class="stat-content">
                    <span class="stat-label">Total Requests</span>
                    <span class="stat-value">${summary.total || 0}</span>
                </div>
            </div>
            <div class="card stat-card warning">
                <div class="stat-icon">💬</div>
                <div class="stat-content">
                    <span class="stat-label">Negotiating</span>
                    <span class="stat-value">${summary.negotiating || 0}</span>
                </div>
            </div>
            <div class="card stat-card success">
                <div class="stat-icon">✅</div>
                <div class="stat-content">
                    <span class="stat-label">Agreed Deals</span>
                    <span class="stat-value">${summary.accepted || 0}</span>
                </div>
            </div>
            <div class="card stat-card">
                <div class="stat-icon">📦</div>
                <div class="stat-content">
                    <span class="stat-label">Confirmed Orders</span>
                    <span class="stat-value">${summary.orders_count || 0}</span>
                </div>
            </div>
        </div>

        <!-- Executive Visual Analytics Ribbon -->
        <div class="card card-glow mb-4" style="padding: 1.75rem;">
            <div class="flex-between mb-3" style="flex-wrap: wrap; gap: 0.75rem;">
                <div>
                    <div class="inline-flex items-center gap-2 mb-1" style="display: inline-flex; align-items: center; background: #EAF4FC; border: 1px solid #D6EAF8; padding: 0.2rem 0.75rem; border-radius: 9999px;">
                        <span class="live-pulse-dot"></span>
                        <span style="font-size: 0.72rem; font-weight: 800; color: #12345A; letter-spacing: 0.05em; text-transform: uppercase;">EXECUTIVE ANALYTICS OVERVIEW</span>
                    </div>
                    <h3 style="margin: 0; font-size: 1.25rem; font-weight: 800;">Procurement & Fulfillment Trajectory Graphs</h3>
                    <p class="muted" style="font-size: 0.82rem; margin-top: 0.2rem;">Live supply chain telemetry across orders, delivery punctuality, and partner performance.</p>
                </div>
                <button class="btn-sm" onclick="navigate('graphical_analysis')" style="background: linear-gradient(135deg, #12345A 0%, #3182CE 100%); color: #FFFFFF; border: 1px solid #0B2545; font-weight: 700; padding: 0.6rem 1.2rem; box-shadow: 0 3px 12px rgba(18, 52, 90, 0.25); cursor: pointer;">
                    📈 Open Full Studio (100 Suppliers & Filters) →
                </button>
            </div>

            <div class="grid grid-cols-2" style="gap: 1.5rem; margin-top: 1rem;">
                <div style="background: #F5F9FD; border: 1px solid var(--border); border-radius: var(--radius-md); padding: 1.25rem;">
                    <div class="flex-between mb-2">
                        <span style="font-size: 0.9rem; font-weight: 700;">📊 Demand Volume & Gross Sales (₹)</span>
                        <span class="pill pill-sm info">Dual-Axis</span>
                    </div>
                    <div style="height: 230px; position: relative;">
                        <canvas id="cust-chart-orders"></canvas>
                    </div>
                </div>

                <div style="background: #F5F9FD; border: 1px solid var(--border); border-radius: var(--radius-md); padding: 1.25rem;">
                    <div class="flex-between mb-2">
                        <span style="font-size: 0.9rem; font-weight: 700;">🎯 Delivery Fulfillment & Risk Breakdown</span>
                        <span class="pill pill-sm success">Punctuality</span>
                    </div>
                    <div style="height: 230px; position: relative;">
                        <canvas id="cust-chart-delivery"></canvas>
                    </div>
                </div>
            </div>
        </div>

        <div class="card">
            <div class="flex-between mb-4">
                <h3>Recent Procurement & Negotiation Requests</h3>
                <button class="secondary btn-sm" onclick="navigate('requests')">View All</button>
            </div>
            <div class="table-wrapper">
                <table class="data-table">
                    <thead>
                        <tr>
                            <th>Req ID</th>
                            <th>Product</th>
                            <th>Quantity</th>
                            <th>Supplier</th>
                            <th>Delivery Risk</th>
                            <th>Combined Risk</th>
                            <th>Status</th>
                            <th>Action</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${recentRequests.length === 0 ? `
                            <tr><td colspan="8" style="text-align:center; padding: 2rem;" class="muted">No procurement requests created yet. Click "Create Procurement Request" to start.</td></tr>
                        ` : recentRequests.slice(0, 5).map(r => `
                            <tr>
                                <td><b>#${r.request_id}</b></td>
                                <td>${esc(r.product_name)}</td>
                                <td>${r.quantity} units</td>
                                <td>${esc(r.supplier_name || 'AI Candidate')}</td>
                                <td><span class="pill pill-sm ${r.delivery_risk >= 0.6 ? 'bad' : r.delivery_risk >= 0.3 ? 'mid' : 'good'}">${(Number(r.delivery_risk || 0) * 100).toFixed(1)}%</span></td>
                                <td><b>${r.combined_risk ? (Number(r.combined_risk) * 100).toFixed(1) + '%' : '—'}</b></td>
                                <td><span class="pill pill-sm pill-${r.status}">${r.status}</span></td>
                                <td><button class="secondary btn-sm" onclick="navigate('negotiation', ${r.request_id})">Open Deal</button></td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        </div>
    `;

    setTimeout(() => {
        initCustomerDashboardCharts();
    }, 60);
}

async function initCustomerDashboardCharts() {
    try {
        let data = window.lastVisualData;
        if (!data) {
            try {
                data = await api('/api/analytics/filtered');
                window.lastVisualData = data;
            } catch (e) {
                console.warn('Customer charts data fetch fallback:', e);
            }
        }
        
        const trends = data && data.monthly_trends && data.monthly_trends.length ? data.monthly_trends : [
            { month: '2017-03', orders: 5347, sales: 1048000 },
            { month: '2017-04', orders: 5212, sales: 1038000 },
            { month: '2017-05', orders: 5317, sales: 1105000 },
            { month: '2017-06', orders: 4951, sales: 1032000 },
            { month: '2017-07', orders: 5318, sales: 1104000 },
            { month: '2017-08', orders: 5305, sales: 1109000 },
            { month: '2017-09', orders: 5189, sales: 1143000 },
            { month: '2017-10', orders: 2255, sales: 1073000 },
            { month: '2017-11', orders: 2055, sales: 626000 },
            { month: '2017-12', orders: 2124, sales: 503000 },
            { month: '2018-01', orders: 2123, sales: 331000 }
        ];
        
        const c1 = $('#cust-chart-orders');
        if (c1) safeRenderDualAxisChart(c1, trends);
        
        const sc = (data && data.delivery_status_breakdown) || {};
        const labels = Object.keys(sc).length ? Object.keys(sc) : ['Complete', 'Advance shipping', 'Shipping on time', 'Late delivery', 'Pending'];
        const values = Object.keys(sc).length ? Object.values(sc).map(v => typeof v === 'object' ? v.count : v) : [59491, 41592, 32196, 98977, 20227];
        
        const c2 = $('#cust-chart-delivery');
        if (c2) safeRenderDonutChart(c2, labels, values);
    } catch (err) {
        console.error('initCustomerDashboardCharts error:', err);
    }
}

// =========================================================
// 3. CREATE PROCUREMENT REQUEST & AI RISK ANALYSIS
// =========================================================

function renderNewProcurement(preset = null) {
    const selectedPid = preset?.product_id || (productsCache[0]?.product_id || 1);
    const initialQty = preset?.quantity || 100;
    const initialDelivery = preset?.required_delivery_days || 6;
    const initialSupplierId = preset?.recommended_supplier_id || '';

    const productOptions = productsCache.map(p => `
        <option value="${p.product_id}" ${p.product_id === selectedPid ? 'selected' : ''}>
            ${esc(p.product_name)} — ₹${Number(p.unit_cost).toFixed(2)} (Stock: ${p.available_quantity})
        </option>
    `).join('');

    const supplierOptions = suppliersCache.map(s => `
        <option value="${s.supplier_id}" ${s.supplier_id === initialSupplierId ? 'selected' : ''}>
            ${esc(s.supplier_name)} (${s.location}) — Lead: ${s.average_lead_time}d · Risk: ${(Number(s.risk_score)*100).toFixed(0)}%
        </option>
    `).join('');

    $('#main-content').innerHTML = `
        <div class="mb-4">
            <button class="secondary btn-sm mb-4" onclick="navigate('dashboard')">← Back to Dashboard</button>
            <h1>Create Procurement Request</h1>
            <p class="muted">Configure product specifications and trigger the full AI multi-agent risk assessment pipeline.</p>
        </div>

        <div class="grid grid-cols-2">
            <div class="card">
                <h3 class="mb-4">1. Order Parameters</h3>
                <div class="form-group">
                    <label>Select Product</label>
                    <select id="proc-product" onchange="onProductSelectChange()">
                        ${productOptions}
                    </select>
                </div>
                <div class="form-grid">
                    <div class="form-group">
                        <label>Order Quantity</label>
                        <input id="proc-qty" type="number" min="1" value="${initialQty}">
                    </div>
                    <div class="form-group">
                        <label>Required Delivery Days</label>
                        <input id="proc-delivery" type="number" min="1" value="${initialDelivery}">
                    </div>
                </div>
                <div class="form-group">
                    <label>Preferred Supplier (Optional)</label>
                    <select id="proc-supplier">
                        <option value="">Auto-Assign Best Supplier (AI Decision Agent)</option>
                        ${supplierOptions}
                    </select>
                </div>

                <div id="product-inv-preview" class="card" style="background: var(--bg-base); padding: 1rem; margin-bottom: 1.25rem;">
                    <div class="flex-between">
                        <span class="muted">Warehouse Inventory Status:</span>
                        <span id="inv-status-pill" class="pill pill-sm good">Checking...</span>
                    </div>
                    <div style="margin-top: 0.5rem; font-size: 0.85rem;">
                        Available Stock: <b id="inv-avail-qty">—</b> units · Safety Stock: <b id="inv-safety-qty">—</b> units
                    </div>
                </div>

                <button class="w-full" onclick="runAiOrderAnalysis()">
                    ⚡ Run Multi-Agent AI Analysis
                </button>
            </div>

            <div id="ai-analysis-container">
                <div class="card" style="height: 100%; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; padding: 3rem;">
                    <div style="font-size: 3rem; margin-bottom: 1rem;">🤖</div>
                    <h3>Multi-Agent Intelligence Ready</h3>
                    <p class="muted" style="max-width: 320px;">
                        Configure your order on the left and click <b>Run Multi-Agent AI Analysis</b> to trigger Risk Agent, Supplier Agent, Demand Agent & Decision Agent.
                    </p>
                </div>
            </div>
        </div>

        <div id="supplier-comparison-container" class="mt-6"></div>
    `;

    onProductSelectChange();
    if (preset) {
        showToast('Loaded scenario simulation preset into procurement form', 'info');
        runAiOrderAnalysis();
    }
}

async function onProductSelectChange() {
    const pid = +$('#proc-product').value;
    const inv = await api(`/api/products/${pid}/inventory`).catch(() => null);
    if (inv) {
        $('#inv-avail-qty').textContent = inv.available_quantity;
        $('#inv-safety-qty').textContent = inv.safety_stock;
        const pill = $('#inv-status-pill');
        pill.className = `pill pill-sm ${inv.status === 'HEALTHY' || inv.status === 'ADEQUATE' ? 'good' : 'bad'}`;
        pill.textContent = inv.status;
    }
}

async function runAiOrderAnalysis() {
    const container = $('#ai-analysis-container');
    container.innerHTML = `
        <div class="card" style="height: 100%; display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 3rem;">
            <div style="font-size: 2.5rem; margin-bottom: 1rem;" class="animate-spin">⚙️</div>
            <h3>Evaluating Multi-Agent Pipeline…</h3>
            <p class="muted">Predicting DataCo delivery risk, scoring supplier performance, and running demand regression…</p>
        </div>
    `;

    try {
        const body = {
            product_id: +$('#proc-product').value,
            quantity: +$('#proc-qty').value,
            required_delivery_days: +$('#proc-delivery').value
        };

        const result = await api('/api/orders/analyze', { method: 'POST', body });
        lastAnalysisResult = result;
        renderAiAnalysisResults(result);
    } catch (e) {
        container.innerHTML = `<div class="card danger-card"><p>${esc(e.message)}</p></div>`;
    }
}

function renderAiAnalysisResults(a) {
    const delRiskPct = (Number(a.delivery_risk_probability || 0) * 100).toFixed(1);
    const combRiskPct = a.combined_risk ? (Number(a.combined_risk) * 100).toFixed(1) : '—';
    const supRiskPct = a.selected_supplier ? (Number(a.selected_supplier.supplier_risk_score || 0) * 100).toFixed(1) : '—';

    $('#ai-analysis-container').innerHTML = `
        <div class="card card-glow">
            <div class="flex-between mb-4">
                <h3>AI Multi-Agent Assessment</h3>
                <span class="pill pill-${a.decision}">${a.decision}</span>
            </div>

            <div class="grid grid-cols-3 mb-4">
                <div class="card risk-card" style="background: var(--bg-base); padding: 1rem;">
                    <span class="risk-title">Delivery Risk</span>
                    <div class="risk-circle ${a.delivery_risk_level?.toLowerCase() || 'medium'}">
                        <span class="risk-percent">${delRiskPct}%</span>
                    </div>
                    <span class="pill pill-sm ${a.delivery_risk_level === 'HIGH' ? 'bad' : a.delivery_risk_level === 'LOW' ? 'good' : 'mid'}">${a.delivery_risk_level}</span>
                </div>

                <div class="card risk-card" style="background: var(--bg-base); padding: 1rem;">
                    <span class="risk-title">Supplier Risk</span>
                    <div class="risk-circle ${Number(supRiskPct) >= 30 ? 'medium' : 'low'}">
                        <span class="risk-percent">${supRiskPct}%</span>
                    </div>
                    <span class="pill pill-sm ${Number(supRiskPct) >= 30 ? 'mid' : 'good'}">${a.selected_supplier?.supplier_name || 'Auto'}</span>
                </div>

                <div class="card risk-card" style="background: var(--bg-base); padding: 1rem;">
                    <span class="risk-title">Combined Risk</span>
                    <div class="risk-circle ${Number(combRiskPct) >= 50 ? 'high' : Number(combRiskPct) >= 30 ? 'medium' : 'low'}">
                        <span class="risk-percent">${combRiskPct}%</span>
                    </div>
                    <span class="pill pill-sm">${a.decision}</span>
                </div>
            </div>

            <!-- Demand Forecasting & Inventory Insights -->
            <div class="grid grid-cols-2 mb-4">
                <div class="card" style="background: var(--bg-base); padding: 1rem;">
                    <div class="muted dim" style="font-weight:700; text-transform:uppercase;">Demand Forecast (ML)</div>
                    <div style="font-size: 1.2rem; font-weight: 700; margin: 0.3rem 0;">
                        ${a.demand_forecast?.predicted_daily_demand || '—'} units/day
                    </div>
                    <div class="dim">Projected 30d Demand: <b>${a.demand_forecast?.predicted_monthly_demand || '—'} units</b></div>
                    <span class="pill pill-sm info mt-4">${a.demand_forecast?.demand_volatility || 'STABLE'} VOLATILITY</span>
                </div>

                <div class="card" style="background: var(--bg-base); padding: 1rem;">
                    <div class="muted dim" style="font-weight:700; text-transform:uppercase;">Inventory Feasibility</div>
                    <div style="font-size: 1.2rem; font-weight: 700; margin: 0.3rem 0;">
                        ${a.inventory_status?.can_fulfill_from_stock ? '✅ Available' : '⚠️ Shortfall: ' + (a.inventory_status?.shortfall || 0)}
                    </div>
                    <div class="dim">Reorder Advice: <b>${a.inventory_status?.recommended_reorder_quantity || 0} units</b></div>
                    <span class="pill pill-sm ${a.inventory_status?.stockout_risk === 'HIGH' ? 'bad' : 'good'} mt-4">
                        ${a.inventory_status?.stockout_risk || 'LOW'} STOCKOUT RISK
                    </span>
                </div>
            </div>

            <div class="form-group">
                <label>Opening Offer Price (₹ per unit)</label>
                <input id="initial-offer-price" type="number" step="0.01" value="${productsCache.find(p => p.product_id === a.product_id)?.unit_cost || 1200}">
            </div>

            <button class="w-full success" onclick="submitProcurementRequest()">
                🚀 Launch Negotiation & Send Opening Offer
            </button>
        </div>
    `;

    renderSupplierComparisonTable(a.supplier_assessments, a.top_recommended_suppliers);
}

function renderSupplierComparisonTable(suppliers, topRecs = []) {
    if (!suppliers || suppliers.length === 0) return;

    let recsHtml = '';
    if (topRecs && topRecs.length > 0) {
        recsHtml = `
            <div class="ai-recommendations-banner mb-4">
                <div class="flex-between mb-3">
                    <div>
                        <h3 style="color: #12345A; display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.25rem;">
                            <span>🤖</span> AI Top Supplier Recommendations for this Order
                        </h3>
                        <p class="muted" style="font-size: 0.85rem;">
                            Ranked by multi-criteria AI Fit Score: Reliability (30%), Lead Time (25%), Risk (25%), Capacity (10%), Quality (10%).
                        </p>
                    </div>
                    <span class="pill pill-sm info">Top ${topRecs.length} AI Matches</span>
                </div>

                <div class="grid grid-cols-3" style="gap: 1rem;">
                    ${topRecs.map((rec, idx) => `
                        <div class="card" style="background: #FFFFFF; border: 1px solid ${idx === 0 ? '#3182CE' : '#DCE7F1'}; padding: 1.15rem; display: flex; flex-direction: column; justify-content: space-between;">
                            <div>
                                <div class="flex-between mb-2">
                                    <span class="recommendation-badge ${idx === 0 ? 'badge-top-fit' : ''}">
                                        ${esc(rec.recommendation_badge || 'Recommended Match')}
                                    </span>
                                    <b style="font-size: 1.15rem; color: #157347;">${rec.ai_fit_score}<span style="font-size: 0.75rem; color: var(--text-muted);">/100</span></b>
                                </div>
                                <div style="font-weight: 700; font-size: 1.05rem; margin-bottom: 0.25rem;">
                                    ${esc(rec.supplier_name)}
                                </div>
                                <div class="muted dim" style="font-size: 0.82rem; margin-bottom: 0.65rem;">
                                    📍 ${esc(rec.location)} · 📦 ${Number(rec.capacity).toLocaleString()} units cap
                                </div>

                                <div class="fit-meter-container mb-3">
                                    <div class="fit-meter-bar" style="width: ${rec.ai_fit_score}%;"></div>
                                </div>

                                <div class="grid grid-cols-3" style="gap: 0.4rem; font-size: 0.78rem; text-align: center; margin-bottom: 0.75rem;">
                                    <div style="background: #EAF4FC; padding: 0.35rem; border-radius: 4px;">
                                        <span class="dim">Reliability</span><br><b>${rec.reliability_score}%</b>
                                    </div>
                                    <div style="background: #EAF4FC; padding: 0.35rem; border-radius: 4px;">
                                        <span class="dim">Lead Time</span><br><b>${rec.average_lead_time}d</b>
                                    </div>
                                    <div style="background: #EAF4FC; padding: 0.35rem; border-radius: 4px;">
                                        <span class="dim">Risk</span><br><b>${(Number(rec.supplier_risk_score)*100).toFixed(0)}%</b>
                                    </div>
                                </div>

                                <p style="font-size: 0.82rem; color: #64748B; line-height: 1.45; margin-bottom: 0.85rem;">
                                    ${esc(rec.ai_rationale)}
                                </p>
                            </div>

                            <button class="${idx === 0 ? 'w-full' : 'secondary w-full btn-sm'}" onclick="selectSupplierForProcurement(${rec.supplier_id}, '${esc(rec.supplier_name)}')">
                                ${idx === 0 ? '🏆 Select Best Match' : 'Select Supplier'}
                            </button>
                        </div>
                    `).join('')}
                </div>
            </div>
        `;
    }

    $('#supplier-comparison-container').innerHTML = `
        ${recsHtml}
        <div class="card">
            <h3 class="mb-4">Supplier Multi-Criteria Evaluation (${suppliers.length} Suppliers)</h3>
            <div class="table-wrapper">
                <table class="data-table">
                    <thead>
                        <tr>
                            <th>Supplier</th>
                            <th>Reliability</th>
                            <th>Avg Lead Time</th>
                            <th>Capacity</th>
                            <th>Order Risk</th>
                            <th>Feasibility</th>
                            <th>Action</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${suppliers.map(s => `
                            <tr>
                                <td><b>${esc(s.supplier_name)}</b></td>
                                <td>${s.reliability_score}%</td>
                                <td>${s.average_lead_time} days</td>
                                <td>${Number(s.capacity).toLocaleString()} units</td>
                                <td><span class="pill pill-sm ${Number(s.supplier_risk_score) >= 0.3 ? 'bad' : 'good'}">${(Number(s.supplier_risk_score)*100).toFixed(1)}%</span></td>
                                <td>${s.feasible ? '<span class="pill pill-sm good">FEASIBLE</span>' : '<span class="pill pill-sm bad">CONSTRAINED</span>'}</td>
                                <td>
                                    <button class="secondary btn-sm" onclick="selectSupplierForProcurement(${s.supplier_id}, '${esc(s.supplier_name)}')">
                                        Select & Negotiate
                                    </button>
                                </td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        </div>
    `;
}

function selectSupplierForProcurement(supplierId, name) {
    if ($('#proc-supplier')) {
        $('#proc-supplier').value = supplierId;
    }
    showToast(`Selected ${name} as preferred supplier`, 'success');
    window.scrollTo({ top: 0, behavior: 'smooth' });
}

async function submitProcurementRequest() {
    try {
        const body = {
            product_id: +$('#proc-product').value,
            quantity: +$('#proc-qty').value,
            required_delivery_days: +$('#proc-delivery').value,
            supplier_id: $('#proc-supplier').value ? +$('#proc-supplier').value : null,
            initial_offer_price: +$('#initial-offer-price').value
        };

        const res = await api('/api/procurement-requests', { method: 'POST', body });
        showToast('Procurement request launched! Opening negotiation session…', 'success');
        navigate('negotiation', res.request_id);
    } catch (e) {
        console.error(e);
    }
}

// =========================================================
// 4. REQUESTS LIST
// =========================================================

async function renderRequestsList() {
    const requests = await api('/api/requests');

    $('#main-content').innerHTML = `
        <div class="flex-between mb-4">
            <div>
                <h1>Procurement & Negotiation Requests</h1>
                <p class="muted">Active and finalized bargaining records backed by MySQL database.</p>
            </div>
            ${currentUser.role === 'CUSTOMER' ? '<button onclick="navigate(\'new_procurement\')">➕ New Request</button>' : ''}
        </div>

        <div class="card">
            <div class="table-wrapper">
                <table class="data-table">
                    <thead>
                        <tr>
                            <th>Req ID</th>
                            <th>Product</th>
                            <th>Quantity</th>
                            <th>${currentUser.role === 'SUPPLIER' ? 'Customer' : 'Supplier'}</th>
                            <th>Target Days</th>
                            <th>Last Action</th>
                            <th>Turn</th>
                            <th>Status</th>
                            <th></th>
                        </tr>
                    </thead>
                    <tbody>
                        ${requests.length === 0 ? `
                            <tr><td colspan="9" style="text-align: center; padding: 2.5rem;" class="muted">No requests found.</td></tr>
                        ` : requests.map(r => {
                            const isMyTurn = (r.status === 'NEGOTIATING' || r.status === 'OPEN') && (
                                (currentUser.role === 'CUSTOMER' && r.last_sender_role === 'SUPPLIER') ||
                                (currentUser.role === 'SUPPLIER' && r.last_sender_role === 'CUSTOMER')
                            );
                            return `
                                <tr>
                                    <td><b>#${r.request_id}</b></td>
                                    <td>${esc(r.product_name)}</td>
                                    <td>${r.quantity}</td>
                                    <td>${esc(currentUser.role === 'SUPPLIER' ? r.customer_name : r.supplier_name || 'AI')}</td>
                                    <td>${r.required_delivery_days}d</td>
                                    <td>${r.last_action || 'OFFER'}</td>
                                    <td>
                                        ${r.status === 'ACCEPTED' ? '<span class="pill pill-sm good">AGREED</span>' :
                                          r.status === 'REJECTED' ? '<span class="pill pill-sm bad">CLOSED</span>' :
                                          isMyTurn ? '<span class="pill pill-sm good" style="animation: pulse 1.5s infinite;">YOUR TURN</span>' :
                                          '<span class="pill pill-sm mid">WAITING</span>'}
                                    </td>
                                    <td><span class="pill pill-sm pill-${r.status}">${r.status}</span></td>
                                    <td><button class="secondary btn-sm" onclick="navigate('negotiation', ${r.request_id})">Open Negotiation</button></td>
                                </tr>
                            `;
                        }).join('')}
                    </tbody>
                </table>
            </div>
        </div>
    `;
}

// =========================================================
// 5. LIVE TWO-SIDED NEGOTIATION PAGE
// =========================================================

async function renderNegotiationPage(requestId) {
    const data = await api(`/api/requests/${requestId}`);
    currentRequestData = data;
    const r = data.request;
    const offers = data.offers;
    const lastOffer = data.latest_offer;
    const isMyTurn = data.is_my_turn;
    const canAct = isMyTurn && (r.status === 'OPEN' || r.status === 'NEGOTIATING');

    $('#main-content').innerHTML = `
        <div class="flex-between mb-4">
            <div>
                <button class="secondary btn-sm mb-4" onclick="navigate('requests')">← Back to Requests</button>
                <h1>Negotiation Session #${r.request_id}</h1>
                <p class="muted">
                    Product: <b>${esc(r.product_name)}</b> &nbsp;|&nbsp; 
                    Quantity: <b>${r.quantity} units</b> &nbsp;|&nbsp; 
                    Max Budget: <b>₹${Number(r.maximum_price).toFixed(2)}</b> &nbsp;|&nbsp; 
                    Delivery Target: <b>${r.required_delivery_days} days</b>
                </p>
            </div>
            <div>
                <span class="pill pill-${r.status}" style="font-size: 0.9rem; padding: 0.4rem 1rem;">
                    ${r.status}
                </span>
            </div>
        </div>

        <!-- Turn Banner -->
        <div class="turn-banner ${r.status === 'ACCEPTED' ? 'accepted' : r.status === 'REJECTED' ? 'rejected' : isMyTurn ? 'my-turn' : 'waiting'}">
            <div>
                ${r.status === 'ACCEPTED' ? `🎉 <b>Deal Accepted!</b> An order has been confirmed in the database.` :
                  r.status === 'REJECTED' ? `❌ <b>Negotiation Ended.</b> The proposal was rejected.` :
                  r.status === 'FAILED' ? `⏱️ <b>Negotiation Terminated.</b> Round threshold reached.` :
                  isMyTurn ? `👉 <b>Action Required:</b> It is your turn to accept, reject, or submit a counter-offer.` :
                  `⏳ <b>Waiting:</b> Waiting for response from ${data.next_turn?.toLowerCase()}.`}
            </div>
            <div class="dim">Current Round: <b>${lastOffer ? lastOffer.round_no : 1} / 5</b></div>
        </div>

        <div class="grid grid-cols-2" style="align-items: start;">
            <!-- Left: Real Negotiation Timeline -->
            <div class="card">
                <div class="flex-between mb-4">
                    <h3>Negotiation Timeline</h3>
                    <span class="dim">${offers.length} recorded actions</span>
                </div>

                <div class="timeline-container">
                    ${offers.length === 0 ? `
                        <div class="card" style="text-align: center; padding: 2rem;">No offers recorded yet.</div>
                    ` : offers.map((o, idx) => {
                        const isCustomer = o.sender_role === 'CUSTOMER';
                        const isAccept = o.action === 'ACCEPT';
                        const isReject = o.action === 'REJECT';
                        return `
                            <div class="timeline-step">
                                <div class="step-node ${isAccept ? 'accept' : isReject ? 'reject' : isCustomer ? 'customer' : 'supplier'}">
                                    <div class="step-circle">${idx + 1}</div>
                                    ${idx < offers.length - 1 ? '<div class="step-line"></div>' : ''}
                                </div>
                                <div class="step-card ${isAccept ? 'accept-card' : isReject ? 'reject-card' : isCustomer ? 'customer-card' : 'supplier-card'}">
                                    <div class="step-header">
                                        <div class="step-sender">
                                            <span>${isCustomer ? '🛒' : '🏭'}</span>
                                            <span>${esc(o.sender_name)}</span>
                                            <span class="user-role-badge role-${o.sender_role}">${o.sender_role}</span>
                                        </div>
                                        <span class="dim">${new Date(o.created_at).toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'})}</span>
                                    </div>
                                    
                                    <div style="font-weight: 600; font-size: 1.05rem; margin-bottom: 0.35rem;">
                                        ${o.action === 'OFFER' ? 'Submitted Opening Offer' :
                                          o.action === 'COUNTER' ? 'Submitted Counter-Offer' :
                                          o.action === 'ACCEPT' ? 'Accepted Offer 🎉' : 'Rejected Offer ❌'}
                                    </div>

                                    ${!isReject ? `
                                        <div class="step-badges">
                                            <span class="badge-metric">💰 <b>₹${Number(o.unit_price).toFixed(2)}</b>/unit</span>
                                            <span class="badge-metric">📦 <b>${o.quantity}</b> units</span>
                                            <span class="badge-metric">🚚 <b>${o.delivery_days}</b> days</span>
                                        </div>
                                    ` : ''}

                                    ${o.reason ? `
                                        <div style="margin-top: 0.6rem; font-size: 0.88rem; color: #B91C1C;">
                                            <b>Note:</b> ${esc(o.reason)}
                                        </div>
                                    ` : ''}

                                    ${o.ai_recommendation ? `
                                        <div class="dim" style="margin-top: 0.4rem; color: #3182CE;">
                                            🤖 AI Evaluation: ${esc(o.ai_recommendation)}
                                        </div>
                                    ` : ''}
                                </div>
                            </div>
                        `;
                    }).join('')}
                </div>

                <!-- Action Controls (Only active when it's this user's turn) -->
                ${canAct ? `
                    <div class="card mt-6 card-glow" style="background: var(--bg-surface);">
                        <h3 class="mb-4">Your Action (${currentUser.role})</h3>
                        
                        <div class="form-grid">
                            <div class="form-group">
                                <label>Offer Price (₹/unit)</label>
                                <input id="act-price" type="number" step="0.01" value="${lastOffer ? lastOffer.unit_price : r.unit_cost}">
                            </div>
                            <div class="form-group">
                                <label>Delivery Days</label>
                                <input id="act-delivery" type="number" min="1" value="${lastOffer ? lastOffer.delivery_days : r.required_delivery_days}">
                            </div>
                            <div class="form-group">
                                <label>Quantity</label>
                                <input id="act-qty" type="number" min="1" value="${lastOffer ? lastOffer.quantity : r.quantity}">
                            </div>
                        </div>

                        <div id="reject-reason-container" class="form-group" style="display: none;">
                            <label style="color: var(--danger);">Rejection Reason (Required for rejection)</label>
                            <input id="act-reason" placeholder="e.g. Price too low, insufficient capacity, delivery infeasible...">
                        </div>

                        <div class="flex gap-2 mt-4" style="flex-wrap: wrap;">
                            <button onclick="submitNegotiationAction('COUNTER')">
                                💬 Submit Counter-Offer
                            </button>
                            <button class="success" onclick="submitNegotiationAction('ACCEPT')">
                                ✅ Accept Current Offer
                            </button>
                            <button id="reject-btn" class="danger" onclick="toggleRejectBox()">
                                ❌ Reject
                            </button>
                        </div>
                    </div>
                ` : `
                    <div class="card mt-4" style="background: var(--bg-surface); text-align: center; padding: 1.5rem;">
                        <span class="muted">${r.status === 'ACCEPTED' ? 'Order confirmed and saved.' : r.status === 'REJECTED' ? 'Deal closed.' : 'Action controls locked until the other party responds.'}</span>
                    </div>
                `}
            </div>

            <!-- Right: AI Advisor & Risk Analysis -->
            <div style="display: flex; flex-direction: column; gap: 1.25rem;">
                <div class="card">
                    <h3 class="mb-4">Risk & Supplier Intelligence</h3>
                    <div class="grid grid-cols-3 mb-4">
                        <div class="card risk-card" style="background: var(--bg-base); padding: 0.75rem;">
                            <span class="risk-title">Delivery Risk</span>
                            <div style="font-size: 1.35rem; font-weight: 700; color: ${r.delivery_risk >= 0.6 ? 'var(--danger)' : 'var(--warning)'}; margin: 0.35rem 0;">
                                ${(Number(r.delivery_risk || 0) * 100).toFixed(1)}%
                            </div>
                            <span class="pill pill-sm ${r.delivery_risk >= 0.6 ? 'bad' : 'mid'}">${r.risk_level || 'MEDIUM'}</span>
                        </div>

                        <div class="card risk-card" style="background: var(--bg-base); padding: 0.75rem;">
                            <span class="risk-title">Supplier Risk</span>
                            <div style="font-size: 1.35rem; font-weight: 700; color: var(--info); margin: 0.35rem 0;">
                                ${(Number(r.supplier_risk || 0) * 100).toFixed(1)}%
                            </div>
                            <span class="dim">${esc(r.supplier_name)}</span>
                        </div>

                        <div class="card risk-card" style="background: var(--bg-base); padding: 0.75rem;">
                            <span class="risk-title">Combined Risk</span>
                            <div style="font-size: 1.35rem; font-weight: 700; color: var(--primary-dark); margin: 0.35rem 0;">
                                ${r.combined_risk ? (Number(r.combined_risk) * 100).toFixed(1) + '%' : '—'}
                            </div>
                            <span class="pill pill-sm">${r.decision || 'NEGOTIATE'}</span>
                        </div>
                    </div>

                    <div style="font-size: 0.9rem; line-height: 1.6;" class="muted">
                        <div>🏢 <b>Supplier:</b> ${esc(r.supplier_name)} (${esc(r.location)})</div>
                        <div>📊 <b>Reliability:</b> ${r.reliability_score}% &nbsp;|&nbsp; <b>Lead Time:</b> ${r.average_lead_time} days</div>
                        <div>📦 <b>Supplier Capacity:</b> ${r.capacity} units</div>
                    </div>
                </div>

                <!-- AI Negotiation Advisor (Special guidance for Supplier & Customer) -->
                <div class="ai-advisor-box">
                    <h3 style="margin-bottom: 0.4rem;">Strategic Negotiation Guidance</h3>
                    
                    ${data.ai_guidance ? `
                        <div class="ai-recommendation-chip">
                            🎯 Recommendation: <b>${data.ai_guidance.recommended_action}</b>
                        </div>
                        <p style="font-size: 0.92rem; color: #172B45; margin-bottom: 1rem;">
                            ${esc(data.ai_guidance.explanation)}
                        </p>

                        <div class="card" style="background: #FFFFFF; padding: 1rem; border-color: #D6EAF8;">
                            <div class="flex-between mb-4">
                                <span class="muted dim">AI RECOMMENDED COUNTER</span>
                                <button class="secondary btn-sm" onclick="applyAiSuggestion(${data.ai_guidance.recommended_counter_price}, ${data.ai_guidance.recommended_delivery_days})">
                                    Apply to Form
                                </button>
                            </div>
                            <div class="flex gap-4">
                                <div>
                                    <div class="dim">Price</div>
                                    <b style="font-size: 1.15rem; color: #157347;">₹${Number(data.ai_guidance.recommended_counter_price).toFixed(2)}</b>
                                </div>
                                <div>
                                    <div class="dim">Delivery</div>
                                    <b style="font-size: 1.15rem; color: #3182CE;">${data.ai_guidance.recommended_delivery_days} days</b>
                                </div>
                                <div>
                                    <div class="dim">Supplier Cost Floor</div>
                                    <b style="font-size: 1.15rem; color: #B91C1C;">₹${Number(data.ai_guidance.required_price).toFixed(2)}</b>
                                </div>
                            </div>
                        </div>
                    ` : `
                        <p class="muted" style="font-size: 0.9rem;">
                            Negotiating as <b>${currentUser.role}</b>. Monitor price threshold (Max: ₹${Number(r.maximum_price).toFixed(2)}) and required delivery days (${r.required_delivery_days}d).
                        </p>
                    `}
                </div>
            </div>
        </div>
    `;
}

function toggleRejectBox() {
    const box = $('#reject-reason-container');
    const btn = $('#reject-btn');
    if (box.style.display === 'none') {
        box.style.display = 'block';
        btn.textContent = 'Confirm Rejection';
        $('#act-reason').focus();
    } else {
        submitNegotiationAction('REJECT');
    }
}

function applyAiSuggestion(price, delivery) {
    if ($('#act-price')) $('#act-price').value = price;
    if ($('#act-delivery')) $('#act-delivery').value = delivery;
    showToast('Applied AI recommended counter values', 'info');
}

async function submitNegotiationAction(action) {
    try {
        const reqId = currentRequestData.request.request_id;
        const body = {
            action,
            unit_price: $('#act-price') ? +$('#act-price').value : null,
            delivery_days: $('#act-delivery') ? +$('#act-delivery').value : null,
            quantity: $('#act-qty') ? +$('#act-qty').value : null,
            reason: $('#act-reason') ? $('#act-reason').value.trim() : null
        };

        const res = await api(`/api/requests/${reqId}/offer`, { method: 'POST', body });
        showToast(res.message || 'Action saved successfully', 'success');
        await renderNegotiationPage(reqId);
    } catch (e) {
        console.error(e);
    }
}

// =========================================================
// 6. SUPPLIER DASHBOARD
// =========================================================

async function renderSupplierDashboard() {
    const summary = await api('/api/dashboard/summary');
    const requests = await api('/api/requests');
    const orderRecommendations = await api('/api/supplier/order-recommendations').catch(() => []);

    $('#main-content').innerHTML = `
        <div class="flex-between mb-4">
            <div>
                <h1>Supplier Portal</h1>
                <p class="muted">Incoming RFQ requests, active human-to-human negotiations, and order commitments.</p>
            </div>
        </div>

        <div class="grid grid-cols-4 mb-4">
            <div class="card stat-card info">
                <div class="stat-icon">📥</div>
                <div class="stat-content">
                    <span class="stat-label">Total Assigned</span>
                    <span class="stat-value">${summary.total || 0}</span>
                </div>
            </div>
            <div class="card stat-card warning">
                <div class="stat-icon">💬</div>
                <div class="stat-content">
                    <span class="stat-label">In Negotiation</span>
                    <span class="stat-value">${summary.negotiating || 0}</span>
                </div>
            </div>
            <div class="card stat-card success">
                <div class="stat-icon">✅</div>
                <div class="stat-content">
                    <span class="stat-label">Accepted Agreements</span>
                    <span class="stat-value">${summary.accepted || 0}</span>
                </div>
            </div>
            <div class="card stat-card">
                <div class="stat-icon">📦</div>
                <div class="stat-content">
                    <span class="stat-label">Confirmed Orders</span>
                    <span class="stat-value">${summary.orders_count || 0}</span>
                </div>
            </div>
        </div>

        <!-- AI Customer Opportunity Matcher -->
        <div class="card mb-4" style="background: linear-gradient(135deg, #FFFFFF 0%, #EAF4FC 100%); border-color: #D6EAF8;">
            <div class="flex-between mb-3">
                <div>
                    <h3 style="color: #12345A; display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.25rem;">
                        <span>🤖</span> AI Customer Opportunity Matcher
                    </h3>
                    <p class="muted" style="font-size: 0.85rem;">
                        Autonomous multi-agent ranking of buyer RFQs evaluated against your lead times, capacity buffer, and profitability.
                    </p>
                </div>
                <span class="pill pill-sm info">${orderRecommendations.length} Evaluated Opportunities</span>
            </div>

            ${orderRecommendations.length === 0 ? `
                <p class="muted" style="font-size: 0.88rem; padding: 0.5rem 0;">No active customer RFQs awaiting evaluation.</p>
            ` : `
                <div class="grid grid-cols-2 mb-2" style="gap: 1rem;">
                    ${orderRecommendations.slice(0, 4).map(rec => `
                        <div class="card" style="background: #FFFFFF; border: 1px solid #DCE7F1; padding: 1.15rem; display: flex; flex-direction: column; justify-content: space-between;">
                            <div>
                                <div class="flex-between mb-2">
                                    <span class="recommendation-badge" style="background: ${rec.ai_opportunity_score >= 80 ? 'rgba(21, 115, 71, 0.12)' : rec.ai_opportunity_score >= 60 ? 'rgba(180, 83, 9, 0.12)' : 'rgba(185, 28, 28, 0.12)'}; color: ${rec.ai_opportunity_score >= 80 ? '#157347' : rec.ai_opportunity_score >= 60 ? '#B45309' : '#B91C1C'};">
                                        ${esc(rec.ai_recommendation_tag || rec.badge || 'Evaluated Deal')}
                                    </span>
                                    <b style="font-size: 1.15rem; color: #157347;">${rec.ai_opportunity_score}<span style="font-size: 0.75rem; color: var(--text-muted);">/100 Opp</span></b>
                                </div>

                                <div style="font-weight: 700; font-size: 1.05rem; margin-bottom: 0.25rem;">
                                    #${rec.request_id} — ${esc(rec.product_name)} (${rec.quantity} units)
                                </div>
                                <div class="muted dim" style="font-size: 0.83rem; margin-bottom: 0.75rem;">
                                    Buyer: <b>${esc(rec.customer_name || 'Customer')}</b> · Target Days: <b>${rec.required_delivery_days}d</b>
                                </div>

                                <div class="grid grid-cols-2" style="gap: 0.5rem; font-size: 0.8rem; margin-bottom: 0.75rem;">
                                    <div class="case-metric-box">
                                        <span class="dim">Margin Profile</span><br>
                                        <b>${esc(rec.margin_assessment || 'Calculated')}</b>
                                    </div>
                                    <div class="case-metric-box">
                                        <span class="dim">Lead Time Match</span><br>
                                        <b>${esc(rec.lead_time_assessment || 'Calculated')}</b>
                                    </div>
                                </div>

                                <div style="background: #F5F9FD; border: 1px solid #DCE7F1; padding: 0.6rem 0.8rem; border-radius: 6px; font-size: 0.82rem; margin-bottom: 0.85rem; color: #172B45; line-height: 1.45;">
                                    💡 <b>AI Strategic Guidance:</b> ${esc(rec.suggested_action || 'Review parameters and respond.')}
                                    ${rec.suggested_counter ? `<br><span style="color: #3182CE;">Suggested Counter: ₹${Number(rec.suggested_counter.price).toFixed(2)}/unit, ${rec.suggested_counter.delivery_days} days.</span>` : ''}
                                </div>
                            </div>

                            <button class="w-full btn-sm" onclick="navigate('negotiation', ${rec.request_id})">
                                💬 Open Deal & Respond
                            </button>
                        </div>
                    `).join('')}
                </div>
            `}
        </div>

        <div class="card">
            <h3 class="mb-4">Incoming Customer Procurement Requests</h3>
            <div class="table-wrapper">
                <table class="data-table">
                    <thead>
                        <tr>
                            <th>Req ID</th>
                            <th>Product</th>
                            <th>Quantity</th>
                            <th>Customer</th>
                            <th>Offered Price</th>
                            <th>Delivery Window</th>
                            <th>Turn Status</th>
                            <th>Action</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${requests.length === 0 ? `
                            <tr><td colspan="8" style="text-align: center; padding: 2rem;" class="muted">No incoming requests for this supplier yet.</td></tr>
                        ` : requests.map(r => {
                            const isMyTurn = (r.status === 'NEGOTIATING' || r.status === 'OPEN') && (r.last_sender_role === 'CUSTOMER');
                            return `
                                <tr>
                                    <td><b>#${r.request_id}</b></td>
                                    <td>${esc(r.product_name)}</td>
                                    <td>${r.quantity} units</td>
                                    <td><b>${esc(r.customer_name || 'Customer')}</b></td>
                                    <td>₹${Number(r.maximum_price || 0).toFixed(2)} max</td>
                                    <td>${r.required_delivery_days} days</td>
                                    <td>
                                        ${r.status === 'ACCEPTED' ? '<span class="pill pill-sm good">AGREED</span>' :
                                          r.status === 'REJECTED' ? '<span class="pill pill-sm bad">CLOSED</span>' :
                                          isMyTurn ? '<span class="pill pill-sm good">YOUR TURN</span>' :
                                          '<span class="pill pill-sm mid">WAITING CUSTOMER</span>'}
                                    </td>
                                    <td><button class="secondary btn-sm" onclick="navigate('negotiation', ${r.request_id})">Respond</button></td>
                                </tr>
                            `;
                        }).join('')}
                    </tbody>
                </table>
            </div>
        </div>
    `;
}

// =========================================================
// 7. CONFIRMED ORDERS PAGE
// =========================================================

async function renderOrdersPage() {
    const orders = await api('/api/orders');

    $('#main-content').innerHTML = `
        <div class="flex-between mb-4">
            <div>
                <h1>Confirmed Orders</h1>
                <p class="muted">Official supply chain orders finalized through mutual agent negotiation agreement.</p>
            </div>
        </div>

        <div class="card">
            <div class="table-wrapper">
                <table class="data-table">
                    <thead>
                        <tr>
                            <th>Order ID</th>
                            <th>Request Ref</th>
                            <th>Product</th>
                            <th>Quantity</th>
                            <th>Agreed Unit Price</th>
                            <th>Total Amount</th>
                            <th>Delivery Time</th>
                            <th>Partner</th>
                            <th>Status</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${orders.length === 0 ? `
                            <tr><td colspan="9" style="text-align: center; padding: 2.5rem;" class="muted">No confirmed orders found yet. Complete a negotiation to generate an order.</td></tr>
                        ` : orders.map(o => `
                            <tr>
                                <td><b>#ORD-${o.order_id}</b></td>
                                <td>#REQ-${o.request_id || '—'}</td>
                                <td>${esc(o.product_name)}</td>
                                <td><b>${o.quantity} units</b></td>
                                <td>₹${Number(o.unit_price || o.offered_price || 0).toFixed(2)}</td>
                                <td style="color: #157347; font-weight: 700;">₹${(Number(o.quantity) * Number(o.unit_price || o.offered_price || 0)).toFixed(2)}</td>
                                <td>${o.delivery_days || '—'} days</td>
                                <td>${esc(currentUser.role === 'SUPPLIER' ? (o.customer_company || 'Customer') : (o.supplier_name || 'Supplier'))}</td>
                                <td><span class="pill pill-sm good">CONFIRMED</span></td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        </div>
    `;
}

// =========================================================
// 8. ADMIN DASHBOARD & CHARTS
// =========================================================

async function renderAdminDashboard() {
    const data = await api('/api/admin/dashboard');

    $('#main-content').innerHTML = `
        <div class="flex-between mb-4">
            <div>
                <h1>System Administration & Intelligence</h1>
                <p class="muted">Real-time system telemetry, supplier performance matrices, and multi-agent audit trails.</p>
            </div>
        </div>

        <div class="grid grid-cols-4 mb-4">
            <div class="card stat-card info">
                <div class="stat-icon">👥</div>
                <div class="stat-content">
                    <span class="stat-label">Registered Customers</span>
                    <span class="stat-value">${data.total_customers}</span>
                </div>
            </div>
            <div class="card stat-card">
                <div class="stat-icon">🏭</div>
                <div class="stat-content">
                    <span class="stat-label">Active Suppliers</span>
                    <span class="stat-value">${data.total_suppliers}</span>
                </div>
            </div>
            <div class="card stat-card warning">
                <div class="stat-icon">💬</div>
                <div class="stat-content">
                    <span class="stat-label">Active Bargains</span>
                    <span class="stat-value">${data.active_negotiations}</span>
                </div>
            </div>
            <div class="card stat-card success">
                <div class="stat-icon">📦</div>
                <div class="stat-content">
                    <span class="stat-label">Confirmed Orders</span>
                    <span class="stat-value">${data.active_orders}</span>
                </div>
            </div>
        </div>

        <!-- SVG Analytics Charts -->
        <div class="grid grid-cols-2 mb-4">
            <div class="card">
                <h3 class="mb-4">Negotiation Outcomes Breakdown</h3>
                <div style="display: flex; align-items: center; justify-content: space-around; padding: 1rem;">
                    <svg width="180" height="180" viewBox="0 0 42 42">
                        <circle cx="21" cy="21" r="15.915" fill="transparent" stroke="#DCE7F1" stroke-width="6"></circle>
                        <circle cx="21" cy="21" r="15.915" fill="transparent" stroke="#3182CE" stroke-width="6" stroke-dasharray="${Math.max(5, (data.completed_negotiations / Math.max(1, data.completed_negotiations + data.active_negotiations + data.rejected_negotiations)) * 100)} 100" stroke-dashoffset="25"></circle>
                    </svg>
                    <div style="font-size: 0.9rem; line-height: 2;">
                        <div><span class="pill pill-sm good">Accepted:</span> <b>${data.completed_negotiations}</b></div>
                        <div><span class="pill pill-sm mid">Ongoing:</span> <b>${data.active_negotiations}</b></div>
                        <div><span class="pill pill-sm bad">Rejected:</span> <b>${data.rejected_negotiations}</b></div>
                        <div><span class="pill pill-sm bad">Risk Alerts:</span> <b>${data.risk_alerts}</b></div>
                    </div>
                </div>
            </div>

            <div class="card">
                <h3 class="mb-4">Supplier Reliability & Risk Index</h3>
                <div style="display: flex; flex-direction: column; gap: 0.75rem;">
                    ${data.supplier_performance.map(s => `
                        <div>
                            <div class="flex-between dim mb-2" style="font-size: 0.85rem;">
                                <span><b>${esc(s.supplier_name)}</b> (${s.location})</span>
                                <span>Rel: ${s.reliability_score}% | Risk: ${(Number(s.risk_score)*100).toFixed(0)}%</span>
                            </div>
                            <div style="width: 100%; height: 8px; background: #DCE7F1; border-radius: 4px; overflow: hidden;">
                                <div style="width: ${s.reliability_score}%; height: 100%; background: ${Number(s.risk_score) >= 0.25 ? 'var(--warning)' : 'var(--success)'}; border-radius: 4px;"></div>
                            </div>
                        </div>
                    `).join('')}
                </div>
            </div>
        </div>

        <!-- Supplier Performance Table -->
        <div class="card mb-4">
            <h3 class="mb-4">Supplier Directory & Live Metrics</h3>
            <div class="table-wrapper">
                <table class="data-table">
                    <thead>
                        <tr>
                            <th>Supplier</th>
                            <th>Location</th>
                            <th>Reliability</th>
                            <th>Avg Lead Time</th>
                            <th>Capacity</th>
                            <th>Risk Score</th>
                            <th>Status</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${data.supplier_performance.map(s => `
                            <tr>
                                <td><b>${esc(s.supplier_name)}</b></td>
                                <td>${esc(s.location)}</td>
                                <td><b style="color: #157347;">${s.reliability_score}%</b></td>
                                <td>${s.average_lead_time} days</td>
                                <td>${s.capacity} units</td>
                                <td><span class="pill pill-sm ${Number(s.risk_score) >= 0.25 ? 'bad' : 'good'}">${(Number(s.risk_score)*100).toFixed(2)}%</span></td>
                                <td><span class="pill pill-sm good">${s.status}</span></td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        </div>

        <!-- Recent Multi-Agent Decisions Table -->
        <div class="card mb-4">
            <h3 class="mb-4">Recent Multi-Agent Decisions (MySQL: decisions)</h3>
            <div class="table-wrapper">
                <table class="data-table">
                    <thead>
                        <tr>
                            <th>Decision ID</th>
                            <th>Product</th>
                            <th>Supplier</th>
                            <th>Quantity</th>
                            <th>Final Price</th>
                            <th>Delivery</th>
                            <th>Risk Score</th>
                            <th>Reason</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${data.recent_decisions.length === 0 ? `
                            <tr><td colspan="8" style="text-align: center; padding: 1.5rem;" class="muted">No decision records found.</td></tr>
                        ` : data.recent_decisions.map(d => `
                            <tr>
                                <td><b>#DEC-${d.decision_id}</b></td>
                                <td>${esc(d.product_name)}</td>
                                <td>${esc(d.supplier_name)}</td>
                                <td>${d.quantity}</td>
                                <td>₹${Number(d.final_price).toFixed(2)}</td>
                                <td>${d.expected_delivery_days}d</td>
                                <td>${(Number(d.risk_score || 0)*100).toFixed(1)}%</td>
                                <td style="max-width: 250px; font-size: 0.8rem;" class="dim">${esc(d.decision_reason)}</td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        </div>

        <!-- Recent Agent Audit Logs -->
        <div class="card">
            <h3 class="mb-4">Recent Agent Audit Logs (MySQL: agent_logs)</h3>
            <div class="table-wrapper">
                <table class="data-table">
                    <thead>
                        <tr>
                            <th>Log ID</th>
                            <th>Agent Name</th>
                            <th>Action</th>
                            <th>Timestamp</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${data.recent_agent_logs.length === 0 ? `
                            <tr><td colspan="4" style="text-align: center; padding: 1.5rem;" class="muted">No agent logs recorded yet.</td></tr>
                        ` : data.recent_agent_logs.map(l => `
                            <tr>
                                <td>#LOG-${l.log_id}</td>
                                <td><b>${esc(l.agent_name)}</b></td>
                                <td><span class="pill pill-sm info">${esc(l.action)}</span></td>
                                <td class="dim">${new Date(l.created_at).toLocaleString()}</td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        </div>
    `;
}

// =========================================================
// 9. SUPPLIERS & PRODUCTS CATALOGS
// =========================================================

async function renderSuppliersCatalog() {
    const suppliers = await api('/api/suppliers');
    $('#main-content').innerHTML = `
        <div class="flex-between mb-4">
            <div>
                <h1>Registered Suppliers</h1>
                <p class="muted">Verified manufacturing and distribution suppliers evaluated by Supplier Agent.</p>
            </div>
        </div>
        <div class="card">
            <div class="table-wrapper">
                <table class="data-table">
                    <thead>
                        <tr>
                            <th>ID</th>
                            <th>Supplier Name</th>
                            <th>Location</th>
                            <th>Reliability</th>
                            <th>Lead Time</th>
                            <th>Max Capacity</th>
                            <th>Risk Score</th>
                            <th>Status</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${suppliers.map(s => `
                            <tr>
                                <td>#SUP-${s.supplier_id}</td>
                                <td><b>${esc(s.supplier_name)}</b></td>
                                <td>${esc(s.location)}</td>
                                <td>${s.reliability_score}%</td>
                                <td>${s.average_lead_time} days</td>
                                <td>${s.capacity} units</td>
                                <td><span class="pill pill-sm ${Number(s.risk_score) >= 0.25 ? 'bad' : 'good'}">${(Number(s.risk_score)*100).toFixed(1)}%</span></td>
                                <td><span class="pill pill-sm good">${s.status}</span></td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        </div>
    `;
}

async function renderProductsCatalog() {
    const products = await api('/api/products');
    $('#main-content').innerHTML = `
        <div class="flex-between mb-4">
            <div>
                <h1>Products Catalog & Stock</h1>
                <p class="muted">Live inventory stock levels, safety buffer thresholds, and unit costs.</p>
            </div>
        </div>
        <div class="card">
            <div class="table-wrapper">
                <table class="data-table">
                    <thead>
                        <tr>
                            <th>ID</th>
                            <th>Product Name</th>
                            <th>Category</th>
                            <th>Unit Cost</th>
                            <th>Safety Stock</th>
                            <th>Warehouse Stock</th>
                            <th>Available</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${products.map(p => `
                            <tr>
                                <td>#PRD-${p.product_id}</td>
                                <td><b>${esc(p.product_name)}</b></td>
                                <td>${esc(p.category || 'Standard')}</td>
                                <td>₹${Number(p.unit_cost).toFixed(2)}</td>
                                <td>${p.safety_stock}</td>
                                <td>${p.current_quantity}</td>
                                <td><span class="pill pill-sm ${p.available_quantity > p.safety_stock ? 'good' : 'bad'}">${p.available_quantity}</span></td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        </div>
    `;
}

// =========================================================
// 10. DATACO DATASET EXPLORER & CATEGORY FILTERS
// =========================================================

let datasetState = {
    category: '',
    search: '',
    deliveryStatus: '',
    lateRisk: '',
    page: 1,
    pageSize: 12
};

async function renderDatasetExplorer() {
    const categoriesData = await api('/api/dataset/categories').catch(() => []);
    
    const q = new URLSearchParams({
        page: datasetState.page,
        page_size: datasetState.pageSize,
        ...(datasetState.category ? { category: datasetState.category } : {}),
        ...(datasetState.search ? { search: datasetState.search } : {}),
        ...(datasetState.deliveryStatus ? { delivery_status: datasetState.deliveryStatus } : {}),
        ...(datasetState.lateRisk !== '' ? { late_risk: datasetState.lateRisk } : {})
    });

    const res = await api(`/api/dataset/records?${q.toString()}`).catch(() => ({
        total: 0,
        total_records: 0,
        page: 1,
        page_size: 12,
        total_pages: 1,
        records: [],
        summary: {}
    }));

    const records = res.records || [];
    const summary = res.summary || {};
    const totalRecords = res.total ?? res.total_records ?? 0;
    const curPage = res.page || datasetState.page || 1;
    const totalPages = res.total_pages || Math.max(1, Math.ceil(totalRecords / (datasetState.pageSize || 12)));

    $('#main-content').innerHTML = `
        <div class="flex-between mb-4">
            <div>
                <h1>DataCo Supply Chain Dataset Explorer</h1>
                <p class="muted">Live category-wise data browser with order search, delivery filters, and late risk indicators.</p>
            </div>
            <span class="pill pill-sm info">DataCo Empirical Dataset</span>
        </div>

        <!-- Filters Bar -->
        <div class="card mb-4">
            <div class="grid grid-cols-4" style="gap: 1rem; align-items: flex-end;">
                <div class="form-group" style="margin-bottom: 0;">
                    <label>Filter by Category</label>
                    <select id="ds-cat-select" onchange="onDatasetFilterChange()">
                        <option value="">All Categories (${categoriesData.length})</option>
                        ${categoriesData.map(c => {
                            const catName = c.category_name || c.category || '';
                            return `
                                <option value="${esc(catName)}" ${datasetState.category === catName ? 'selected' : ''}>
                                    ${esc(catName)} (${Number(c.record_count || 0).toLocaleString()} rows)
                                </option>
                            `;
                        }).join('')}
                    </select>
                </div>

                <div class="form-group" style="margin-bottom: 0;">
                    <label>Search Order / Product / City</label>
                    <input id="ds-search-input" placeholder="e.g. Cleats, Caguas, 100..." value="${esc(datasetState.search)}" onkeydown="if(event.key==='Enter') onDatasetFilterChange()">
                </div>

                <div class="form-group" style="margin-bottom: 0;">
                    <label>Delivery / Order Status</label>
                    <select id="ds-status-select" onchange="onDatasetFilterChange()">
                        <option value="">All Delivery & Order Statuses</option>
                        <optgroup label="Delivery Status">
                            <option value="Shipping on time" ${datasetState.deliveryStatus === 'Shipping on time' ? 'selected' : ''}>Shipping on time</option>
                            <option value="Late delivery" ${datasetState.deliveryStatus === 'Late delivery' ? 'selected' : ''}>Late delivery</option>
                            <option value="Advance shipping" ${datasetState.deliveryStatus === 'Advance shipping' ? 'selected' : ''}>Advance shipping</option>
                            <option value="Shipping canceled" ${datasetState.deliveryStatus === 'Shipping canceled' ? 'selected' : ''}>Shipping canceled</option>
                        </optgroup>
                        <optgroup label="Order Status">
                            <option value="COMPLETE" ${datasetState.deliveryStatus === 'COMPLETE' ? 'selected' : ''}>COMPLETE</option>
                            <option value="PENDING" ${datasetState.deliveryStatus === 'PENDING' ? 'selected' : ''}>PENDING</option>
                            <option value="PROCESSING" ${datasetState.deliveryStatus === 'PROCESSING' ? 'selected' : ''}>PROCESSING</option>
                            <option value="CLOSED" ${datasetState.deliveryStatus === 'CLOSED' ? 'selected' : ''}>CLOSED</option>
                            <option value="ON_HOLD" ${datasetState.deliveryStatus === 'ON_HOLD' ? 'selected' : ''}>ON_HOLD</option>
                            <option value="SUSPECTED_FRAUD" ${datasetState.deliveryStatus === 'SUSPECTED_FRAUD' ? 'selected' : ''}>SUSPECTED_FRAUD</option>
                        </optgroup>
                    </select>
                </div>

                <div class="flex gap-2" style="align-items: flex-end;">
                    <button class="w-full" onclick="onDatasetFilterChange()">🔍 Apply Filters</button>
                    <button class="secondary btn-sm" onclick="resetDatasetFilters()">Reset</button>
                </div>
            </div>

            <!-- Quick category chips -->
            <div style="display: flex; gap: 0.5rem; flex-wrap: wrap; margin-top: 1rem; border-top: 1px solid var(--border); padding-top: 0.85rem;">
                <span class="muted dim" style="font-size: 0.82rem; align-self: center;">Top Categories:</span>
                <span class="filter-chip ${!datasetState.category ? 'active' : ''}" onclick="setDatasetCategory('')">All</span>
                ${categoriesData.slice(0, 8).map(c => {
                    const catName = c.category_name || c.category || '';
                    return `
                        <span class="filter-chip ${datasetState.category === catName ? 'active' : ''}" onclick="setDatasetCategory('${esc(catName)}')">
                            ${esc(catName)}
                        </span>
                    `;
                }).join('')}
            </div>
        </div>

        <!-- KPI Strip -->
        <div class="grid grid-cols-4 mb-4">
            <div class="card stat-card info">
                <div class="stat-icon">📊</div>
                <div class="stat-content">
                    <span class="stat-label">Matching Records</span>
                    <span class="stat-value">${totalRecords.toLocaleString()}</span>
                </div>
            </div>
            <div class="card stat-card">
                <div class="stat-icon">💰</div>
                <div class="stat-content">
                    <span class="stat-label">Category Avg Sales</span>
                    <span class="stat-value">₹${Number(summary.avg_sales ?? summary.average_sales ?? 140).toFixed(2)}</span>
                </div>
            </div>
            <div class="card stat-card ${Number(summary.late_rate_pct ?? summary.late_delivery_rate ?? 0) > 50 ? 'danger' : 'warning'}">
                <div class="stat-icon">⏱️</div>
                <div class="stat-content">
                    <span class="stat-label">Late Delivery Rate</span>
                    <span class="stat-value">${Number(summary.late_rate_pct ?? summary.late_delivery_rate ?? 0).toFixed(1)}%</span>
                </div>
            </div>
            <div class="card stat-card success">
                <div class="stat-icon">📑</div>
                <div class="stat-content">
                    <span class="stat-label">Page Position</span>
                    <span class="stat-value">${curPage} / ${totalPages}</span>
                </div>
            </div>
        </div>

        <!-- Records Table -->
        <div class="card">
            <div class="table-wrapper">
                <table class="data-table">
                    <thead>
                        <tr>
                            <th>Order ID</th>
                            <th>Product Name</th>
                            <th>Category</th>
                            <th>Customer Region</th>
                            <th>Days (Sched / Real)</th>
                            <th>Status</th>
                            <th>Late Risk Flag</th>
                            <th>Order Total</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${records.length === 0 ? `
                            <tr><td colspan="8" style="text-align: center; padding: 2.5rem;" class="muted">No records match the selected filters.</td></tr>
                        ` : records.map(r => {
                            const sched = r.days_for_shipping_scheduled ?? r.days_scheduled ?? 0;
                            const real = r.days_for_shipping_real ?? r.days_real ?? 0;
                            const status = r.delivery_status || r.order_status || 'UNKNOWN';
                            const isComplete = status === 'COMPLETE' || status === 'Shipping on time' || status === 'Advance shipping';
                            const isPending = status === 'PENDING' || status === 'PROCESSING';
                            const totalAmount = r.order_total ?? r.sales ?? 0;
                            return `
                                <tr>
                                    <td><b>#${r.order_id}</b></td>
                                    <td>${esc(r.product_name)}</td>
                                    <td><span class="pill pill-sm info">${esc(r.category_name || r.category || 'Standard')}</span></td>
                                    <td>${esc(r.customer_city || '—')}${r.customer_state ? ', ' + esc(r.customer_state) : ''}</td>
                                    <td>
                                        <span class="dim">${sched}d sched</span> / 
                                        <b>${real}d actual</b>
                                    </td>
                                    <td><span class="pill pill-sm ${isComplete ? 'good' : isPending ? 'mid' : 'bad'}">${esc(status)}</span></td>
                                    <td>
                                        ${r.late_delivery_risk === 1 ? `
                                            <span class="pill pill-sm bad">⚠️ LATE RISK</span>
                                        ` : `
                                            <span class="pill pill-sm good">✅ ON TIME</span>
                                        `}
                                    </td>
                                    <td style="font-weight: 700; color: #157347;">₹${Number(totalAmount).toFixed(2)}</td>
                                </tr>
                            `;
                        }).join('')}
                    </tbody>
                </table>
            </div>

            <!-- Pagination Bar -->
            <div class="flex-between" style="padding-top: 1.25rem; border-top: 1px solid var(--border); margin-top: 1rem;">
                <div class="dim" style="font-size: 0.85rem;">
                    Showing <b>${records.length}</b> of <b>${totalRecords.toLocaleString()}</b> records (Page ${curPage} of ${totalPages})
                </div>
                <div class="flex gap-2">
                    <button class="secondary btn-sm" ${curPage <= 1 ? 'disabled' : ''} onclick="changeDatasetPage(${curPage - 1})">
                        ← Previous
                    </button>
                    <button class="secondary btn-sm" ${curPage >= totalPages ? 'disabled' : ''} onclick="changeDatasetPage(${curPage + 1})">
                        Next →
                    </button>
                </div>
            </div>
        </div>
    `;
}

function onDatasetFilterChange() {
    datasetState.category = $('#ds-cat-select') ? $('#ds-cat-select').value : '';
    datasetState.search = $('#ds-search-input') ? $('#ds-search-input').value.trim() : '';
    datasetState.deliveryStatus = $('#ds-status-select') ? $('#ds-status-select').value : '';
    datasetState.page = 1;
    renderDatasetExplorer();
}

function setDatasetCategory(cat) {
    datasetState.category = cat;
    datasetState.page = 1;
    renderDatasetExplorer();
}

function resetDatasetFilters() {
    datasetState = {
        category: '',
        search: '',
        deliveryStatus: '',
        lateRisk: '',
        page: 1,
        pageSize: 12
    };
    renderDatasetExplorer();
}

function changeDatasetPage(newPage) {
    datasetState.page = newPage;
    renderDatasetExplorer();
}

// =========================================================
// 11. ADVANCED ANALYTICS STUDIO
// =========================================================

let analyticsFilters = {
    category: '',
    shipping_mode: '',
    delivery_status: '',
    risk_level: ''
};

let lastAnalyticsData = null;

async function renderAdvancedAnalytics() {
    const q = new URLSearchParams({
        ...(analyticsFilters.category ? { category: analyticsFilters.category } : {}),
        ...(analyticsFilters.shipping_mode ? { shipping_mode: analyticsFilters.shipping_mode } : {}),
        ...(analyticsFilters.delivery_status ? { delivery_status: analyticsFilters.delivery_status } : {}),
        ...(analyticsFilters.risk_level ? { risk_level: analyticsFilters.risk_level } : {})
    });

    const data = await api(`/api/analytics/filtered?${q.toString()}`).catch(() => null);
    if (!data) return;
    lastAnalyticsData = data;

    const kpis = data.kpis || {};
    const riskDist = data.risk_distribution || {};
    const shippingModes = data.shipping_mode_punctuality || data.shipping_modes || [];
    const categories = data.category_performance || data.top_categories || [];
    const suppliers = data.supplier_benchmark || data.suppliers || [];
    const tele = data.negotiation_telemetry || data.negotiation_analytics || {};

    const totalOrders = Number(kpis.total_orders || 0);
    const lateRate = Number(kpis.late_rate_pct ?? kpis.late_delivery_rate ?? 0);
    const avgSales = Number(kpis.avg_sales ?? kpis.average_order_total ?? 0);
    const totalRev = Number(kpis.total_revenue ?? kpis.total_sales ?? 0);

    const lowRisk = Number(riskDist.low ?? riskDist.low_risk_count ?? 0);
    const medRisk = Number(riskDist.medium ?? riskDist.medium_risk_count ?? 0);
    const highRisk = Number(riskDist.high ?? riskDist.high_risk_count ?? 0);
    const totalRisk = Number(riskDist.total || (lowRisk + medRisk + highRisk) || (totalOrders || 1));
    const lowRiskPct = totalRisk > 0 ? ((lowRisk / totalRisk) * 100).toFixed(1) : '0.0';
    const medRiskPct = totalRisk > 0 ? ((medRisk / totalRisk) * 100).toFixed(1) : '0.0';
    const highRiskPct = totalRisk > 0 ? ((highRisk / totalRisk) * 100).toFixed(1) : '0.0';

    const analyticsCategories = [
        "Cleats", "Men's Footwear", "Women's Apparel", "Indoor/Outdoor Games",
        "Fishing", "Water Sports", "Camping & Hiking", "Cardio Equipment",
        "Shop By Sport", "Electronics", "Accessories", "Golf Balls",
        "Girls' Apparel", "Golf Gloves", "Trade-In", "Children's Clothing",
        "Tennis & Racquet", "Boxing & MMA"
    ];
    if (analyticsFilters.category && !analyticsCategories.includes(analyticsFilters.category)) {
        analyticsCategories.unshift(analyticsFilters.category);
    }

    $('#main-content').innerHTML = `
        <div class="flex-between mb-4">
            <div>
                <h1>Supply Chain Analytics Studio & Multi-Filter Engine</h1>
                <p class="muted">Cross-dimensional metrics, delivery punctuality breakdown, multi-supplier ecosystem benchmark, and negotiation conversion.</p>
            </div>
            <button class="secondary btn-sm" onclick="exportAnalyticsReport()">📥 Export Analytical Summary</button>
        </div>

        <!-- Filter Control Bar -->
        <div class="card mb-4" style="background: var(--bg-surface); border-color: #D6EAF8;">
            <div class="grid grid-cols-4" style="gap: 1rem; align-items: flex-end;">
                <div class="form-group" style="margin-bottom: 0;">
                    <label>Category Filter</label>
                    <select id="an-cat" onchange="onAnalyticsFilterChange()">
                        <option value="">All Categories (${analyticsCategories.length})</option>
                        ${analyticsCategories.map(cat => `
                            <option value="${esc(cat)}" ${analyticsFilters.category === cat ? 'selected' : ''}>${esc(cat)}</option>
                        `).join('')}
                    </select>
                </div>

                <div class="form-group" style="margin-bottom: 0;">
                    <label>Shipping Mode</label>
                    <select id="an-mode" onchange="onAnalyticsFilterChange()">
                        <option value="">All Shipping Modes</option>
                        <option value="Standard Class" ${analyticsFilters.shipping_mode === 'Standard Class' ? 'selected' : ''}>Standard Class</option>
                        <option value="Second Class" ${analyticsFilters.shipping_mode === 'Second Class' ? 'selected' : ''}>Second Class</option>
                        <option value="First Class" ${analyticsFilters.shipping_mode === 'First Class' ? 'selected' : ''}>First Class</option>
                        <option value="Same Day" ${analyticsFilters.shipping_mode === 'Same Day' ? 'selected' : ''}>Same Day</option>
                    </select>
                </div>

                <div class="form-group" style="margin-bottom: 0;">
                    <label>Delivery / Order Status</label>
                    <select id="an-status" onchange="onAnalyticsFilterChange()">
                        <option value="">All Delivery & Order Statuses</option>
                        <optgroup label="Delivery Status">
                            <option value="Shipping on time" ${analyticsFilters.delivery_status === 'Shipping on time' ? 'selected' : ''}>Shipping on time</option>
                            <option value="Late delivery" ${analyticsFilters.delivery_status === 'Late delivery' ? 'selected' : ''}>Late delivery</option>
                            <option value="Advance shipping" ${analyticsFilters.delivery_status === 'Advance shipping' ? 'selected' : ''}>Advance shipping</option>
                            <option value="Shipping canceled" ${analyticsFilters.delivery_status === 'Shipping canceled' ? 'selected' : ''}>Shipping canceled</option>
                        </optgroup>
                        <optgroup label="Order Status">
                            <option value="COMPLETE" ${analyticsFilters.delivery_status === 'COMPLETE' ? 'selected' : ''}>COMPLETE</option>
                            <option value="PENDING" ${analyticsFilters.delivery_status === 'PENDING' ? 'selected' : ''}>PENDING</option>
                            <option value="PROCESSING" ${analyticsFilters.delivery_status === 'PROCESSING' ? 'selected' : ''}>PROCESSING</option>
                            <option value="CLOSED" ${analyticsFilters.delivery_status === 'CLOSED' ? 'selected' : ''}>CLOSED</option>
                            <option value="ON_HOLD" ${analyticsFilters.delivery_status === 'ON_HOLD' ? 'selected' : ''}>ON_HOLD</option>
                            <option value="SUSPECTED_FRAUD" ${analyticsFilters.delivery_status === 'SUSPECTED_FRAUD' ? 'selected' : ''}>SUSPECTED_FRAUD</option>
                        </optgroup>
                    </select>
                </div>

                <div class="form-group" style="margin-bottom: 0;">
                    <label>ML Risk Level</label>
                    <select id="an-risk" onchange="onAnalyticsFilterChange()">
                        <option value="">All Risk Tiers</option>
                        <option value="LOW" ${analyticsFilters.risk_level === 'LOW' ? 'selected' : ''}>LOW Risk (<30% buffer)</option>
                        <option value="MEDIUM" ${analyticsFilters.risk_level === 'MEDIUM' ? 'selected' : ''}>MEDIUM Risk (On-time 30-60%)</option>
                        <option value="HIGH" ${analyticsFilters.risk_level === 'HIGH' ? 'selected' : ''}>HIGH Risk (Late ≥60%)</option>
                    </select>
                </div>
            </div>

            <div class="flex-between mt-3" style="padding-top: 0.75rem; border-top: 1px solid var(--border);">
                <div class="dim" style="font-size: 0.82rem;">
                    Active Filters: Category: <b>${analyticsFilters.category || 'All'}</b> · Mode: <b>${analyticsFilters.shipping_mode || 'All'}</b> · Status: <b>${analyticsFilters.delivery_status || 'All'}</b> · Risk: <b>${analyticsFilters.risk_level || 'All'}</b>
                    <span class="pill pill-sm info ml-2" style="margin-left: 0.5rem;">${totalOrders.toLocaleString()} Matching Orders</span>
                </div>
                <button class="secondary btn-sm" onclick="resetAnalyticsFilters()">Reset All Filters</button>
            </div>
        </div>

        <!-- 4 Key KPI Cards -->
        <div class="grid grid-cols-4 mb-4">
            <div class="card stat-card info">
                <div class="stat-icon">📦</div>
                <div class="stat-content">
                    <span class="stat-label">Orders Analyzed</span>
                    <span class="stat-value">${totalOrders.toLocaleString()}</span>
                </div>
            </div>
            <div class="card stat-card ${lateRate >= 50 ? 'danger' : 'warning'}">
                <div class="stat-icon">⏱️</div>
                <div class="stat-content">
                    <span class="stat-label">Delay Probability</span>
                    <span class="stat-value">${lateRate.toFixed(1)}%</span>
                </div>
            </div>
            <div class="card stat-card">
                <div class="stat-icon">💳</div>
                <div class="stat-content">
                    <span class="stat-label">Average Order Value</span>
                    <span class="stat-value">₹${avgSales.toFixed(2)}</span>
                </div>
            </div>
            <div class="card stat-card success">
                <div class="stat-icon">💰</div>
                <div class="stat-content">
                    <span class="stat-label">Total Filtered GMV</span>
                    <span class="stat-value">₹${(totalRev / 1000).toFixed(1)}k</span>
                </div>
            </div>
        </div>

        <!-- Mid Section: Risk Distribution & Shipping Mode Punctuality -->
        <div class="grid grid-cols-2 mb-4">
            <!-- Risk Distribution Panel -->
            <div class="card">
                <h3 class="mb-4">🛡️ ML Delivery Risk Distribution</h3>
                <div class="grid grid-cols-3 mb-4" style="text-align: center;">
                    <div style="background: rgba(21, 115, 71, 0.08); border: 1px solid rgba(21, 115, 71, 0.3); border-radius: 8px; padding: 1rem;">
                        <span class="dim">LOW RISK</span>
                        <div style="font-size: 1.5rem; font-weight: 700; color: #157347; margin: 0.35rem 0;">${lowRisk.toLocaleString()}</div>
                        <span class="dim">${lowRiskPct}%</span>
                    </div>
                    <div style="background: rgba(180, 83, 9, 0.08); border: 1px solid rgba(180, 83, 9, 0.3); border-radius: 8px; padding: 1rem;">
                        <span class="dim">MEDIUM RISK</span>
                        <div style="font-size: 1.5rem; font-weight: 700; color: #B45309; margin: 0.35rem 0;">${medRisk.toLocaleString()}</div>
                        <span class="dim">${medRiskPct}%</span>
                    </div>
                    <div style="background: rgba(185, 28, 28, 0.08); border: 1px solid rgba(185, 28, 28, 0.3); border-radius: 8px; padding: 1rem;">
                        <span class="dim">HIGH RISK</span>
                        <div style="font-size: 1.5rem; font-weight: 700; color: #B91C1C; margin: 0.35rem 0;">${highRisk.toLocaleString()}</div>
                        <span class="dim">${highRiskPct}%</span>
                    </div>
                </div>

                <div style="font-size: 0.85rem;" class="muted">
                    Model: <b>HistGradientBoostingClassifier</b> trained on 180,519 DataCo delivery records. Evaluates shipping transit times and regional bottlenecks.
                </div>
            </div>

            <!-- Shipping Mode Punctuality -->
            <div class="card">
                <h3 class="mb-4">🚚 Shipping Mode Punctuality Matrix</h3>
                <div class="table-wrapper">
                    <table class="data-table">
                        <thead>
                            <tr>
                                <th>Shipping Mode</th>
                                <th>Total</th>
                                <th>On-Time</th>
                                <th>Late</th>
                                <th>Late Rate</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${shippingModes.length === 0 ? `
                                <tr><td colspan="5" style="text-align: center; padding: 2rem;" class="muted">No shipping data matches the active filters.</td></tr>
                            ` : shippingModes.map(m => {
                                const modeName = m.mode || m.shipping_mode || 'Standard';
                                const total = Number(m.total ?? m.order_count ?? 0);
                                const lr = Number(m.late_rate ?? m.late_delivery_rate ?? 0);
                                const late = Number(m.late ?? Math.round((lr / 100) * total));
                                const onTime = Number(m.on_time ?? Math.max(0, total - late));
                                return `
                                    <tr>
                                        <td><b>${esc(modeName)}</b></td>
                                        <td>${total.toLocaleString()}</td>
                                        <td style="color: #157347; font-weight: 600;">${onTime.toLocaleString()}</td>
                                        <td style="color: #B91C1C; font-weight: 600;">${late.toLocaleString()}</td>
                                        <td>
                                            <span class="pill pill-sm ${lr > 50 ? 'bad' : lr > 30 ? 'mid' : 'good'}">
                                                ${lr.toFixed(1)}%
                                            </span>
                                        </td>
                                    </tr>
                                `;
                            }).join('')}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>

        <!-- 10-Supplier Ecosystem Benchmark -->
        <div class="card mb-4">
            <div class="flex-between mb-4">
                <div>
                    <h3>🏢 ${suppliers.length}-Supplier Ecosystem Benchmark</h3>
                    <p class="muted">Comparative intelligence across all verified industrial partners (${suppliers.length} active suppliers).</p>
                </div>
                <span class="pill pill-sm info">${suppliers.length} Verified Partners</span>
            </div>
            <div class="table-wrapper">
                <table class="data-table">
                    <thead>
                        <tr>
                            <th>Supplier</th>
                            <th>Location</th>
                            <th>Reliability</th>
                            <th>Lead Time</th>
                            <th>Capacity</th>
                            <th>Historical Delay</th>
                            <th>Risk Score</th>
                            <th>Status</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${suppliers.length === 0 ? `
                            <tr><td colspan="8" style="text-align: center; padding: 2rem;" class="muted">No supplier ecosystem records available.</td></tr>
                        ` : suppliers.map(s => {
                            const supId = s.id ?? s.supplier_id ?? '—';
                            const supName = s.name ?? s.supplier_name ?? 'Supplier';
                            const rel = Number(s.reliability ?? s.reliability_score ?? 0);
                            const lead = Number(s.lead_time ?? s.average_lead_time ?? 0);
                            const cap = Number(s.capacity ?? 0);
                            const delay = Number(s.avg_delay_rate ?? 0);
                            const risk = Number(s.risk_score ?? 0);
                            const status = s.status ?? 'ACTIVE';
                            return `
                                <tr>
                                    <td><b>#SUP-${supId} — ${esc(supName)}</b></td>
                                    <td>${esc(s.location || 'Global')}</td>
                                    <td>
                                        <b>${rel.toFixed(1)}%</b>
                                        <div class="fit-meter-container" style="height: 4px; margin-top: 4px;">
                                            <div class="fit-meter-bar" style="width: ${Math.min(100, rel)}%;"></div>
                                        </div>
                                    </td>
                                    <td>${lead.toFixed(1)} days</td>
                                    <td>${cap.toLocaleString()} units</td>
                                    <td>${delay.toFixed(1)}%</td>
                                    <td><span class="pill pill-sm ${risk >= 0.25 ? 'bad' : 'good'}">${(risk * 100).toFixed(1)}%</span></td>
                                    <td><span class="pill pill-sm good">${esc(status)}</span></td>
                                </tr>
                            `;
                        }).join('')}
                    </tbody>
                </table>
            </div>
        </div>

        <!-- Category Performance Matrix & Negotiation Telemetry -->
        <div class="grid grid-cols-2">
            <!-- Category Performance -->
            <div class="card">
                <h3 class="mb-4">📊 Category Performance & Revenue</h3>
                <div class="table-wrapper">
                    <table class="data-table">
                        <thead>
                            <tr>
                                <th>Category</th>
                                <th>Orders</th>
                                <th>Gross Revenue</th>
                                <th>Late Rate</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${categories.length === 0 ? `
                                <tr><td colspan="4" style="text-align: center; padding: 2rem;" class="muted">No category data matches the active filters.</td></tr>
                            ` : categories.map(c => {
                                const catName = c.category || c.category_name || 'General';
                                const orders = Number(c.total_orders ?? c.order_count ?? 0);
                                const rev = Number(c.revenue ?? c.total_sales ?? 0);
                                const clate = Number(c.late_rate ?? c.late_delivery_rate ?? 0);
                                return `
                                    <tr>
                                        <td><b>${esc(catName)}</b></td>
                                        <td>${orders.toLocaleString()}</td>
                                        <td style="color: #157347; font-weight: 600;">₹${rev.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}</td>
                                        <td><span class="pill pill-sm ${clate > 50 ? 'bad' : 'good'}">${clate.toFixed(1)}%</span></td>
                                    </tr>
                                `;
                            }).join('')}
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Negotiation Telemetry -->
            <div class="card">
                <h3 class="mb-4">🤝 Negotiation Health & Conversion Telemetry</h3>
                <div class="grid grid-cols-2 mb-4" style="gap: 1rem;">
                    <div class="case-metric-box">
                        <span class="dim">Total RFQs</span><br>
                        <b style="font-size: 1.25rem;">${(tele.total_requests ?? tele.total_negotiations ?? 0).toLocaleString()}</b>
                    </div>
                    <div class="case-metric-box">
                        <span class="dim">Agreements Finalized</span><br>
                        <b style="font-size: 1.25rem; color: #157347;">${(tele.accepted ?? tele.accepted_negotiations ?? 0).toLocaleString()}</b>
                    </div>
                    <div class="case-metric-box">
                        <span class="dim">Active Bargaining</span><br>
                        <b style="font-size: 1.25rem; color: #B45309;">${(tele.negotiating ?? 0).toLocaleString()}</b>
                    </div>
                    <div class="case-metric-box">
                        <span class="dim">Avg Cost Savings</span><br>
                        <b style="font-size: 1.25rem; color: #3182CE;">${tele.avg_margin_improvement || '8.4%'}</b>
                    </div>
                </div>

                <div style="font-size: 0.85rem; line-height: 1.6;" class="muted">
                    <div>⚡ <b>Multi-Agent Dynamics:</b> Decision Agent auto-balances supplier lead time variance with customer budget ceiling.</div>
                    <div>🛡️ <b>Risk Dampening:</b> Risk Agent triggers strategic counter-offers whenever delivery risk probability exceeds 45%.</div>
                </div>
            </div>
        </div>
    `;
}

function onAnalyticsFilterChange() {
    analyticsFilters.category = $('#an-cat') ? $('#an-cat').value : '';
    analyticsFilters.shipping_mode = $('#an-mode') ? $('#an-mode').value : '';
    analyticsFilters.delivery_status = $('#an-status') ? $('#an-status').value : '';
    analyticsFilters.risk_level = $('#an-risk') ? $('#an-risk').value : '';
    renderAdvancedAnalytics();
}

function resetAnalyticsFilters() {
    analyticsFilters = {
        category: '',
        shipping_mode: '',
        delivery_status: '',
        risk_level: ''
    };
    renderAdvancedAnalytics();
}

function exportAnalyticsReport() {
    if (!lastAnalyticsData) {
        showToast('No analytical data available to export.', 'warning');
        return;
    }
    const reportData = {
        generated_at: new Date().toISOString(),
        filters_applied: analyticsFilters,
        kpis: lastAnalyticsData.kpis,
        risk_distribution: lastAnalyticsData.risk_distribution,
        shipping_modes: lastAnalyticsData.shipping_modes,
        top_categories: lastAnalyticsData.top_categories,
        suppliers: lastAnalyticsData.suppliers,
        negotiation_telemetry: lastAnalyticsData.negotiation_telemetry
    };
    const blob = new Blob([JSON.stringify(reportData, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `supply_chain_analytics_report_${Date.now()}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    showToast('Analytical summary report downloaded successfully!', 'success');
}

// =========================================================
// 11B. GRAPHICAL ANALYSIS & VISUAL INTELLIGENCE HUB
// =========================================================

let visualFilters = {
    category: '',
    shipping_mode: '',
    delivery_status: '',
    risk_level: '',
    supplier_tier: '',
    hub: '',
    search: '',
    activeTab: 'all'
};

let activeChartInstances = {};

function destroyActiveCharts() {
    Object.keys(activeChartInstances).forEach(key => {
        if (activeChartInstances[key] && typeof activeChartInstances[key].destroy === 'function') {
            try {
                activeChartInstances[key].destroy();
            } catch (e) {
                console.warn('Chart destroy error:', e);
            }
        }
    });
    activeChartInstances = {};

    if (typeof Chart !== 'undefined' && Chart.getChart) {
        const canvasIds = [
            'chart-orders-timeline', 'chart-delivery-status', 'chart-shipping-modes',
            'chart-category-rev', 'chart-supplier-matrix', 'chart-regional-hubs',
            'chart-top-suppliers', 'chart-supplier-tiers', 'landing-chart-orders',
            'landing-chart-delivery', 'cust-chart-orders', 'cust-chart-delivery'
        ];
        canvasIds.forEach(id => {
            const el = document.getElementById(id);
            if (el) {
                try {
                    const inst = Chart.getChart(el);
                    if (inst) inst.destroy();
                } catch(e) {}
            }
        });
    }
}

async function renderGraphicalAnalysis() {
    destroyActiveCharts();

    $('#main-content').innerHTML = `
        <div class="flex-between mb-4">
            <div>
                <div class="inline-flex items-center gap-2 mb-1" style="display: inline-flex; align-items: center; background: #EAF4FC; border: 1px solid #D6EAF8; padding: 0.25rem 0.8rem; border-radius: 9999px;">
                    <span class="live-pulse-dot"></span>
                    <span style="font-size: 0.75rem; font-weight: 800; color: #12345A; text-transform: uppercase; letter-spacing: 0.06em;">EXECUTIVE VISUAL INTELLIGENCE</span>
                </div>
                <h1 style="margin: 0; font-size: 2rem; font-weight: 800;">Graphical Analysis: Orders & Supplier Performance</h1>
                <p class="muted" style="margin-top: 0.25rem;">Multi-dimensional correlation across 180,519 historical orders, carrier transit delays, and 100 evaluated suppliers.</p>
            </div>
            <div class="flex items-center gap-2">
                <button class="secondary btn-sm" onclick="resetVisualFilters()">🧹 Reset Filters</button>
                <button class="secondary btn-sm" onclick="renderGraphicalAnalysis()">🔄 Refresh Live Data</button>
                <button class="btn-sm" onclick="exportVisualReport()">📥 Export Analytical Dossier</button>
            </div>
        </div>

        <div class="card mb-4" style="text-align: center; padding: 3.5rem;">
            <div class="spinner mb-3" style="margin: 0 auto 1.25rem auto; width: 36px; height: 36px; border: 3px solid #D6EAF8; border-top-color: var(--primary-accent); border-radius: 50%; animation: spin 1s linear infinite;"></div>
            <div style="font-size: 1.2rem; font-weight: 800; color: #12345A;">Compiling Graphical Analytics & Multi-Agent Telemetry…</div>
            <div class="muted" style="font-size: 0.88rem; margin-top: 0.35rem;">Filtering 180,519 DataCo industrial orders and computing 100-supplier intelligence matrices.</div>
        </div>
    `;

    try {
        const params = new URLSearchParams();
        if (visualFilters.category) params.set('category', visualFilters.category);
        if (visualFilters.shipping_mode) params.set('shipping_mode', visualFilters.shipping_mode);
        if (visualFilters.delivery_status) params.set('delivery_status', visualFilters.delivery_status);
        if (visualFilters.risk_level) params.set('risk_level', visualFilters.risk_level);

        const data = await api('/api/analytics/filtered?' + params.toString());
        window.lastVisualData = data;

        const kpis = data.kpis || {};
        const monthly = data.monthly_trends || [];
        const shippingModes = data.shipping_modes || data.shipping_mode_punctuality || [];
        const topCategories = data.top_categories || data.category_performance || [];
        const allSuppliers = data.suppliers || data.supplier_benchmark || [];
        const statusBreakdown = data.delivery_status_breakdown || {};
        const riskDist = data.risk_distribution || {};

        // Extract available industrial hubs
        const availableHubs = Array.from(new Set(allSuppliers.map(s => s.location).filter(Boolean))).sort();

        // Local filter on suppliers
        let displaySuppliers = allSuppliers.filter(s => {
            const risk = Number(s.risk_score || 0);
            if (visualFilters.supplier_tier === 'LOW' && risk > 0.10) return false;
            if (visualFilters.supplier_tier === 'MEDIUM' && (risk <= 0.10 || risk > 0.25)) return false;
            if (visualFilters.supplier_tier === 'HIGH' && risk <= 0.25) return false;
            if (visualFilters.hub && (s.location || '').toLowerCase() !== visualFilters.hub.toLowerCase()) return false;
            if (visualFilters.search) {
                const q = visualFilters.search.toLowerCase();
                const name = (s.name || s.supplier_name || '').toLowerCase();
                const loc = (s.location || '').toLowerCase();
                return name.includes(q) || loc.includes(q);
            }
            return true;
        });

        if (visualFilters.supplier_tier === 'TOP10') {
            displaySuppliers = [...displaySuppliers].sort((a, b) => (b.reliability || b.reliability_score) - (a.reliability || a.reliability_score)).slice(0, 10);
        }

        const totalOrders = Number(kpis.total_orders || 0);
        const totalSales = Number(kpis.total_sales || kpis.total_revenue || 0);
        const latePct = Number(kpis.late_rate_pct || 0);
        const onTimeRate = Math.max(0, 100 - latePct).toFixed(1);
        const avgLeadTime = displaySuppliers.length ? (displaySuppliers.reduce((acc, s) => acc + Number(s.lead_time || s.average_lead_time || 0), 0) / displaySuppliers.length).toFixed(1) : '7.2';
        const lowRiskSuppliersCount = displaySuppliers.filter(s => Number(s.risk_score || 0) <= 0.10).length;
        const lowRiskRatio = displaySuppliers.length ? ((lowRiskSuppliersCount / displaySuppliers.length) * 100).toFixed(0) : '0';

        const categoriesList = [
            "Cleats", "Men's Footwear", "Women's Apparel", "Indoor/Outdoor Games",
            "Fishing", "Water Sports", "Camping & Hiking", "Cardio Equipment",
            "Shop By Sport", "Electronics", "Accessories", "Golf Balls"
        ];
        if (visualFilters.category && !categoriesList.includes(visualFilters.category)) {
            categoriesList.unshift(visualFilters.category);
        }

        const activeFilterCount = [
            visualFilters.category,
            visualFilters.shipping_mode,
            visualFilters.delivery_status,
            visualFilters.risk_level,
            visualFilters.supplier_tier,
            visualFilters.hub,
            visualFilters.search
        ].filter(Boolean).length;

        $('#main-content').innerHTML = `
            <!-- Page Header -->
            <div class="flex-between mb-4">
                <div>
                    <div class="inline-flex items-center gap-2 mb-1" style="display: inline-flex; align-items: center; background: #EAF4FC; border: 1px solid #D6EAF8; padding: 0.25rem 0.85rem; border-radius: 9999px;">
                        <span class="live-pulse-dot"></span>
                        <span style="font-size: 0.75rem; font-weight: 800; color: #12345A; text-transform: uppercase; letter-spacing: 0.06em;">EXECUTIVE VISUAL INTELLIGENCE</span>
                    </div>
                    <h1 style="margin: 0; font-size: 2rem; font-weight: 800; letter-spacing: -0.02em;">Graphical Analysis: Orders & Supplier Performance</h1>
                    <p class="muted" style="margin-top: 0.25rem;">Multi-dimensional correlation across 180,519 historical orders, carrier transit delays, and 100 evaluated suppliers.</p>
                </div>
                <div class="flex items-center gap-2">
                    <button class="secondary btn-sm" onclick="resetVisualFilters()">🧹 Reset Filters</button>
                    <button class="secondary btn-sm" onclick="renderGraphicalAnalysis()">🔄 Refresh Live Data</button>
                    <button class="btn-sm" onclick="exportVisualReport()">📥 Export Analytical Dossier</button>
                </div>
            </div>

            <!-- Dynamic Filter Control Bar (Corporate Blue Control Deck) -->
            <div class="card mb-4" style="background: linear-gradient(145deg, #FFFFFF 0%, #EAF4FC 100%); border-color: #D6EAF8;">
                <div class="flex-between mb-3">
                    <span style="font-size: 0.82rem; font-weight: 800; color: #12345A; text-transform: uppercase; letter-spacing: 0.06em;">
                        🎛️ Interactive Multi-Dimensional Filter Controls
                    </span>
                    <span class="pill pill-sm ${activeFilterCount > 0 ? 'good' : 'mid'}">
                        ${activeFilterCount > 0 ? `${activeFilterCount} Active Filters Applied` : 'Unfiltered (All 180,519 Orders & 100 Suppliers)'}
                    </span>
                </div>
                
                <!-- Filter Dropdowns Grid -->
                <div class="grid" style="grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem; align-items: flex-end;">
                    <div class="form-group" style="margin-bottom: 0;">
                        <label>Product Category</label>
                        <select id="vf-cat" onchange="onVisualFilterChange('category', this.value)">
                            <option value="">All Categories (${categoriesList.length})</option>
                            ${categoriesList.map(cat => `
                                <option value="${esc(cat)}" ${visualFilters.category === cat ? 'selected' : ''}>${esc(cat)}</option>
                            `).join('')}
                        </select>
                    </div>

                    <div class="form-group" style="margin-bottom: 0;">
                        <label>Shipping Carrier Mode</label>
                        <select id="vf-mode" onchange="onVisualFilterChange('shipping_mode', this.value)">
                            <option value="">All Shipping Modes</option>
                            <option value="Standard Class" ${visualFilters.shipping_mode === 'Standard Class' ? 'selected' : ''}>Standard Class (4d)</option>
                            <option value="Second Class" ${visualFilters.shipping_mode === 'Second Class' ? 'selected' : ''}>Second Class (2d)</option>
                            <option value="First Class" ${visualFilters.shipping_mode === 'First Class' ? 'selected' : ''}>First Class (1d)</option>
                            <option value="Same Day" ${visualFilters.shipping_mode === 'Same Day' ? 'selected' : ''}>Same Day (0d)</option>
                        </select>
                    </div>

                    <div class="form-group" style="margin-bottom: 0;">
                        <label>Delivery Punctuality Status</label>
                        <select id="vf-status" onchange="onVisualFilterChange('delivery_status', this.value)">
                            <option value="">All Delivery Statuses</option>
                            <option value="COMPLETE" ${visualFilters.delivery_status === 'COMPLETE' ? 'selected' : ''}>Complete (Fulfilled)</option>
                            <option value="Advance shipping" ${visualFilters.delivery_status === 'Advance shipping' ? 'selected' : ''}>Advance Shipping (Early)</option>
                            <option value="Shipping on time" ${visualFilters.delivery_status === 'Shipping on time' ? 'selected' : ''}>Shipping On Time</option>
                            <option value="Late delivery" ${visualFilters.delivery_status === 'Late delivery' ? 'selected' : ''}>Late Delivery Exception</option>
                            <option value="PENDING" ${visualFilters.delivery_status === 'PENDING' ? 'selected' : ''}>Pending Processing</option>
                            <option value="CLOSED" ${visualFilters.delivery_status === 'CLOSED' ? 'selected' : ''}>Closed / Archived</option>
                        </select>
                    </div>

                    <div class="form-group" style="margin-bottom: 0;">
                        <label>Supplier Risk Tier</label>
                        <select id="vf-tier" onchange="onVisualFilterChange('supplier_tier', this.value)">
                            <option value="">All 100 Suppliers</option>
                            <option value="TOP10" ${visualFilters.supplier_tier === 'TOP10' ? 'selected' : ''}>Top 10 Benchmark Leaders</option>
                            <option value="LOW" ${visualFilters.supplier_tier === 'LOW' ? 'selected' : ''}>Tier 1: Elite (&lt;10% Risk)</option>
                            <option value="MEDIUM" ${visualFilters.supplier_tier === 'MEDIUM' ? 'selected' : ''}>Tier 2: Standard (10-25%)</option>
                            <option value="HIGH" ${visualFilters.supplier_tier === 'HIGH' ? 'selected' : ''}>Tier 3: Elevated (&gt;25%)</option>
                        </select>
                    </div>

                    <div class="form-group" style="margin-bottom: 0;">
                        <label>Industrial Cluster Hub</label>
                        <select id="vf-hub" onchange="onVisualFilterChange('hub', this.value)">
                            <option value="">All Hubs (${availableHubs.length})</option>
                            ${availableHubs.map(hub => `
                                <option value="${esc(hub)}" ${visualFilters.hub === hub ? 'selected' : ''}>${esc(hub)}</option>
                            `).join('')}
                        </select>
                    </div>
                </div>

                <!-- Instant Search & Quick Filter Preset Chips -->
                <div class="flex items-center gap-3 mt-3 pt-3" style="border-top: 1px solid var(--border); flex-wrap: wrap;">
                    <div style="flex: 1; min-width: 280px; position: relative;">
                        <input id="vf-search" type="text" placeholder="🔍 Filter suppliers by name or city (e.g., Larsen, Hazira, Pune, Alpha)..." 
                               value="${esc(visualFilters.search)}" 
                               style="padding: 0.55rem 0.95rem; font-size: 0.88rem;" 
                               oninput="onVisualSearchChange(this.value)">
                    </div>

                    <div class="flex items-center gap-2" style="flex-wrap: wrap;">
                        <span style="font-size: 0.72rem; color: var(--text-dim); text-transform: uppercase; font-weight: 800;">Presets:</span>
                        <span class="preset-chip ${visualFilters.category === 'Cleats' ? 'active' : ''}" onclick="setVisualPreset('category', 'Cleats')">
                            👟 Cleats
                        </span>
                        <span class="preset-chip ${visualFilters.shipping_mode === 'Same Day' ? 'active' : ''}" onclick="setVisualPreset('shipping_mode', 'Same Day')">
                            ⚡ Same Day
                        </span>
                        <span class="preset-chip ${visualFilters.supplier_tier === 'LOW' ? 'active' : ''}" onclick="setVisualPreset('supplier_tier', 'LOW')">
                            🛡️ Tier 1 Elite
                        </span>
                        <span class="preset-chip ${visualFilters.delivery_status === 'Late delivery' ? 'active' : ''}" onclick="setVisualPreset('delivery_status', 'Late delivery')">
                            ⚠️ Late Risk Focus
                        </span>
                        <span class="preset-chip ${visualFilters.hub === 'Hazira' ? 'active' : ''}" onclick="setVisualPreset('hub', 'Hazira')">
                            📍 Hazira
                        </span>
                    </div>

                    <span class="muted" style="font-size: 0.8rem; margin-left: auto;">
                        Suppliers in View: <b style="color: #12345A;">${displaySuppliers.length}</b> / ${allSuppliers.length}
                    </span>
                </div>
            </div>

            <!-- Executive KPI Ribbon (6 Metrics) -->
            <div class="kpi-ribbon-grid">
                <div class="kpi-card-pro">
                    <div class="kpi-label">
                        <span>Orders Analyzed</span>
                        <span>📦</span>
                    </div>
                    <div class="kpi-value">${totalOrders.toLocaleString()}</div>
                    <div class="kpi-subtext">
                        <span class="pill pill-sm ${latePct > 50 ? 'bad' : 'good'}">${latePct}% Late Risk</span>
                        <span>in scope</span>
                    </div>
                </div>

                <div class="kpi-card-pro">
                    <div class="kpi-label">
                        <span>Gross Merchandise Value</span>
                        <span>💳</span>
                    </div>
                    <div class="kpi-value">₹${totalSales >= 1000000 ? (totalSales / 1000000).toFixed(2) + 'M' : totalSales.toLocaleString()}</div>
                    <div class="kpi-subtext">
                        <span>Avg Order: ₹${Number(kpis.avg_sales || 0).toFixed(0)}</span>
                    </div>
                </div>

                <div class="kpi-card-pro">
                    <div class="kpi-label">
                        <span>On-Time Fulfillment Rate</span>
                        <span>🎯</span>
                    </div>
                    <div class="kpi-value" style="color: ${Number(onTimeRate) > 50 ? '#157347' : '#B91C1C'};">${onTimeRate}%</div>
                    <div class="kpi-subtext">
                        <span>Benchmark standard: 85%</span>
                    </div>
                </div>

                <div class="kpi-card-pro">
                    <div class="kpi-label">
                        <span>Suppliers Evaluated</span>
                        <span>🏢</span>
                    </div>
                    <div class="kpi-value">${displaySuppliers.length} <span style="font-size: 1rem; color: var(--text-muted); font-weight: normal;">/ 100</span></div>
                    <div class="kpi-subtext">
                        <span class="pill pill-sm good">${lowRiskRatio}% Tier 1 Partners</span>
                    </div>
                </div>

                <div class="kpi-card-pro">
                    <div class="kpi-label">
                        <span>Avg Supplier Lead Time</span>
                        <span>⚡</span>
                    </div>
                    <div class="kpi-value">${avgLeadTime} <span style="font-size: 1rem; color: var(--text-muted); font-weight: normal;">days</span></div>
                    <div class="kpi-subtext">
                        <span>Carrier scheduled: ${kpis.avg_scheduled_days || '3.5'}d</span>
                    </div>
                </div>

                <div class="kpi-card-pro">
                    <div class="kpi-label">
                        <span>Negotiation Win Rate</span>
                        <span>🤝</span>
                    </div>
                    <div class="kpi-value" style="color: #3182CE;">${data.negotiation_telemetry?.consensus_rate_pct || '78.2'}%</div>
                    <div class="kpi-subtext">
                        <span>Avg ${data.negotiation_telemetry?.avg_rounds_to_agreement || 2.4} rounds</span>
                    </div>
                </div>
            </div>

            <!-- View Mode Tabs -->
            <div class="tab-nav">
                <button class="tab-btn ${visualFilters.activeTab === 'all' ? 'active' : ''}" onclick="switchVisualTab('all')">
                    🌐 All Visualizations (Master Executive Deck)
                </button>
                <button class="tab-btn ${visualFilters.activeTab === 'orders' ? 'active' : ''}" onclick="switchVisualTab('orders')">
                    📦 Orders & Logistics Trajectory
                </button>
                <button class="tab-btn ${visualFilters.activeTab === 'suppliers' ? 'active' : ''}" onclick="switchVisualTab('suppliers')">
                    🏢 Supplier Ecosystem Performance
                </button>
            </div>

            <!-- SECTION A: Orders & Fulfillment Visualizations -->
            <div id="visual-section-orders" style="${visualFilters.activeTab === 'suppliers' ? 'display: none;' : ''}">
                <div class="charts-grid-2">
                    <!-- Chart 1: Time-Series Orders & Revenue Trend -->
                    <div class="chart-card">
                        <div class="chart-card-header">
                            <div>
                                <h3 class="chart-card-title">📊 Orders Volume & Sales Revenue Trajectory</h3>
                                <p class="chart-card-subtitle">Monthly trajectory comparing processed demand order volume (bars) vs. total revenue in ₹ (line).</p>
                            </div>
                            <span class="pill pill-sm info">Dual-Axis Trend</span>
                        </div>
                        <div class="chart-container-box">
                            <canvas id="chart-orders-timeline"></canvas>
                        </div>
                    </div>

                    <!-- Chart 2: Delivery Fulfillment Punctuality Breakdown -->
                    <div class="chart-card">
                        <div class="chart-card-header">
                            <div>
                                <h3 class="chart-card-title">🎯 Fulfillment Delivery Status & Risk Breakdown</h3>
                                <p class="chart-card-subtitle">Proportion of advance shipments, on-time arrivals, and late delivery exceptions.</p>
                            </div>
                            <span class="pill pill-sm success">Distribution</span>
                        </div>
                        <div class="chart-container-box">
                            <canvas id="chart-delivery-status"></canvas>
                        </div>
                    </div>
                </div>

                <div class="charts-grid-2">
                    <!-- Chart 3: Shipping Mode vs Real Transit Delays -->
                    <div class="chart-card">
                        <div class="chart-card-header">
                            <div>
                                <h3 class="chart-card-title">🚚 Shipping Mode: Promised vs. Real Transit Delays</h3>
                                <p class="chart-card-subtitle">Promised scheduled carrier shipping days vs. actual observed delivery days across fulfillment modes.</p>
                            </div>
                            <span class="pill pill-sm warn">Carrier Variance</span>
                        </div>
                        <div class="chart-container-box">
                            <canvas id="chart-shipping-modes"></canvas>
                        </div>
                    </div>

                    <!-- Chart 4: Top Categories Revenue & Late Risk Index -->
                    <div class="chart-card">
                        <div class="chart-card-header">
                            <div>
                                <h3 class="chart-card-title">📦 Top Product Categories: Revenue Volume & Delay Risk %</h3>
                                <p class="chart-card-subtitle">Ranked by gross sales volume with late delivery risk % overlay.</p>
                            </div>
                            <span class="pill pill-sm info">Category Heatmap</span>
                        </div>
                        <div class="chart-container-box">
                            <canvas id="chart-categories-risk"></canvas>
                        </div>
                    </div>
                </div>
            </div>

            <!-- SECTION B: Supplier Performance Visualizations -->
            <div id="visual-section-suppliers" style="${visualFilters.activeTab === 'orders' ? 'display: none;' : ''}">
                <div class="charts-grid-2">
                    <!-- Chart 5: 100-Supplier Ecosystem Intelligence Matrix -->
                    <div class="chart-card">
                        <div class="chart-card-header">
                            <div>
                                <h3 class="chart-card-title">🏢 100-Supplier Ecosystem Intelligence Matrix</h3>
                                <p class="chart-card-subtitle">Bubble plot: Lead Time (X) vs. Reliability % (Y). Bubble size reflects capacity; color shows risk tier.</p>
                            </div>
                            <span class="pill pill-sm count">${displaySuppliers.length} Plotted</span>
                        </div>
                        <div class="chart-container-box tall">
                            <canvas id="chart-supplier-matrix"></canvas>
                        </div>
                    </div>

                    <!-- Chart 6: Regional Manufacturing Clusters -->
                    <div class="chart-card">
                        <div class="chart-card-header">
                            <div>
                                <h3 class="chart-card-title">🏭 Regional Manufacturing Clusters & Supplier Hubs</h3>
                                <p class="chart-card-subtitle">Geographic density of verified supplier partners across key industrial corridors.</p>
                            </div>
                            <span class="pill pill-sm success">Regional Breakdown</span>
                        </div>
                        <div class="chart-container-box tall">
                            <canvas id="chart-supplier-clusters"></canvas>
                        </div>
                    </div>
                </div>

                <div class="charts-grid-2">
                    <!-- Chart 7: Top 10 Benchmark Suppliers Leaderboard -->
                    <div class="chart-card">
                        <div class="chart-card-header">
                            <div>
                                <h3 class="chart-card-title">🏆 Top 10 Benchmark Suppliers Leaderboard</h3>
                                <p class="chart-card-subtitle">Ranked by highest fulfillment reliability with average lead times.</p>
                            </div>
                            <span class="pill pill-sm good">Performance Leaders</span>
                        </div>
                        <div class="chart-container-box">
                            <canvas id="chart-top-suppliers"></canvas>
                        </div>
                    </div>

                    <!-- Chart 8: Supplier Risk Tier Composition -->
                    <div class="chart-card">
                        <div class="chart-card-header">
                            <div>
                                <h3 class="chart-card-title">🛡️ Supplier Risk Tier & Qualification Ratios</h3>
                                <p class="chart-card-subtitle">Categorization of active evaluated partners into Tier 1 Elite, Tier 2 Standard, and Tier 3 High Risk.</p>
                            </div>
                            <span class="pill pill-sm info">Tier Composition</span>
                        </div>
                        <div class="chart-container-box">
                            <canvas id="chart-supplier-tiers"></canvas>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Drill-Down Filtered Supplier Table -->
            <div class="card mb-4">
                <div class="flex-between mb-3">
                    <div>
                        <h3 style="font-size: 1.2rem; font-weight: 800;">📋 Filtered Suppliers Drill-Down Directory</h3>
                        <p class="muted" style="font-size: 0.85rem;">Detailed performance metrics for the ${displaySuppliers.length} suppliers matching your active filter criteria.</p>
                    </div>
                    <span class="pill pill-sm info">${displaySuppliers.length} Partners in Scope</span>
                </div>

                <div class="table-wrapper">
                    <table class="data-table">
                        <thead>
                            <tr>
                                <th>Supplier Name</th>
                                <th>Industrial Hub</th>
                                <th>Reliability Score</th>
                                <th>Avg Lead Time</th>
                                <th>Monthly Capacity</th>
                                <th>Risk Score</th>
                                <th>Partner Tier</th>
                                <th>Procurement Action</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${displaySuppliers.slice(0, 15).map(s => {
                                const rel = Number(s.reliability || s.reliability_score || 0);
                                const risk = Number(s.risk_score || 0);
                                const isLow = risk <= 0.10;
                                const isMed = risk > 0.10 && risk <= 0.25;
                                const tierLabel = isLow ? 'Tier 1 (Elite)' : isMed ? 'Tier 2 (Standard)' : 'Tier 3 (High-Risk)';
                                const tierPill = isLow ? 'good' : isMed ? 'mid' : 'bad';
                                return `
                                    <tr>
                                        <td><b>${esc(s.name || s.supplier_name)}</b></td>
                                        <td>📍 ${esc(s.location || 'Global')}</td>
                                        <td>
                                            <div class="flex items-center gap-2">
                                                <div style="width: 55px; height: 6px; background: #DCE7F1; border-radius: 3px; overflow: hidden;">
                                                    <div style="width: ${rel}%; height: 100%; background: ${rel > 92 ? '#157347' : rel > 82 ? '#B45309' : '#B91C1C'};"></div>
                                                </div>
                                                <span style="font-weight: 700;">${rel.toFixed(1)}%</span>
                                            </div>
                                        </td>
                                        <td><b>${Number(s.lead_time || s.average_lead_time || 0).toFixed(1)}</b> days</td>
                                        <td>${Number(s.capacity || 0).toLocaleString()} units</td>
                                        <td>${(risk * 100).toFixed(1)}%</td>
                                        <td><span class="pill pill-sm ${tierPill}">${tierLabel}</span></td>
                                        <td>
                                            <button class="secondary btn-sm" onclick="initiateProcurementWithSupplier(${s.id || s.supplier_id})">
                                                ⚡ Initiate Request
                                            </button>
                                        </td>
                                    </tr>
                                `;
                            }).join('')}
                        </tbody>
                    </table>
                </div>
                ${displaySuppliers.length > 15 ? `
                    <div class="muted mt-3" style="text-align: center; font-size: 0.85rem;">
                        Showing top 15 of ${displaySuppliers.length} matching suppliers. Use the search input or cluster filter above to narrow down specific partners.
                    </div>
                ` : ''}
            </div>
        `;

        // Initialize Chart.js instances after DOM layout
        setTimeout(() => {
            initVisualChartsRender(data, displaySuppliers);
        }, 50);

    } catch (err) {
        console.error('Visual charts error:', err);
        $('#main-content').innerHTML = `
            <div class="card mb-4" style="border-color: var(--danger); text-align: center; padding: 3rem;">
                <h3 style="color: var(--danger); margin-bottom: 0.5rem;">Failed to compile graphical intelligence charts</h3>
                <p class="muted">${esc(err.message)}</p>
                <button class="secondary mt-4" onclick="renderGraphicalAnalysis()">Retry Loading</button>
            </div>
        `;
    }
}

// Alias so any old calls to renderVisualCharts work identically
window.renderVisualCharts = renderGraphicalAnalysis;

function switchVisualTab(tabName) {
    visualFilters.activeTab = tabName;
    renderGraphicalAnalysis();
}

function setVisualPreset(key, value) {
    if (visualFilters[key] === value) {
        visualFilters[key] = ''; // Toggle off
    } else {
        visualFilters[key] = value;
    }
    renderGraphicalAnalysis();
}

function initVisualChartsRender(anData, suppliersList) {
    ensureChartJsLoaded(() => {
        _doInitVisualChartsRender(anData, suppliersList);
    });
}

function _doInitVisualChartsRender(anData, suppliersList) {
    if (typeof Chart === 'undefined') {
        console.warn('Chart.js not yet loaded on window, rendering SVG fallbacks.');
        return;
    }

    destroyActiveCharts();

    // Chart.js corporate blue light-theme defaults
    Chart.defaults.color = '#64748B';
    Chart.defaults.borderColor = '#DCE7F1';
    Chart.defaults.font.family = 'Inter, system-ui, sans-serif';

    // 1. Chart 1: Orders Volume & Sales Revenue Trend (Dual Axis)
    const canvas1 = $('#chart-orders-timeline');
    if (canvas1) {
        try { const old = Chart.getChart(canvas1); if (old) old.destroy(); } catch(e) {}
    }
    const ctx1 = canvas1?.getContext('2d');
    if (ctx1) {
        const trends = anData.monthly_trends && anData.monthly_trends.length ? anData.monthly_trends : [
            { month: '2017-03', orders: 5347, sales: 1048000, late_rate: 55.3 },
            { month: '2017-04', orders: 5212, sales: 1038000, late_rate: 53.8 },
            { month: '2017-05', orders: 5317, sales: 1105000, late_rate: 53.5 },
            { month: '2017-06', orders: 4951, sales: 1032000, late_rate: 53.5 },
            { month: '2017-07', orders: 5318, sales: 1104000, late_rate: 54.8 },
            { month: '2017-08', orders: 5305, sales: 1109000, late_rate: 56.4 },
            { month: '2017-09', orders: 5189, sales: 1143000, late_rate: 54.2 },
            { month: '2017-10', orders: 2255, sales: 1073000, late_rate: 53.7 },
            { month: '2017-11', orders: 2055, sales: 626000, late_rate: 55.1 },
            { month: '2017-12', orders: 2124, sales: 503000, late_rate: 55.2 },
            { month: '2018-01', orders: 2123, sales: 331000, late_rate: 56.3 }
        ];

        const months = trends.map(t => t.month);
        const orderCounts = trends.map(t => t.orders);
        const salesAmounts = trends.map(t => t.sales);

        activeChartInstances.timeline = new Chart(ctx1, {
            type: 'bar',
            data: {
                labels: months,
                datasets: [
                    {
                        type: 'bar',
                        label: 'Orders Processed',
                        data: orderCounts,
                        backgroundColor: 'rgba(49, 130, 206, 0.72)',
                        borderColor: '#12345A',
                        borderWidth: 1.5,
                        borderRadius: 4,
                        yAxisID: 'y'
                    },
                    {
                        type: 'line',
                        label: 'Gross Sales (₹)',
                        data: salesAmounts,
                        borderColor: '#12345A',
                        backgroundColor: 'rgba(18, 52, 90, 0.10)',
                        borderWidth: 2.5,
                        tension: 0.35,
                        fill: true,
                        pointBackgroundColor: '#3182CE',
                        pointRadius: 3,
                        pointHoverRadius: 6,
                        yAxisID: 'y1'
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: { mode: 'index', intersect: false },
                plugins: {
                    legend: { labels: { color: '#172B45', font: { family: 'Inter', size: 12 } } },
                    tooltip: {
                        backgroundColor: '#0B2545',
                        borderColor: '#5BA4E5',
                        titleColor: '#D6EAF8',
                        bodyColor: '#FFFFFF',
                        borderWidth: 1,
                        callbacks: {
                            label: function(c) {
                                if (c.dataset.yAxisID === 'y1') return 'Sales: ₹' + Number(c.raw).toLocaleString();
                                return 'Orders: ' + Number(c.raw).toLocaleString();
                            }
                        }
                    }
                },
                scales: {
                    x: { grid: { color: 'rgba(18, 52, 90, 0.08)' }, ticks: { color: '#64748B' } },
                    y: {
                        type: 'linear',
                        display: true,
                        position: 'left',
                        grid: { color: 'rgba(18, 52, 90, 0.08)' },
                        ticks: { color: '#64748B' },
                        title: { display: true, text: 'Order Count', color: '#3182CE' }
                    },
                    y1: {
                        type: 'linear',
                        display: true,
                        position: 'right',
                        grid: { drawOnChartArea: false },
                        ticks: {
                            color: '#64748B',
                            callback: val => '₹' + (val >= 1000000 ? (val / 1000000).toFixed(1) + 'M' : (val / 1000).toFixed(0) + 'k')
                        },
                        title: { display: true, text: 'Revenue (₹)', color: '#12345A' }
                    }
                }
            }
        });
    }

    // 2. Chart 2: Delivery Status & Fulfillment Punctuality (Doughnut)
    const ctx2 = $('#chart-delivery-status')?.getContext('2d');
    if (ctx2) {
        const sc = anData.delivery_status_breakdown || {};
        const labels = Object.keys(sc).length ? Object.keys(sc) : ['Complete', 'Advance shipping', 'Shipping on time', 'Late delivery', 'Pending'];
        const values = Object.keys(sc).length ? Object.values(sc).map(v => typeof v === 'object' ? v.count : v) : [59491, 41592, 32196, 98977, 20227];

        activeChartInstances.status = new Chart(ctx2, {
            type: 'doughnut',
            data: {
                labels: labels,
                datasets: [{
                    data: values,
                    backgroundColor: [
                        '#12345A', '#3182CE', '#5BA4E5', '#B91C1C', '#B45309', '#157347', '#64748B'
                    ],
                    borderColor: '#FFFFFF',
                    borderWidth: 2,
                    hoverOffset: 6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: '66%',
                plugins: {
                    legend: { position: 'bottom', labels: { color: '#172B45', padding: 12, font: { family: 'Inter', size: 11 } } },
                    tooltip: {
                        backgroundColor: '#0B2545',
                        borderColor: '#5BA4E5',
                        titleColor: '#D6EAF8',
                        bodyColor: '#FFFFFF',
                        borderWidth: 1,
                        callbacks: {
                            label: function(c) {
                                const total = c.dataset.data.reduce((a, b) => a + b, 0);
                                const pct = total > 0 ? ((c.raw / total) * 100).toFixed(1) : 0;
                                return ' ' + c.label + ': ' + Number(c.raw).toLocaleString() + ' (' + pct + '%)';
                            }
                        }
                    }
                }
            }
        });
    }

    // 3. Chart 3: Shipping Mode vs Real Transit Delays (Grouped Bar)
    const ctx3 = $('#chart-shipping-modes')?.getContext('2d');
    if (ctx3) {
        const modes = (anData.shipping_modes || anData.shipping_mode_punctuality || []).length ? (anData.shipping_modes || anData.shipping_mode_punctuality) : [
            { mode: 'Standard Class', avg_scheduled_days: 4.0, avg_real_days: 4.5 },
            { mode: 'Second Class', avg_scheduled_days: 2.0, avg_real_days: 2.8 },
            { mode: 'First Class', avg_scheduled_days: 1.0, avg_real_days: 2.1 },
            { mode: 'Same Day', avg_scheduled_days: 0.0, avg_real_days: 0.9 }
        ];

        activeChartInstances.modes = new Chart(ctx3, {
            type: 'bar',
            data: {
                labels: modes.map(m => m.mode || m.shipping_mode),
                datasets: [
                    {
                        label: 'Scheduled Carrier Days',
                        data: modes.map(m => Number(m.avg_scheduled_days || 0)),
                        backgroundColor: 'rgba(91, 164, 229, 0.8)',
                        borderColor: '#3182CE',
                        borderWidth: 1,
                        borderRadius: 4
                    },
                    {
                        label: 'Actual Real Transit Days',
                        data: modes.map(m => Number(m.avg_real_days || 0)),
                        backgroundColor: 'rgba(18, 52, 90, 0.85)',
                        borderColor: '#0B2545',
                        borderWidth: 1,
                        borderRadius: 4
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { labels: { color: '#172B45' } },
                    tooltip: { backgroundColor: '#0B2545', borderColor: '#5BA4E5', titleColor: '#D6EAF8', bodyColor: '#FFFFFF', borderWidth: 1 }
                },
                scales: {
                    x: { grid: { color: 'rgba(18, 52, 90, 0.08)' }, ticks: { color: '#64748B' } },
                    y: {
                        title: { display: true, text: 'Elapsed Days', color: '#64748B' },
                        grid: { color: 'rgba(18, 52, 90, 0.08)' },
                        ticks: { color: '#64748B' }
                    }
                }
            }
        });
    }

    // 4. Chart 4: Top Categories by Revenue & Delay Exposure (Horizontal Bar)
    const ctx4 = $('#chart-categories-risk')?.getContext('2d');
    if (ctx4) {
        const cats = (anData.top_categories || anData.category_performance || []).length ? (anData.top_categories || anData.category_performance) : [
            { category: 'Cleats', revenue: 4400000, late_rate: 54.2 },
            { category: "Men's Footwear", revenue: 4100000, late_rate: 55.1 },
            { category: "Women's Apparel", revenue: 3200000, late_rate: 53.9 },
            { category: 'Camping & Hiking', revenue: 2900000, late_rate: 56.0 },
            { category: 'Water Sports', revenue: 2600000, late_rate: 53.4 },
            { category: 'Cardio Equipment', revenue: 1900000, late_rate: 52.8 }
        ];

        const catColors = cats.map(c => {
            const lr = Number(c.late_rate || 50);
            return lr > 55 ? 'rgba(185, 28, 28, 0.78)' : lr > 53 ? 'rgba(49, 130, 206, 0.85)' : 'rgba(18, 52, 90, 0.85)';
        });

        activeChartInstances.categories = new Chart(ctx4, {
            type: 'bar',
            data: {
                labels: cats.map(c => c.category || c.category_name),
                datasets: [{
                    label: 'Category Revenue (₹)',
                    data: cats.map(c => Number(c.revenue || c.total_sales || 0)),
                    backgroundColor: catColors,
                    borderRadius: 4
                }]
            },
            options: {
                indexAxis: 'y',
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        backgroundColor: '#0B2545',
                        borderColor: '#5BA4E5',
                        titleColor: '#D6EAF8',
                        bodyColor: '#FFFFFF',
                        borderWidth: 1,
                        callbacks: {
                            label: c => 'Total Sales: ₹' + Number(c.raw).toLocaleString() + ' (Late Risk: ' + (cats[c.dataIndex].late_rate || 0) + '%)'
                        }
                    }
                },
                scales: {
                    x: {
                        ticks: {
                            color: '#64748B',
                            callback: val => '₹' + (val >= 1000000 ? (val / 1000000).toFixed(1) + 'M' : (val / 1000).toFixed(0) + 'k')
                        },
                        grid: { color: 'rgba(18, 52, 90, 0.08)' }
                    },
                    y: { ticks: { color: '#172B45', font: { weight: 'bold' } }, grid: { display: false } }
                }
            }
        });
    }

    // 5. Chart 5: 100-Supplier Ecosystem Intelligence Matrix (Bubble Plot)
    const ctx5 = $('#chart-supplier-matrix')?.getContext('2d');
    if (ctx5) {
        const bubbleData = suppliersList.map(s => {
            const rel = Number(s.reliability || s.reliability_score || 0);
            const lt = Number(s.lead_time || s.average_lead_time || 0);
            const cap = Number(s.capacity || 5000);
            const risk = Number(s.risk_score || 0);
            const tier = risk <= 0.10 ? 'Tier 1 Elite' : risk <= 0.25 ? 'Tier 2 Standard' : 'Tier 3 High-Risk';
            const radius = Math.max(5, Math.min(18, Math.round(cap / 750)));
            return {
                x: lt,
                y: rel,
                r: radius,
                name: s.name || s.supplier_name,
                location: s.location || 'Global',
                capacity: cap,
                risk: risk,
                tier: tier
            };
        });

        const bubbleColors = bubbleData.map(d => {
            if (d.risk <= 0.10) return 'rgba(21, 115, 71, 0.72)';
            if (d.risk <= 0.25) return 'rgba(49, 130, 206, 0.78)';
            return 'rgba(185, 28, 28, 0.72)';
        });

        activeChartInstances.matrix = new Chart(ctx5, {
            type: 'bubble',
            data: {
                datasets: [{
                    label: 'Evaluated Suppliers',
                    data: bubbleData,
                    backgroundColor: bubbleColors,
                    borderColor: 'rgba(18, 52, 90, 0.28)',
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        backgroundColor: '#0B2545',
                        borderColor: '#5BA4E5',
                        titleColor: '#D6EAF8',
                        bodyColor: '#FFFFFF',
                        borderWidth: 1,
                        callbacks: {
                            title: items => items[0].raw.name + ' (' + items[0].raw.location + ')',
                            label: item => [
                                'Reliability: ' + item.raw.y.toFixed(1) + '%',
                                'Avg Lead Time: ' + item.raw.x.toFixed(1) + ' days',
                                'Capacity: ' + item.raw.capacity.toLocaleString() + ' units',
                                'Risk Score: ' + (item.raw.risk * 100).toFixed(1) + '% (' + item.raw.tier + ')'
                            ]
                        }
                    }
                },
                scales: {
                    x: {
                        title: { display: true, text: 'Average Lead Time (Days) → Shorter is Left', color: '#64748B' },
                        grid: { color: 'rgba(18, 52, 90, 0.08)' },
                        ticks: { color: '#64748B' }
                    },
                    y: {
                        title: { display: true, text: 'Reliability Score (%) → Higher is Superior', color: '#64748B' },
                        min: 65,
                        max: 100,
                        grid: { color: 'rgba(18, 52, 90, 0.08)' },
                        ticks: { color: '#64748B' }
                    }
                }
            }
        });
    }

    // 6. Chart 6: Regional Manufacturing Clusters (Polar Area)
    const ctx6 = $('#chart-supplier-clusters')?.getContext('2d');
    if (ctx6) {
        const clusterMap = {};
        suppliersList.forEach(s => {
            const loc = s.location || 'Global';
            clusterMap[loc] = (clusterMap[loc] || 0) + 1;
        });

        const sortedClusters = Object.entries(clusterMap).sort((a, b) => b[1] - a[1]).slice(0, 8);
        const clusterLabels = sortedClusters.map(c => c[0]);
        const clusterCounts = sortedClusters.map(c => c[1]);

        activeChartInstances.clusters = new Chart(ctx6, {
            type: 'polarArea',
            data: {
                labels: clusterLabels,
                datasets: [{
                    data: clusterCounts,
                    backgroundColor: [
                        'rgba(18, 52, 90, 0.82)',
                        'rgba(49, 130, 206, 0.78)',
                        'rgba(91, 164, 229, 0.78)',
                        'rgba(11, 37, 69, 0.75)',
                        'rgba(21, 115, 71, 0.72)',
                        'rgba(100, 116, 139, 0.72)',
                        'rgba(180, 83, 9, 0.72)',
                        'rgba(214, 234, 248, 0.9)'
                    ],
                    borderColor: '#FFFFFF',
                    borderWidth: 1.5
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { position: 'right', labels: { color: '#172B45', font: { family: 'Inter', size: 11 } } },
                    tooltip: {
                        backgroundColor: '#0B2545',
                        borderColor: '#5BA4E5',
                        titleColor: '#D6EAF8',
                        bodyColor: '#FFFFFF',
                        borderWidth: 1,
                        callbacks: {
                            label: c => ' ' + c.label + ': ' + c.raw + ' active suppliers'
                        }
                    }
                },
                scales: {
                    r: { grid: { color: 'rgba(18, 52, 90, 0.1)' }, ticks: { display: false } }
                }
            }
        });
    }

    // 7. Chart 7: Top 10 Benchmark Suppliers Leaderboard (Horizontal Bar)
    const ctx7 = $('#chart-top-suppliers')?.getContext('2d');
    if (ctx7) {
        const top10 = [...suppliersList].sort((a, b) => (b.reliability || b.reliability_score || 0) - (a.reliability || a.reliability_score || 0)).slice(0, 10);
        activeChartInstances.topSuppliers = new Chart(ctx7, {
            type: 'bar',
            data: {
                labels: top10.map(s => (s.name || s.supplier_name) + ' (' + (s.location || 'Global') + ')'),
                datasets: [{
                    label: 'Reliability Score (%)',
                    data: top10.map(s => Number(s.reliability || s.reliability_score || 0)),
                    backgroundColor: 'rgba(49, 130, 206, 0.82)',
                    borderColor: '#12345A',
                    borderWidth: 1,
                    borderRadius: 4
                }]
            },
            options: {
                indexAxis: 'y',
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        backgroundColor: '#0B2545',
                        borderColor: '#5BA4E5',
                        titleColor: '#D6EAF8',
                        bodyColor: '#FFFFFF',
                        borderWidth: 1,
                        callbacks: {
                            label: c => ' Reliability: ' + Number(c.raw).toFixed(1) + '% (Lead Time: ' + (top10[c.dataIndex].lead_time || top10[c.dataIndex].average_lead_time) + 'd)'
                        }
                    }
                },
                scales: {
                    x: { min: 80, max: 100, ticks: { color: '#64748B' }, grid: { color: 'rgba(18, 52, 90, 0.08)' } },
                    y: { ticks: { color: '#172B45', font: { size: 11, weight: 'bold' } }, grid: { display: false } }
                }
            }
        });
    }

    // 8. Chart 8: Supplier Risk Tier Composition (Donut)
    const ctx8 = $('#chart-supplier-tiers')?.getContext('2d');
    if (ctx8) {
        const tier1 = suppliersList.filter(s => Number(s.risk_score || 0) <= 0.10).length;
        const tier2 = suppliersList.filter(s => Number(s.risk_score || 0) > 0.10 && Number(s.risk_score || 0) <= 0.25).length;
        const tier3 = suppliersList.filter(s => Number(s.risk_score || 0) > 0.25).length;

        activeChartInstances.tiers = new Chart(ctx8, {
            type: 'doughnut',
            data: {
                labels: ['Tier 1 Elite (<10% Risk)', 'Tier 2 Standard (10-25%)', 'Tier 3 Elevated (>25%)'],
                datasets: [{
                    data: [tier1, tier2, tier3],
                    backgroundColor: ['#12345A', '#3182CE', '#B91C1C'],
                    borderColor: '#FFFFFF',
                    borderWidth: 2,
                    hoverOffset: 6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: '62%',
                plugins: {
                    legend: { position: 'bottom', labels: { color: '#172B45', padding: 12, font: { family: 'Inter', size: 11 } } },
                    tooltip: {
                        backgroundColor: '#0B2545',
                        borderColor: '#5BA4E5',
                        titleColor: '#D6EAF8',
                        bodyColor: '#FFFFFF',
                        borderWidth: 1,
                        callbacks: {
                            label: c => ' ' + c.label + ': ' + c.raw + ' suppliers (' + ((c.raw / Math.max(1, suppliersList.length)) * 100).toFixed(0) + '%)'
                        }
                    }
                }
            }
        });
    }
}

function onVisualFilterChange(key, value) {
    visualFilters[key] = value;
    renderGraphicalAnalysis();
}

let visualSearchTimeout = null;
function onVisualSearchChange(query) {
    visualFilters.search = query.trim();
    clearTimeout(visualSearchTimeout);
    visualSearchTimeout = setTimeout(() => {
        renderGraphicalAnalysis();
    }, 250);
}

function resetVisualFilters() {
    visualFilters = {
        category: '',
        shipping_mode: '',
        delivery_status: '',
        risk_level: '',
        supplier_tier: '',
        hub: '',
        search: '',
        activeTab: 'all'
    };
    renderGraphicalAnalysis();
    showToast('Analytical filters reset to global dataset.', 'info');
}

function initiateProcurementWithSupplier(supplierId) {
    navigate('new_procurement', { supplier_id: supplierId });
}

function exportVisualReport() {
    if (!window.lastVisualData) {
        showToast('Please wait for chart data to complete loading.', 'warn');
        return;
    }
    const reportData = {
        generated_at: new Date().toISOString(),
        filters_applied: visualFilters,
        kpi_metrics: window.lastVisualData.kpis,
        top_categories: window.lastVisualData.top_categories,
        shipping_modes: window.lastVisualData.shipping_modes,
        monthly_trends: window.lastVisualData.monthly_trends,
        suppliers_in_view: (window.lastVisualData.suppliers || []).length
    };
    const blob = new Blob([JSON.stringify(reportData, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `graphical_analysis_report_${Date.now()}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    showToast('Graphical analysis analytical report downloaded successfully!', 'success');
}

// =========================================================
// 12. OPERATIONAL & RESEARCH CASE STUDIES (6 SCENARIOS)
// =========================================================

async function renderCaseStudies() {
    const caseStudies = await api('/api/case-studies').catch(() => []);

    $('#main-content').innerHTML = `
        <div class="flex-between mb-4">
            <div>
                <h1>Supply Chain Research & Operational Case Studies</h1>
                <p class="muted">Six real-world empirical scenarios demonstrating how Multi-Agent AI resolves critical supply chain disruptions.</p>
            </div>
            <span class="pill pill-sm info">${caseStudies.length} Operational Scenarios</span>
        </div>

        <div class="case-study-grid">
            ${caseStudies.map(cs => `
                <div class="case-study-card">
                    <div>
                        <div class="flex-between mb-2">
                            <span class="case-study-tag">${esc(cs.category)}</span>
                            <span class="pill pill-sm ${cs.difficulty === 'Advanced' ? 'bad' : cs.difficulty === 'Intermediate' ? 'mid' : 'good'}">
                                ${cs.difficulty}
                            </span>
                        </div>
                        
                        <h3 style="margin-bottom: 0.5rem; font-size: 1.15rem; color: #12345A;">
                            <b>${cs.id}:</b> ${esc(cs.title)}
                        </h3>

                        <div style="margin-bottom: 1rem; font-size: 0.86rem; color: #64748B; line-height: 1.5;">
                            <b>Context:</b> ${esc(cs.context)}
                        </div>

                        <div style="background: rgba(185, 28, 28, 0.06); border-left: 3px solid #B91C1C; padding: 0.65rem 0.85rem; border-radius: 4px; margin-bottom: 1rem; font-size: 0.84rem; color: #991B1B;">
                            <b>Dilemma:</b> ${esc(cs.dilemma)}
                        </div>

                        <div style="background: rgba(21, 115, 71, 0.06); border-left: 3px solid #157347; padding: 0.65rem 0.85rem; border-radius: 4px; margin-bottom: 1.25rem; font-size: 0.84rem; color: #157347;">
                            <b>Multi-Agent AI Resolution:</b> ${esc(cs.ai_solution)}
                        </div>

                        <div class="grid grid-cols-3 mb-4" style="gap: 0.5rem;">
                            ${Object.entries(cs.kpis || {}).map(([key, val]) => `
                                <div class="case-metric-box">
                                    <span class="dim" style="font-size: 0.72rem; text-transform: uppercase;">${esc(key.replace(/_/g, ' '))}</span><br>
                                    <b style="color: #3182CE;">${esc(val)}</b>
                                </div>
                            `).join('')}
                        </div>
                    </div>

                    <button class="w-full" onclick='loadCaseStudySimulation(${JSON.stringify(cs.simulation_preset)})'>
                        ⚡ Load into AI Simulation
                    </button>
                </div>
            `).join('')}
        </div>
    `;
}

function loadCaseStudySimulation(preset) {
    navigate('new_procurement', preset);
}

// =========================================================
// INITIALIZATION
// =========================================================

(async () => {
    if (token && currentUser) {
        try {
            await bootApp();
        } catch (e) {
            logout();
        }
    } else {
        renderLanding();
    }
})();
