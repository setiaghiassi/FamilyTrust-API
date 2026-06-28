const API_BASE = "/api/";

const state = {
    token: localStorage.getItem("access_token") || null,
    refresh: localStorage.getItem("refresh_token") || null,
    username: localStorage.getItem("username") || "",
    isAdmin: localStorage.getItem("is_admin") === "true",
    activeTab: "funds",
    membershipPaid: false,
};

function $(id) {
    return document.getElementById(id);
}

function showToast(message, type = "success") {
    const existing = document.querySelector(".toast");
    if (existing) existing.remove();

    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    toast.textContent = message;
    document.body.appendChild(toast);
    setTimeout(() => toast.remove(), 3500);
}

function setAuth(data) {
    state.token = data.access;
    state.refresh = data.refresh;
    state.username = data.username || "";
    state.isAdmin = !!data.is_admin;
    localStorage.setItem("access_token", state.token);
    localStorage.setItem("refresh_token", state.refresh);
    localStorage.setItem("username", state.username);
    localStorage.setItem("is_admin", state.isAdmin);
}

function clearAuth() {
    state.token = null;
    state.refresh = null;
    state.username = "";
    state.isAdmin = false;
    localStorage.clear();
}

async function apiFetch(path, options = {}) {
    const headers = {
        "Content-Type": "application/json",
        ...options.headers,
    };
    if (state.token) {
        headers.Authorization = `Bearer ${state.token}`;
    }

    let response = await fetch(`${API_BASE}${path}`, { ...options, headers });

    if (response.status === 401 && state.refresh) {
        const refreshed = await fetch(`${API_BASE}auth/refresh/`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ refresh: state.refresh }),
        });
        if (refreshed.ok) {
            const data = await refreshed.json();
            if (data.access) {
                state.token = data.access;
                localStorage.setItem("access_token", data.access);
                headers.Authorization = `Bearer ${data.access}`;
                response = await fetch(`${API_BASE}${path}`, { ...options, headers });
            }
        }
    }

    return response;
}

async function apiJson(path, options = {}) {
    const res = await apiFetch(path, options);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
        const msg = data.detail || data.error || Object.values(data).flat().join(", ") || "Request failed";
        throw new Error(msg);
    }
    return data;
}

function paginatedResults(data) {
    return data.results ?? data;
}

function formatMoney(value) {
    return `$${Number(value).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function formatDate(value) {
    return new Date(value).toLocaleDateString();
}

function showAuth() {
    $("auth-section").classList.remove("hidden");
    $("dashboard-section").classList.add("hidden");
}

function showDashboard() {
    $("auth-section").classList.add("hidden");
    $("dashboard-section").classList.remove("hidden");
    $("user-display").textContent = state.username;
    $("admin-badge").classList.toggle("hidden", !state.isAdmin);
    loadDashboard();
}

function toggleAuthMode() {
    const isLogin = $("auth-title").dataset.mode !== "register";
    $("auth-title").textContent = isLogin ? "Create Account" : "Welcome Back";
    $("auth-title").dataset.mode = isLogin ? "register" : "login";
    $("auth-submit").textContent = isLogin ? "Register" : "Login";
    $("toggle-auth").textContent = isLogin ? "Already have an account? Login" : "Need an account? Register";
    $("auth-error").classList.add("hidden");
}

async function handleAuth(e) {
    e.preventDefault();
    const username = $("username").value.trim();
    const password = $("password").value;
    const isRegister = $("auth-title").dataset.mode === "register";
    $("auth-error").classList.add("hidden");

    try {
        if (isRegister) {
            await apiJson("auth/register/", {
                method: "POST",
                body: JSON.stringify({ username, password }),
            });
            showToast("Account created! Please login.");
            toggleAuthMode();
            return;
        }

        const data = await apiJson("auth/login/", {
            method: "POST",
            body: JSON.stringify({ username, password }),
        });
        setAuth(data);
        showDashboard();
    } catch (err) {
        $("auth-error").textContent = err.message;
        $("auth-error").classList.remove("hidden");
    }
}

function logout() {
    clearAuth();
    showAuth();
}

async function loadDashboard() {
    await loadMembershipStatus();
    await loadStats();
    switchTab(state.activeTab);
}

async function loadMembershipStatus() {
    try {
        const data = await apiJson("membership/status/");
        state.membershipPaid = data.has_paid;
        $("membership-status").textContent = data.has_paid ? "Paid this month" : "Not paid yet";
        $("membership-status").className = data.has_paid ? "value success" : "value warning";
        $("pay-membership-btn").disabled = data.has_paid;
    } catch {
        $("membership-status").textContent = "—";
    }
}

async function loadStats() {
    try {
        const [funds, loans, installments] = await Promise.all([
            apiJson("funds/"),
            apiJson("loans/"),
            apiJson("installments/"),
        ]);
        const fundList = paginatedResults(funds);
        const loanList = paginatedResults(loans);
        const instList = paginatedResults(installments);

        const totalBalance = fundList.reduce((sum, f) => sum + Number(f.balance), 0);
        const pendingLoans = loanList.filter((l) => !l.is_approved).length;
        const pendingInstallments = instList.filter((i) => !i.is_paid).length;

        $("stat-balance").textContent = formatMoney(totalBalance);
        $("stat-loans").textContent = pendingLoans;
        $("stat-installments").textContent = pendingInstallments;
    } catch {
        /* stats are optional */
    }
}

function switchTab(tab) {
    state.activeTab = tab;
    const titles = {
        funds: "Funds",
        loans: "Loans",
        installments: "Installments",
        transactions: "Transactions",
    };
    $("panel-title").textContent = titles[tab] || "Overview";

    document.querySelectorAll(".tab-btn").forEach((btn) => {
        btn.classList.toggle("active", btn.dataset.tab === tab);
    });

    const loaders = {
        funds: loadFunds,
        loans: loadLoans,
        installments: loadInstallments,
        transactions: loadTransactions,
    };
    loaders[tab]?.();
}

async function loadFunds() {
    const panel = $("panel-content");
    panel.innerHTML = `<div class="empty-state">Loading...</div>`;
    try {
        const data = await apiJson("funds/");
        const funds = paginatedResults(data);
        if (!funds.length) {
            panel.innerHTML = `<div class="empty-state">No funds yet. Create one from the button above.</div>`;
            return;
        }
        panel.innerHTML = `
            <table>
                <thead><tr>
                    <th>Title</th><th>Balance</th><th>Shared</th><th>Created</th><th>Action</th>
                </tr></thead>
                <tbody>
                    ${funds.map((f) => `
                        <tr>
                            <td>${f.title}</td>
                            <td>${formatMoney(f.balance)}</td>
                            <td>${f.is_shared ? '<span class="badge badge-success">Shared</span>' : '<span class="badge badge-muted">Private</span>'}</td>
                            <td>${formatDate(f.created_at)}</td>
                            <td><button class="btn btn-sm btn-secondary" onclick="openDepositModal(${f.id})">Deposit</button></td>
                        </tr>
                    `).join("")}
                </tbody>
            </table>`;
    } catch (err) {
        panel.innerHTML = `<div class="empty-state">${err.message}</div>`;
    }
}

async function loadLoans() {
    const panel = $("panel-content");
    panel.innerHTML = `<div class="empty-state">Loading...</div>`;
    try {
        const data = await apiJson("loans/");
        const loans = paginatedResults(data);
        if (!loans.length) {
            panel.innerHTML = `<div class="empty-state">No loans yet.</div>`;
            return;
        }
        panel.innerHTML = `
            <table>
                <thead><tr>
                    <th>ID</th><th>Fund</th><th>Amount</th><th>Term</th><th>Status</th><th>Action</th>
                </tr></thead>
                <tbody>
                    ${loans.map((l) => `
                        <tr>
                            <td>#${l.id}</td>
                            <td>${l.fund_title || l.fund}</td>
                            <td>${formatMoney(l.amount)}</td>
                            <td>${l.term_months} mo</td>
                            <td>${l.is_approved
                                ? '<span class="badge badge-success">Approved</span>'
                                : '<span class="badge badge-warning">Pending</span>'}</td>
                            <td>${!l.is_approved && state.isAdmin
                                ? `<button class="btn btn-sm btn-success" onclick="approveLoan(${l.id})">Approve</button>`
                                : "—"}</td>
                        </tr>
                    `).join("")}
                </tbody>
            </table>`;
    } catch (err) {
        panel.innerHTML = `<div class="empty-state">${err.message}</div>`;
    }
}

async function loadInstallments() {
    const panel = $("panel-content");
    panel.innerHTML = `<div class="empty-state">Loading...</div>`;
    try {
        const data = await apiJson("installments/");
        const items = paginatedResults(data);
        if (!items.length) {
            panel.innerHTML = `<div class="empty-state">No installments yet.</div>`;
            return;
        }
        panel.innerHTML = `
            <table>
                <thead><tr>
                    <th>Loan</th><th>Amount</th><th>Due Date</th><th>Status</th><th>Action</th>
                </tr></thead>
                <tbody>
                    ${items.map((i) => `
                        <tr>
                            <td>#${i.loan}</td>
                            <td>${formatMoney(i.amount)}</td>
                            <td>${formatDate(i.due_date)}</td>
                            <td>${i.is_paid
                                ? '<span class="badge badge-success">Paid</span>'
                                : '<span class="badge badge-warning">Pending</span>'}</td>
                            <td>${!i.is_paid
                                ? `<button class="btn btn-sm btn-accent" onclick="payInstallment(${i.id})">Pay</button>`
                                : "—"}</td>
                        </tr>
                    `).join("")}
                </tbody>
            </table>`;
    } catch (err) {
        panel.innerHTML = `<div class="empty-state">${err.message}</div>`;
    }
}

async function loadTransactions() {
    const panel = $("panel-content");
    panel.innerHTML = `<div class="empty-state">Loading...</div>`;
    try {
        const data = await apiJson("transactions/");
        const items = paginatedResults(data);
        if (!items.length) {
            panel.innerHTML = `<div class="empty-state">No transactions yet.</div>`;
            return;
        }
        panel.innerHTML = `
            <table>
                <thead><tr>
                    <th>Type</th><th>Fund</th><th>Amount</th><th>Date</th>
                </tr></thead>
                <tbody>
                    ${items.map((t) => `
                        <tr>
                            <td>${t.transaction_type.replace(/_/g, " ")}</td>
                            <td>${t.fund_title || t.fund}</td>
                            <td>${formatMoney(t.amount)}</td>
                            <td>${formatDate(t.timestamp)}</td>
                        </tr>
                    `).join("")}
                </tbody>
            </table>`;
    } catch (err) {
        panel.innerHTML = `<div class="empty-state">${err.message}</div>`;
    }
}

async function payMembership() {
    if (!confirm("Pay membership fee for this month?")) return;
    try {
        await apiJson("membership/pay/", { method: "POST", body: "{}" });
        showToast("Membership paid!");
        loadDashboard();
    } catch (err) {
        showToast(err.message, "error");
    }
}

async function approveLoan(id) {
    if (!confirm("Approve this loan?")) return;
    try {
        await apiJson(`loans/${id}/approve/`, { method: "POST" });
        showToast("Loan approved!");
        loadDashboard();
    } catch (err) {
        showToast(err.message, "error");
    }
}

async function payInstallment(id) {
    if (!confirm("Pay this installment?")) return;
    try {
        await apiJson(`installments/${id}/pay/`, { method: "POST" });
        showToast("Installment paid!");
        loadDashboard();
    } catch (err) {
        showToast(err.message, "error");
    }
}

function openDepositModal(fundId) {
    $("deposit-fund-id").value = fundId;
    $("deposit-amount").value = "";
    $("deposit-modal").classList.remove("hidden");
}

function closeDepositModal() {
    $("deposit-modal").classList.add("hidden");
}

async function submitDeposit(e) {
    e.preventDefault();
    const fundId = $("deposit-fund-id").value;
    const amount = $("deposit-amount").value;
    try {
        await apiJson(`funds/${fundId}/deposit/`, {
            method: "POST",
            body: JSON.stringify({ amount }),
        });
        closeDepositModal();
        showToast("Deposit recorded!");
        loadDashboard();
    } catch (err) {
        showToast(err.message, "error");
    }
}

function openCreateFundModal() {
    $("fund-title").value = "";
    $("create-fund-modal").classList.remove("hidden");
}

function closeCreateFundModal() {
    $("create-fund-modal").classList.add("hidden");
}

async function submitCreateFund(e) {
    e.preventDefault();
    const title = $("fund-title").value.trim();
    const isShared = $("fund-shared").checked;
    try {
        await apiJson("funds/", {
            method: "POST",
            body: JSON.stringify({ title, is_shared: isShared }),
        });
        closeCreateFundModal();
        showToast("Fund created!");
        loadDashboard();
    } catch (err) {
        showToast(err.message, "error");
    }
}

function openCreateLoanModal() {
    $("loan-amount").value = "";
    $("loan-term").value = "12";
    loadFundsForSelect();
    $("create-loan-modal").classList.remove("hidden");
}

function closeCreateLoanModal() {
    $("create-loan-modal").classList.add("hidden");
}

async function loadFundsForSelect() {
    try {
        const data = await apiJson("funds/");
        const funds = paginatedResults(data);
        $("loan-fund").innerHTML = funds.map((f) =>
            `<option value="${f.id}">${f.title} (${formatMoney(f.balance)})</option>`
        ).join("");
    } catch {
        $("loan-fund").innerHTML = `<option value="">No funds available</option>`;
    }
}

async function submitCreateLoan(e) {
    e.preventDefault();
    const fund = $("loan-fund").value;
    const amount = $("loan-amount").value;
    const term_months = parseInt($("loan-term").value, 10);
    try {
        await apiJson("loans/", {
            method: "POST",
            body: JSON.stringify({ fund, amount, term_months }),
        });
        closeCreateLoanModal();
        showToast("Loan request submitted!");
        switchTab("loans");
        loadDashboard();
    } catch (err) {
        showToast(err.message, "error");
    }
}

document.addEventListener("DOMContentLoaded", () => {
    $("auth-form").addEventListener("submit", handleAuth);
    $("toggle-auth").addEventListener("click", toggleAuthMode);
    $("logout-btn").addEventListener("click", logout);
    $("pay-membership-btn").addEventListener("click", payMembership);
    $("deposit-form").addEventListener("submit", submitDeposit);
    $("create-fund-form").addEventListener("submit", submitCreateFund);
    $("create-loan-form").addEventListener("submit", submitCreateLoan);

    document.querySelectorAll(".tab-btn").forEach((btn) => {
        btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    if (state.token) {
        showDashboard();
    } else {
        showAuth();
    }
});

// Expose action handlers for inline onclick
window.approveLoan = approveLoan;
window.payInstallment = payInstallment;
window.openDepositModal = openDepositModal;
window.openCreateFundModal = openCreateFundModal;
window.openCreateLoanModal = openCreateLoanModal;
window.closeDepositModal = closeDepositModal;
window.closeCreateFundModal = closeCreateFundModal;
window.closeCreateLoanModal = closeCreateLoanModal;
