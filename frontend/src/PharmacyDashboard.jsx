import { useEffect, useMemo, useState } from "react";
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  Bell,
  Boxes,
  Building2,
  ChevronDown,
  CircleHelp,
  ClipboardList,
  Check,
  CreditCard,
  LayoutDashboard,
  LayoutTemplate,
  LogOut,
  Menu,
  Palette,
  PackageSearch,
  Plus,
  Search,
  Settings2,
  ShoppingBag,
  Truck,
  Users,
} from "lucide-react";
import { apiRequest, clearSession, readSession, saveSession } from "./api.js";
import WorkspaceModule from "./WorkspaceModule.jsx";
import OwnerWorkspace from "./OwnerWorkspace.jsx";

const navigation = [
  { label: "Overview", icon: LayoutDashboard },
  { label: "Products", icon: ShoppingBag },
  { label: "Inventory", icon: Boxes },
  { label: "Orders", icon: ClipboardList },
  { label: "Customers", icon: Users },
  { label: "Suppliers", icon: Truck },
  { label: "Staff", icon: Users },
];

function formatCurrency(amount, currencyCode = "KES") {
  try {
    return new Intl.NumberFormat(undefined, {
      style: "currency",
      currency: currencyCode,
      maximumFractionDigits: 0,
    }).format(amount);
  } catch {
    return new Intl.NumberFormat().format(amount);
  }
}

function getName(user) {
  return (
    [user?.first_name, user?.last_name].filter(Boolean).join(" ") ||
    user?.email ||
    ""
  );
}

function initials(user) {
  const name = getName(user);
  return name
    .split(/[\s@.]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0])
    .join("")
    .toUpperCase();
}

function unwrapList(payload) {
  return Array.isArray(payload) ? payload : payload?.results || [];
}

function dashboardPageFromUrl() {
  const params = new URLSearchParams(window.location.search);
  if (params.get("setup") === "storefront") return "Storefront";
  const value = params.get("page") || "pharmacies";
  const pages = {
    pharmacies: "My pharmacies",
    overview: "Overview",
    products: "Products",
    inventory: "Inventory",
    orders: "Orders",
    customers: "Customers",
    suppliers: "Suppliers",
    staff: "Staff",
    storefront: "Storefront",
    settings: "Settings",
  };
  return pages[value.toLowerCase()] || "My pharmacies";
}

function dashboardUrl(page, pharmacyId) {
  const pageSlug =
    page === "My pharmacies"
      ? "pharmacies"
      : page.toLowerCase().replaceAll(" ", "-");
  const url = new URL("/dashboard", window.location.origin);
  url.searchParams.set("page", pageSlug);
  if (pharmacyId) url.searchParams.set("pharmacy", pharmacyId);
  return `${url.pathname}${url.search}`;
}

function App() {
  const [session, setSession] = useState(() => {
    if (
      window.location.pathname.replace(/\/+$/, "") === "/dashboard/login" ||
      new URLSearchParams(window.location.search).get("login") === "1"
    ) {
      clearSession();
      return null;
    }
    const saved = readSession();
    const requestedPharmacy = Number(
      new URLSearchParams(window.location.search).get("pharmacy"),
    );
    if (
      saved &&
      requestedPharmacy &&
      saved.workspaces?.some((item) => item.pharmacy_id === requestedPharmacy)
    ) {
      return { ...saved, pharmacyId: requestedPharmacy };
    }
    return saved;
  });
  const [activePage, setActivePage] = useState(dashboardPageFromUrl);
  const [creatingPharmacy, setCreatingPharmacy] = useState(false);
  const [operationalMode, setOperationalMode] = useState(() => {
    const params = new URLSearchParams(window.location.search);
    return (
      params.get("mode") === "pharmacy" || params.get("setup") === "storefront"
    );
  });
  const [menuOpen, setMenuOpen] = useState(false);
  const [period, setPeriod] = useState(7);
  const [workspace, setWorkspace] = useState(null);
  const [report, setReport] = useState(null);
  const [orders, setOrders] = useState([]);
  const [productCount, setProductCount] = useState(null);
  const [loading, setLoading] = useState(Boolean(session?.access));
  const [error, setError] = useState("");
  const [loginError, setLoginError] = useState("");

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("login") === "1") {
      window.history.replaceState({}, "", "/dashboard/login");
    } else if (params.get("setup") === "storefront" && readSession()?.access) {
      setActivePage("Storefront");
      setOperationalMode(true);
      const url = new URL(
        dashboardUrl("Storefront", readSession()?.pharmacyId),
        window.location.origin,
      );
      url.searchParams.set("mode", "pharmacy");
      window.history.replaceState({}, "", `${url.pathname}${url.search}`);
    }
  }, []);

  useEffect(() => {
    const restoreFromUrl = () => {
      if (window.location.pathname.replace(/\/+$/, "") === "/dashboard/login") {
        clearSession();
        setSession(null);
        return;
      }
      setActivePage(dashboardPageFromUrl());
      const saved = readSession();
      const requestedId = Number(
        new URLSearchParams(window.location.search).get("pharmacy"),
      );
      if (
        saved &&
        requestedId &&
        saved.workspaces?.some((item) => item.pharmacy_id === requestedId)
      ) {
        const next = { ...saved, pharmacyId: requestedId };
        saveSession(next);
        setSession(next);
      }
    };
    window.addEventListener("popstate", restoreFromUrl);
    return () => window.removeEventListener("popstate", restoreFromUrl);
  }, []);

  const workspaces = session?.workspaces || [];
  const pharmacyId = session?.pharmacyId ?? workspaces[0]?.pharmacy_id ?? null;

  const refreshDashboard = async (
    activeSession,
    selectedPharmacyId,
    selectedPeriod = period,
  ) => {
    if (!activeSession?.access || !selectedPharmacyId) return;
    setLoading(true);
    setError("");
    const requestOptions = {
      token: activeSession.access,
      pharmacyId: selectedPharmacyId,
    };
    const responses = await Promise.allSettled([
      apiRequest("/api/workspaces/current/", requestOptions),
      apiRequest(
        `/api/workspaces/report/?days=${selectedPeriod}`,
        requestOptions,
      ),
      apiRequest("/api/orders/", requestOptions),
      apiRequest("/api/catalog/medications/", requestOptions),
    ]);

    const [workspaceResult, reportResult, ordersResult, productsResult] =
      responses;
    if (workspaceResult.status === "fulfilled")
      setWorkspace(workspaceResult.value);
    if (reportResult.status === "fulfilled") setReport(reportResult.value);
    else setReport(null);
    if (ordersResult.status === "fulfilled")
      setOrders(unwrapList(ordersResult.value).slice(0, 5));
    else setOrders([]);
    if (productsResult.status === "fulfilled") {
      setProductCount(
        productsResult.value?.count ?? unwrapList(productsResult.value).length,
      );
    } else setProductCount(null);
    if (workspaceResult.status === "rejected") {
      setError(workspaceResult.reason.message);
      if ([401, 403].includes(workspaceResult.reason.status)) handleLogout();
    } else if (
      [reportResult, ordersResult, productsResult].every(
        (result) => result.status === "rejected",
      )
    ) {
      setError("Workspace loaded, but dashboard data could not be retrieved.");
    }
    setLoading(false);
  };

  useEffect(() => {
    if (!session?.access) {
      setLoading(false);
      return;
    }
    if (session.user?.role === "WORKSPACE_USER" && !operationalMode) {
      setLoading(false);
      return;
    }
    if (!pharmacyId) {
      setLoading(false);
      return;
    }
    refreshDashboard(session, pharmacyId, period);
    // refresh only when the authenticated workspace or reporting period changes
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [session?.access, pharmacyId, period, operationalMode]);

  const chart = useMemo(
    () => buildChart(report?.daily_revenue || []),
    [report],
  );

  async function handleLogin(credentials) {
    setLoginError("");
    try {
      const result = await apiRequest("/api/auth/token/", {
        method: "POST",
        body: JSON.stringify(credentials),
      });
      const nextSession = {
        access: result.access,
        refresh: result.refresh,
        user: result.user,
        workspaces: result.workspaces || [],
        pharmacyId: result.workspaces?.[0]?.pharmacy_id || null,
      };
      saveSession(nextSession);
      setSession(nextSession);
      setOperationalMode(false);
      window.history.replaceState({}, "", "/dashboard?section=overview");
    } catch (requestError) {
      setLoginError(requestError.message);
    }
  }

  function handleLogout() {
    clearSession();
    window.location.assign("/");
  }

  function changeWorkspace(value) {
    const selectedId = Number(value);
    const nextSession = { ...session, pharmacyId: selectedId };
    saveSession(nextSession);
    setSession(nextSession);
    const url = new URL(
      dashboardUrl(activePage, selectedId),
      window.location.origin,
    );
    if (operationalMode) url.searchParams.set("mode", "pharmacy");
    window.history.replaceState({}, "", `${url.pathname}${url.search}`);
  }

  const selectPage = (page, selectedPharmacyId = pharmacyId) => {
    setActivePage(page);
    setMenuOpen(false);
    const url = new URL(
      dashboardUrl(page, selectedPharmacyId),
      window.location.origin,
    );
    if (operationalMode) url.searchParams.set("mode", "pharmacy");
    window.history.pushState({}, "", `${url.pathname}${url.search}`);
  };

  if (!session?.access)
    return <LoginScreen onLogin={handleLogin} error={loginError} />;
  if (creatingPharmacy)
    return (
      <OwnerPharmacySetup
        onBack={() => setCreatingPharmacy(false)}
        onLogout={handleLogout}
        onCreated={(pharmacy) => {
          const nextSession = {
            ...session,
            workspaces: [
              ...(session.workspaces || []),
              {
                pharmacy_id: pharmacy.id,
                pharmacy_name: pharmacy.name,
                pharmacy_slug: pharmacy.slug,
                role: "OWNER",
                status: pharmacy.status,
              },
            ],
            pharmacyId: pharmacy.id,
          };
          saveSession(nextSession);
          setSession(nextSession);
          setWorkspace(null);
          setCreatingPharmacy(false);
          setActivePage("Storefront");
          setOperationalMode(true);
          const url = new URL(
            dashboardUrl("Storefront", pharmacy.id),
            window.location.origin,
          );
          url.searchParams.set("mode", "pharmacy");
          window.history.replaceState({}, "", `${url.pathname}${url.search}`);
        }}
      />
    );

  if (session.user?.role === "WORKSPACE_USER" && !operationalMode)
    return (
      <OwnerWorkspace
        session={session}
        onCreatePharmacy={() => setCreatingPharmacy(true)}
        onManageStore={(id, page = "Overview") => {
          changeWorkspace(id);
          setActivePage(page);
          setOperationalMode(true);
          const url = new URL(dashboardUrl(page, id), window.location.origin);
          url.searchParams.set("mode", "pharmacy");
          window.history.pushState({}, "", `${url.pathname}${url.search}`);
        }}
        onAccountUpdate={(user) => {
          const next = { ...session, user };
          saveSession(next);
          setSession(next);
        }}
        onLogout={handleLogout}
      />
    );

  const returnToOwnerWorkspace = () => {
    setOperationalMode(false);
    setActivePage("My pharmacies");
    window.history.pushState({}, "", "/dashboard?section=overview");
  };

  if (
    activePage === "My pharmacies" ||
    (!pharmacyId && !session.user?.is_platform_admin)
  ) {
    return (
      <WorkspaceHome
        session={session}
        onCreate={() => setCreatingPharmacy(true)}
        onSelect={(id) => {
          changeWorkspace(id);
          selectPage("Overview", id);
        }}
        onLogout={handleLogout}
      />
    );
  }

  const ownerName = getName(session.user);
  const money = (amount) =>
    formatCurrency(amount, workspace?.settings?.currency || "KES");
  const dateLabel = new Intl.DateTimeFormat(undefined, {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  })
    .format(new Date())
    .toUpperCase();
  const storefrontUrl = workspace?.slug
    ? workspace.custom_domain
      ? `https://${workspace.custom_domain}`
      : `/store/${workspace.slug}`
    : undefined;

  const metrics = [
    {
      label: "Paid sales",
      value: report ? money(Number(report.paid_revenue)) : "—",
      note: `Last ${period} days`,
      icon: CreditCard,
    },
    {
      label: "Orders",
      value: report ? report.order_count : "—",
      note: report
        ? `${report.pending_order_count} awaiting action`
        : `Last ${period} days`,
      icon: ClipboardList,
    },
    {
      label: "Active customers",
      value: report ? report.customer_count : "—",
      note: "Across this pharmacy",
      icon: Users,
    },
    {
      label: "Low stock batches",
      value: report ? report.low_stock_batch_count : "—",
      note: "Review inventory",
      icon: PackageSearch,
      attention: true,
    },
  ];

  if (activePage !== "Overview") {
    return (
      <WorkspaceModule
        page={activePage}
        onBack={() =>
          session.user?.role === "WORKSPACE_USER"
            ? returnToOwnerWorkspace()
            : selectPage("Overview")
        }
        onPageChange={selectPage}
        onLogout={handleLogout}
      />
    );
  }

  return (
    <div className="app-shell">
      {menuOpen && (
        <button
          className="scrim"
          aria-label="Close menu"
          onClick={() => setMenuOpen(false)}
        />
      )}
      <aside className={`sidebar ${menuOpen ? "sidebar-open" : ""}`}>
        <a
          className="brand"
          href="#overview"
          onClick={() => selectPage("Overview")}
        >
          <span className="brand-mark">
            <Activity size={21} strokeWidth={2.6} />
          </span>
          <span>
            pharmora<span className="brand-dot">.</span>
          </span>
        </a>

        {workspaces.length > 1 ? (
          <label className="workspace-switcher workspace-select-wrap">
            <span className="workspace-avatar">
              <Building2 size={18} />
            </span>
            <select
              className="workspace-select"
              value={pharmacyId || ""}
              onChange={(event) => changeWorkspace(event.target.value)}
              aria-label="Select pharmacy workspace"
            >
              {workspaces.map((item) => (
                <option key={item.pharmacy_id} value={item.pharmacy_id}>
                  {item.pharmacy_name}
                </option>
              ))}
            </select>
            <ChevronDown size={16} className="muted-icon" />
          </label>
        ) : (
          <div className="workspace-switcher">
            <span className="workspace-avatar">
              <Building2 size={18} />
            </span>
            <span className="workspace-copy">
              <strong>
                {workspace?.name ||
                  workspaces[0]?.pharmacy_name ||
                  "Pharmacy workspace"}
              </strong>
              <small>Pharmacy workspace</small>
            </span>
          </div>
        )}

        <div className="nav-label">WORKSPACE</div>
        <nav className="main-nav" aria-label="Main navigation">
          {session.user?.role === "WORKSPACE_USER" && (
            <button className="nav-item" onClick={returnToOwnerWorkspace}>
              <LayoutDashboard size={19} strokeWidth={1.8} />
              <span>Owner workspace</span>
            </button>
          )}
          {navigation.map(({ label, icon: Icon }) => (
            <button
              key={label}
              className={`nav-item ${activePage === label ? "nav-active" : ""}`}
              onClick={() => selectPage(label)}
            >
              <Icon size={19} strokeWidth={1.8} />
              <span>{label}</span>
              {label === "Products" && productCount !== null && (
                <span className="nav-badge">{productCount}</span>
              )}
              {label === "Orders" && report?.pending_order_count > 0 && (
                <span className="nav-badge nav-badge-alert">
                  {report.pending_order_count}
                </span>
              )}
            </button>
          ))}
        </nav>

        <div className="nav-label tools-label">PREFERENCES</div>
        <nav className="main-nav" aria-label="Preferences">
          <button
            className={`nav-item ${activePage === "Storefront" ? "nav-active" : ""}`}
            onClick={() => selectPage("Storefront")}
          >
            <Building2 size={19} strokeWidth={1.8} />
            <span>Storefront</span>
            {workspace?.storefront_enabled && (
              <span className="published-dot" title="Storefront published" />
            )}
          </button>
          <button
            className={`nav-item ${activePage === "Settings" ? "nav-active" : ""}`}
            onClick={() => selectPage("Settings")}
          >
            <Settings2 size={19} strokeWidth={1.8} />
            <span>Settings</span>
          </button>
        </nav>

        <div className="sidebar-bottom">
          <div className="help-card">
            <span className="help-icon">
              <CircleHelp size={18} />
            </span>
            <strong>Need a hand?</strong>
            <p>
              Contact your Pharmora support team for help with your workspace.
            </p>
          </div>
          <button
            className="profile-button"
            onClick={handleLogout}
            title="Sign out"
          >
            <span className="profile-avatar">{initials(session.user)}</span>
            <span className="profile-copy">
              <strong>{ownerName}</strong>
              <small>{session.user?.role || "Workspace user"}</small>
            </span>
            <LogOut size={16} className="muted-icon" />
          </button>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <button
            className="mobile-menu icon-button"
            aria-label="Open navigation"
            onClick={() => setMenuOpen(true)}
          >
            <Menu size={20} />
          </button>
          <div className="breadcrumbs">
            <span>Workspace</span>
            <span className="crumb-slash">/</span>
            <strong>{activePage}</strong>
          </div>
          <div className="topbar-actions">
            <button
              className="search-trigger"
              onClick={() => selectPage("Products")}
            >
              <Search size={17} />
              <span>Search products</span>
              <kbd>/</kbd>
            </button>
            <button
              className="icon-button notification-button"
              aria-label="Notifications"
            >
              <Bell size={19} />
            </button>
            <span className="topbar-divider" />
            <button
              className="top-profile"
              onClick={handleLogout}
              title="Sign out"
            >
              <span className="profile-avatar small-avatar">
                {initials(session.user)}
              </span>
              <ChevronDown size={15} />
            </button>
            <button className="dashboard-signout-button" onClick={handleLogout}>
              <LogOut size={15} />
              <span>Sign out</span>
            </button>
          </div>
        </header>

        <div className="page-content">
          <section className="welcome-row">
            <div>
              <div className="eyebrow">
                <span className="live-dot" /> {dateLabel}
              </div>
              <h1>
                {activePage === "Overview"
                  ? `Welcome, ${ownerName}`
                  : activePage}
                <span className="wave">
                  {activePage === "Overview" ? " 👋" : ""}
                </span>
              </h1>
              <p className="page-subtitle">
                {workspace?.name || "Your pharmacy"} · {workspace?.city || ""}
              </p>
            </div>
            <div className="welcome-actions">
              {storefrontUrl && (
                <a
                  className="outline-button"
                  href={storefrontUrl}
                  target="_blank"
                  rel="noreferrer"
                >
                  <ArrowUpRight size={16} /> View storefront
                </a>
              )}
              <button
                className="primary-button"
                onClick={() => selectPage("Products")}
              >
                <Plus size={17} /> Add product
              </button>
            </div>
          </section>

          {error && (
            <div className="api-error" role="alert">
              {error}
              <button onClick={() => refreshDashboard(session, pharmacyId)}>
                Retry
              </button>
            </div>
          )}

          <section className="metric-grid" aria-label="Business summary">
            {metrics.map(({ label, value, note, icon: Icon, attention }) => (
              <article className="metric-card" key={label}>
                <div className="metric-top">
                  <span>{label}</span>
                  <span className="metric-icon">
                    <Icon size={18} strokeWidth={1.8} />
                  </span>
                </div>
                <div className="metric-value">{loading ? "…" : value}</div>
                <div
                  className={`metric-change ${attention ? "metric-attention" : ""}`}
                >
                  <span>{note}</span>
                </div>
              </article>
            ))}
          </section>

          <section className="insight-grid">
            <article className="panel sales-panel">
              <div className="panel-heading">
                <div>
                  <h2>Sales overview</h2>
                  <p>Paid revenue for this pharmacy workspace</p>
                </div>
                <select
                  value={period}
                  onChange={(event) => setPeriod(Number(event.target.value))}
                  aria-label="Sales reporting period"
                >
                  <option value={7}>Last 7 days</option>
                  <option value={30}>Last 30 days</option>
                  <option value={90}>Last 90 days</option>
                </select>
              </div>
              <div className="sales-summary">
                <strong>
                  {report
                    ? money(Number(report.paid_revenue))
                    : loading
                      ? "Loading…"
                      : "—"}
                </strong>
                <span className="sales-compare">
                  {report
                    ? `${report.paid_payment_count} completed payments`
                    : ""}
                </span>
              </div>
              <SalesChart entries={chart} days={period} money={money} />
            </article>

            <article className="panel activity-panel">
              <div className="panel-heading">
                <div>
                  <h2>Best-selling products</h2>
                  <p>Based on completed workspace orders</p>
                </div>
                <PackageSearch size={18} className="muted-icon" />
              </div>
              <div className="activity-list">
                {report?.best_sellers?.length ? (
                  report.best_sellers.slice(0, 4).map((product) => (
                    <div className="activity-item" key={product.medication_id}>
                      <span className="activity-icon mint">
                        <ShoppingBag size={16} />
                      </span>
                      <div className="activity-copy">
                        <strong>{product.medication__name}</strong>
                        <span>
                          {product.quantity_sold} units ·{" "}
                          {money(Number(product.sales_amount))}
                        </span>
                      </div>
                    </div>
                  ))
                ) : (
                  <EmptyMessage
                    loading={loading}
                    text="No product sales in this period."
                  />
                )}
              </div>
              <button
                className="text-link"
                onClick={() => selectPage("Products")}
              >
                Manage products <ArrowRight size={15} />
              </button>
            </article>
          </section>

          <section className="panel orders-panel">
            <div className="orders-heading">
              <div>
                <h2>Recent orders</h2>
                <p>Orders received by {workspace?.name || "your pharmacy"}</p>
              </div>
              <div className="orders-tools">
                <button
                  className="filter-button"
                  onClick={() => selectPage("Orders")}
                >
                  <span className="filter-dot" /> All orders{" "}
                  <ChevronDown size={15} />
                </button>
                <button
                  className="text-link desktop-link"
                  onClick={() => selectPage("Orders")}
                >
                  View all orders <ArrowRight size={15} />
                </button>
              </div>
            </div>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>ORDER</th>
                    <th>CUSTOMER</th>
                    <th>DATE</th>
                    <th>AMOUNT</th>
                    <th>STATUS</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {orders.map((order) => (
                    <tr key={order.id}>
                      <td>
                        <strong className="order-id">
                          {order.order_number}
                        </strong>
                        <small>{order.items?.length || 0} items</small>
                      </td>
                      <td>
                        <div className="customer-cell">
                          <span className="customer-avatar">
                            {nameInitials(
                              order.customer_name || "Walk-in customer",
                            )}
                          </span>
                          <strong>
                            {order.customer_name || "Walk-in customer"}
                          </strong>
                        </div>
                      </td>
                      <td className="date-cell">
                        {formatDate(order.created_at)}
                      </td>
                      <td className="amount-cell">
                        {money(Number(order.total_amount))}
                      </td>
                      <td>
                        <OrderStatus status={order.status} />
                      </td>
                      <td>
                        <button
                          className="row-more"
                          aria-label={`Open order ${order.order_number}`}
                          onClick={() => selectPage("Orders")}
                        >
                          <ArrowRight size={15} />
                        </button>
                      </td>
                    </tr>
                  ))}
                  {!loading && orders.length === 0 && (
                    <tr>
                      <td colSpan="6">
                        <EmptyMessage text="No orders have been recorded yet." />
                      </td>
                    </tr>
                  )}
                  {loading && orders.length === 0 && (
                    <tr>
                      <td colSpan="6">Loading orders…</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
            <button
              className="text-link mobile-orders-link"
              onClick={() => selectPage("Orders")}
            >
              View all orders <ArrowRight size={15} />
            </button>
          </section>

          <footer className="page-footer">
            <span>© {new Date().getFullYear()} Pharmora</span>
            <span>
              <i className="live-dot" />{" "}
              {workspace?.status === "ACTIVE"
                ? "Workspace active"
                : loading
                  ? "Connecting to workspace"
                  : workspace?.status || "Workspace status unavailable"}
            </span>
          </footer>
        </div>
      </main>
    </div>
  );
}

function WorkspaceHome({ session, onCreate, onSelect, onLogout }) {
  const workspaces = session.workspaces || [];
  const [stats, setStats] = useState({});
  const [loading, setLoading] = useState(workspaces.length > 0);

  useEffect(() => {
    let current = true;
    if (!workspaces.length) {
      setLoading(false);
      return () => {
        current = false;
      };
    }
    setLoading(true);
    Promise.all(
      workspaces.map(async (item) => {
        try {
          const report = await apiRequest("/api/workspaces/report/?days=30", {
            token: session.access,
            pharmacyId: item.pharmacy_id,
          });
          return [item.pharmacy_id, report];
        } catch {
          return [item.pharmacy_id, null];
        }
      }),
    )
      .then((entries) => {
        if (current) setStats(Object.fromEntries(entries));
      })
      .finally(() => {
        if (current) setLoading(false);
      });
    return () => {
      current = false;
    };
  }, [session.access, workspaces.length]);

  return (
    <main className="workspace-home">
      <header className="workspace-home-header">
        <a className="brand" href="/">
          <span className="brand-mark">
            <Activity size={21} />
          </span>
          <span>
            pharmora<span className="brand-dot">.</span>
          </span>
        </a>
        <button className="outline-button" onClick={onLogout}>
          <LogOut size={15} /> Sign out
        </button>
      </header>
      <section className="workspace-home-content">
        <div className="workspace-home-title">
          <div>
            <span className="hero-kicker">YOUR PHARMORA ACCOUNT</span>
            <h1>Your workspace</h1>
            <p>
              Manage your pharmacies and open a store workspace whenever you
              need it.
            </p>
          </div>
          <button className="primary-button" onClick={onCreate}>
            <Plus size={17} /> Create Pharmacy
          </button>
        </div>
        {workspaces.length === 0 ? (
          <section className="workspace-empty">
            <span className="workspace-empty-icon">
              <Building2 size={27} />
            </span>
            <h2>Your pharmacy workspace starts here</h2>
            <p>
              You’re signed in. Create a pharmacy when you’re ready, or come
              back later. Your account works independently of any pharmacy.
            </p>
            <button className="primary-button" onClick={onCreate}>
              <Plus size={17} /> Create your first pharmacy
            </button>
          </section>
        ) : (
          <section className="workspace-card-grid" aria-label="Your pharmacies">
            {workspaces.map((item) => {
              const report = stats[item.pharmacy_id];
              return (
                <article className="workspace-home-card" key={item.pharmacy_id}>
                  <div className="workspace-card-top">
                    <span className="workspace-avatar">
                      <Building2 size={19} />
                    </span>
                    <span
                      className={`workspace-status ${item.status === "ACTIVE" ? "is-active" : ""}`}
                    >
                      {item.status || "Workspace"}
                    </span>
                  </div>
                  <h2>{item.pharmacy_name}</h2>
                  <p className="workspace-card-meta">
                    {item.role} ·{" "}
                    {item.pharmacy_slug
                      ? `pharmora.app/${item.pharmacy_slug}`
                      : "Pharmacy workspace"}
                  </p>
                  <div className="workspace-card-stats">
                    <div>
                      <small>Paid sales · 30 days</small>
                      <strong>
                        {report
                          ? formatCurrency(Number(report.paid_revenue))
                          : loading
                            ? "Loading…"
                            : "—"}
                      </strong>
                    </div>
                    <div>
                      <small>Orders · 30 days</small>
                      <strong>
                        {report
                          ? report.order_count
                          : loading
                            ? "Loading…"
                            : "—"}
                      </strong>
                    </div>
                  </div>
                  <button
                    className="primary-button workspace-open-button"
                    onClick={() => onSelect(item.pharmacy_id)}
                  >
                    Open workspace <ArrowRight size={16} />
                  </button>
                </article>
              );
            })}
          </section>
        )}
      </section>
    </main>
  );
}

function LoginScreen({ onLogin, error }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setSubmitting(true);
    await onLogin({ email, password });
    setSubmitting(false);
  }

  return (
    <main className="login-screen">
      <form className="login-card" onSubmit={submit}>
        <a className="brand login-brand" href="#login">
          <span className="brand-mark">
            <Activity size={21} strokeWidth={2.6} />
          </span>
          <span>
            pharmora<span className="brand-dot">.</span>
          </span>
        </a>
        <h1>Sign in to your Pharmora account</h1>
        <p>
          Sign in to manage your pharmacy or continue setting up your owner
          account.
        </p>
        {error && (
          <div className="api-error" role="alert">
            {error}
          </div>
        )}
        <label>
          Email address
          <input
            type="email"
            autoComplete="username"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            required
          />
        </label>
        <label>
          Password
          <input
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            required
          />
        </label>
        <button className="primary-button login-submit" disabled={submitting}>
          {submitting ? "Signing in…" : "Sign in"}
        </button>
        <small>
          New to Pharmora? <a href="/signup">Create an owner account</a>
        </small>
      </form>
    </main>
  );
}

function OwnerPharmacySetup({ onCreated, onBack, onLogout }) {
  const session = readSession();
  const [step, setStep] = useState(0);
  const [selectedTemplate, setSelectedTemplate] = useState("professional");
  const [form, setForm] = useState({
    name: "",
    license_number: "",
    email: "",
    phone_number: "",
    address: "",
    city: "",
    county: "",
    storefront_tagline: "Your health, our priority.",
    storefront_description:
      "Shop trusted pharmacy essentials and get the care you need, close to home.",
    storefront_primary_color: "#087F5B",
    storefront_accent_color: "#D1FAE5",
    storefront_theme: "professional",
    storefront_delivery_enabled: true,
    storefront_pickup_enabled: true,
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const update = (key, value) =>
    setForm((current) => ({ ...current, [key]: value }));

  const templates = [
    {
      id: "professional",
      name: "Professional pharmacy",
      description: "A clean emerald storefront with familiar, easy-to-use shopping.",
      primary: "#087F5B",
      accent: "#D1FAE5",
      theme: "professional",
      tagline: "Your health, our priority.",
      storefrontDescription:
        "Shop trusted pharmacy essentials and get the care you need, close to home.",
    },
    {
      id: "luxury",
      name: "Luxury wellness",
      description: "An editorial forest-and-gold look for a premium wellness brand.",
      primary: "#163D32",
      accent: "#C5A46D",
      theme: "luxury",
      tagline: "Thoughtfully selected for your wellbeing",
      storefrontDescription:
        "Discover carefully selected healthcare and wellness essentials from your trusted pharmacy.",
    },
    {
      id: "clinical-care",
      name: "Clinical care",
      description: "A clear, reassuring storefront centered on pharmacy services and prescriptions.",
      primary: "#1976D2",
      accent: "#14B8A6",
      theme: "clinical_care",
      tagline: "Healthcare you can trust, care you deserve.",
      storefrontDescription:
        "Explore healthcare essentials, submit prescriptions securely, and contact your pharmacy team for support.",
    },
    {
      id: "digital-pharmacy",
      name: "Digital pharmacy",
      description: "A contemporary teal-and-violet experience for connected pharmacy services.",
      primary: "#0F9D9A",
      accent: "#8B5CF6",
      theme: "digital_pharmacy",
      tagline: "Healthcare, reimagined for you.",
      storefrontDescription:
        "Discover healthcare essentials, manage prescriptions, and order with convenient digital pharmacy services.",
    },
    {
      id: "community",
      name: "Community care",
      description: "Warm and welcoming for your neighborhood.",
      primary: "#176B57",
      accent: "#F3B33D",
      theme: "care",
      tagline: "Care close to home",
      storefrontDescription:
        "Trusted pharmacy care and everyday essentials, right in your neighborhood.",
    },
    {
      id: "modern",
      name: "Modern wellness",
      description: "A crisp, contemporary look for your store.",
      primary: "#2457A6",
      accent: "#F1A64A",
      theme: "wellness",
      tagline: "Feel well, every day",
      storefrontDescription:
        "Explore trusted health essentials and pharmacy care, made simple.",
    },
    {
      id: "family",
      name: "Family pharmacy",
      description: "Friendly colors and a personal feel.",
      primary: "#7951A6",
      accent: "#E6A7B9",
      theme: "clinical",
      tagline: "Here for your whole family",
      storefrontDescription:
        "Thoughtful pharmacy services and everyday essentials for every generation.",
    },
    {
      id: "custom",
      name: "Start from scratch",
      description: "Choose your own colors and storefront message.",
      primary: "#087F5B",
      accent: "#D1FAE5",
      theme: "simple",
      tagline: "",
      storefrontDescription: "",
    },
  ];

  function chooseTemplate(template) {
    setSelectedTemplate(template.id);
    setForm((current) => ({
      ...current,
      storefront_primary_color: template.primary,
      storefront_accent_color: template.accent,
      storefront_theme: template.theme,
      storefront_tagline: template.tagline,
      storefront_description: template.storefrontDescription,
    }));
    setError("");
  }

  function continueToNextStep(event) {
    event.preventDefault();
    const formElement = event.currentTarget;
    if (!formElement.reportValidity()) return;
    setError("");
    setStep((current) => current + 1);
  }

  async function submit(event) {
    event.preventDefault();
    const missingFields = [
      ["name", "pharmacy name"],
      ["license_number", "license number"],
      ["phone_number", "phone number"],
      ["address", "street address"],
      ["city", "city"],
    ].filter(([key]) => !form[key].trim());
    if (missingFields.length) {
      setStep(1);
      setError(
        `Please complete your ${missingFields[0][1]} before creating the pharmacy.`,
      );
      return;
    }
    setBusy(true);
    setError("");
    try {
      const pharmacy = await apiRequest("/api/auth/pharmacies/", {
        token: session.access,
        body: JSON.stringify(form),
        method: "POST",
      });
      onCreated(pharmacy);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  const activeTemplate =
    templates.find((template) => template.id === selectedTemplate) ||
    templates[0];
  const stepTitles = [
    "Choose a template",
    "Pharmacy details",
    "Customize store",
  ];

  return (
    <main className="login-screen owner-setup-screen">
      <section className="owner-pharmacy-setup owner-setup-wizard">
        <div className="owner-setup-topline">
          <a className="brand login-brand" href="/">
            <span className="brand-mark">
              <Activity size={21} />
            </span>
            <span>
              pharmora<span className="brand-dot">.</span>
            </span>
          </a>
          <div className="owner-setup-header-actions">
            <button
              type="button"
              className="owner-setup-signout"
              onClick={onBack}
            >
              Back to workspace
            </button>
            <button
              type="button"
              className="owner-setup-logout"
              onClick={onLogout}
            >
              <LogOut size={14} /> Sign out
            </button>
          </div>
        </div>
        <div className="owner-setup-heading">
          <span className="hero-kicker">CREATE A WORKSPACE</span>
          <h1>Make this pharmacy yours</h1>
          <p>
            Start with a ready-made storefront, add your pharmacy details, then
            tailor the look before you launch.
          </p>
        </div>
        <nav className="owner-setup-steps" aria-label="Pharmacy setup steps">
          {stepTitles.map((title, index) => (
            <div
              className={`owner-setup-step ${step === index ? "active" : ""} ${step > index ? "complete" : ""}`}
              key={title}
              aria-current={step === index ? "step" : undefined}
            >
              <span>{step > index ? <Check size={14} /> : index + 1}</span>
              <b>{title}</b>
            </div>
          ))}
        </nav>
        <form
          className="owner-setup-form"
          onSubmit={step === 2 ? submit : continueToNextStep}
        >
          {step === 0 && (
            <section className="owner-setup-step-content">
              <div className="owner-setup-section-heading">
                <div>
                  <span className="owner-setup-eyebrow">
                    YOUR STARTING POINT
                  </span>
                  <h2>Choose a storefront template</h2>
                  <p>You can change the colors and copy in the next step.</p>
                </div>
                <LayoutTemplate size={21} />
              </div>
              <div className="owner-template-grid">
                {templates.map((template) => (
                  <button
                    type="button"
                    key={template.id}
                    className={`owner-template-card ${selectedTemplate === template.id ? "selected" : ""}`}
                    onClick={() => chooseTemplate(template)}
                    aria-pressed={selectedTemplate === template.id}
                  >
                    <span
                      className={`owner-template-preview owner-template-preview-${template.theme}`}
                      style={{
                        "--template-primary": template.primary,
                        "--template-accent": template.accent,
                      }}
                    >
                      <i />
                      <i />
                      <i />
                      <span />
                      <b />
                      <small />
                    </span>
                    <span className="owner-template-card-copy">
                      <b>{template.name}</b>
                      <small>{template.description}</small>
                    </span>
                    {selectedTemplate === template.id && (
                      <span className="owner-template-selected">
                        <Check size={13} />
                      </span>
                    )}
                  </button>
                ))}
              </div>
              {error && (
                <div className="api-error" role="alert">
                  {error}
                </div>
              )}
              <div className="owner-setup-actions">
                <span>Step 1 of 3</span>
                <button className="primary-button" type="submit">
                  Add pharmacy details <ArrowRight size={16} />
                </button>
              </div>
            </section>
          )}

          {step === 1 && (
            <section className="owner-setup-step-content">
              <div className="owner-setup-section-heading">
                <div>
                  <span className="owner-setup-eyebrow">
                    PHARMACY INFORMATION
                  </span>
                  <h2>Tell us about your pharmacy</h2>
                  <p>
                    These details identify your workspace and help customers
                    find you.
                  </p>
                </div>
              </div>
              <div className="owner-setup-fields">
                <label>
                  Pharmacy name
                  <input
                    required
                    value={form.name}
                    onChange={(event) => update("name", event.target.value)}
                  />
                </label>
                <label>
                  License number
                  <input
                    required
                    value={form.license_number}
                    onChange={(event) =>
                      update("license_number", event.target.value)
                    }
                  />
                </label>
                <label>
                  Pharmacy email{" "}
                  <span className="optional-label">Optional</span>
                  <input
                    type="email"
                    value={form.email}
                    onChange={(event) => update("email", event.target.value)}
                  />
                </label>
                <label>
                  Pharmacy phone
                  <input
                    required
                    value={form.phone_number}
                    onChange={(event) =>
                      update("phone_number", event.target.value)
                    }
                  />
                </label>
                <label className="owner-field-wide">
                  Street address
                  <input
                    required
                    value={form.address}
                    onChange={(event) => update("address", event.target.value)}
                  />
                </label>
                <label>
                  City
                  <input
                    required
                    value={form.city}
                    onChange={(event) => update("city", event.target.value)}
                  />
                </label>
                <label>
                  County <span className="optional-label">Optional</span>
                  <input
                    value={form.county}
                    onChange={(event) => update("county", event.target.value)}
                  />
                </label>
              </div>
              {error && (
                <div className="api-error" role="alert">
                  {error}
                </div>
              )}
              <div className="owner-setup-actions">
                <button
                  type="button"
                  className="outline-button"
                  onClick={() => {
                    setError("");
                    setStep(0);
                  }}
                >
                  Back
                </button>
                <span>Step 2 of 3</span>
                <button className="primary-button" type="submit">
                  Customize storefront <ArrowRight size={16} />
                </button>
              </div>
            </section>
          )}

          {step === 2 && (
            <section className="owner-setup-step-content">
              <div className="owner-setup-section-heading">
                <div>
                  <span className="owner-setup-eyebrow">YOUR STOREFRONT</span>
                  <h2>Make it feel like yours</h2>
                  <p>
                    Adjust your template and choose how customers can order.
                  </p>
                </div>
                <Palette size={21} />
              </div>
              <div className="owner-setup-customize-grid">
                <div className="owner-setup-customize-fields">
                  <div className="owner-setup-selected-template">
                    <span
                      className="owner-template-mini"
                      style={{ background: activeTemplate.primary }}
                    />
                    <span>
                      <b>{activeTemplate.name}</b>
                      <small>Template applied — customize it below</small>
                    </span>
                    <button type="button" onClick={() => setStep(0)}>
                      Change
                    </button>
                  </div>
                  <label className="owner-setup-input-label">
                    Store tagline{" "}
                    <span className="optional-label">Optional</span>
                    <input
                      maxLength={180}
                      value={form.storefront_tagline}
                      onChange={(event) =>
                        update("storefront_tagline", event.target.value)
                      }
                      placeholder="A short welcome for your customers"
                    />
                  </label>
                  <label className="owner-setup-input-label">
                    Store description{" "}
                    <span className="optional-label">Optional</span>
                    <textarea
                      rows={3}
                      value={form.storefront_description}
                      onChange={(event) =>
                        update("storefront_description", event.target.value)
                      }
                      placeholder="Tell customers what makes your pharmacy special"
                    />
                  </label>
                  <div className="owner-setup-color-fields">
                    <label className="owner-setup-color-label">
                      Primary color
                      <input
                        type="color"
                        value={form.storefront_primary_color}
                        onChange={(event) =>
                          update("storefront_primary_color", event.target.value)
                        }
                      />
                      <span>{form.storefront_primary_color}</span>
                    </label>
                    <label className="owner-setup-color-label">
                      Accent color
                      <input
                        type="color"
                        value={form.storefront_accent_color}
                        onChange={(event) =>
                          update("storefront_accent_color", event.target.value)
                        }
                      />
                      <span>{form.storefront_accent_color}</span>
                    </label>
                  </div>
                  <div className="owner-setup-fulfillment">
                    <b>Order options</b>
                    <label>
                      <input
                        type="checkbox"
                        checked={form.storefront_pickup_enabled}
                        onChange={(event) =>
                          update(
                            "storefront_pickup_enabled",
                            event.target.checked,
                          )
                        }
                      />{" "}
                      Customer pickup
                    </label>
                    <label>
                      <input
                        type="checkbox"
                        checked={form.storefront_delivery_enabled}
                        onChange={(event) =>
                          update(
                            "storefront_delivery_enabled",
                            event.target.checked,
                          )
                        }
                      />{" "}
                      Local delivery
                    </label>
                  </div>
                </div>
                <aside
                  className="owner-setup-preview-wrap"
                  aria-label="Storefront preview"
                >
                  <div className="owner-setup-preview-label">
                    <span>
                      <span className="owner-preview-live-dot" /> LIVE PREVIEW
                    </span>
                    <small>{form.city || "Your city"}</small>
                  </div>
                  <div
                    className="owner-setup-preview"
                    style={{
                      "--setup-primary": form.storefront_primary_color,
                      "--setup-accent": form.storefront_accent_color,
                    }}
                  >
                    <div className="owner-setup-preview-toolbar">
                      <i />
                      <i />
                      <i />
                      <span>
                        {form.name
                          ? form.name.toLowerCase().replace(/[^a-z0-9]+/g, "-")
                          : "your-pharmacy"}
                        .pharmora
                      </span>
                    </div>
                    <div className="owner-setup-preview-page">
                      <header>
                        <span>
                          {form.name.slice(0, 1).toUpperCase() || "P"}
                        </span>
                        <b>{form.name || "Your pharmacy"}</b>
                      </header>
                      <section>
                        <small>
                          {form.storefront_tagline ||
                            "YOUR LOCAL PHARMACY, ONLINE"}
                        </small>
                        <h3>
                          {form.name || "Care that comes closer to home."}
                        </h3>
                        <p>
                          {form.storefront_description ||
                            "Browse products and order for pickup or delivery."}
                        </p>
                        <b>
                          Explore our store <ArrowRight size={12} />
                        </b>
                      </section>
                      <footer>
                        <i />
                        <i />
                        <i />
                      </footer>
                    </div>
                  </div>
                  <p>
                    Your storefront will start with this look. You can update or
                    publish it any time.
                  </p>
                </aside>
              </div>
              {error && (
                <div className="api-error" role="alert">
                  {error}
                </div>
              )}
              <div className="owner-setup-actions">
                <button
                  type="button"
                  className="outline-button"
                  onClick={() => {
                    setError("");
                    setStep(1);
                  }}
                >
                  Back
                </button>
                <span>Step 3 of 3</span>
                <button className="primary-button" disabled={busy}>
                  {busy ? "Creating your workspace…" : "Create pharmacy"}{" "}
                  <ArrowRight size={16} />
                </button>
              </div>
            </section>
          )}
        </form>
        <p className="owner-setup-footnote">
          You can refine your storefront and manage publishing from your
          workspace at any time.
        </p>
      </section>
    </main>
  );
}

function buildChart(rows) {
  const data = rows.map((row) => ({
    day: row.day,
    amount: Number(row.amount) || 0,
  }));
  if (!data.length) return [];
  const max = Math.max(...data.map((row) => row.amount), 1);
  return data.map((row, index) => ({
    ...row,
    x: data.length === 1 ? 50 : (index / (data.length - 1)) * 100,
    y: 92 - (row.amount / max) * 82,
  }));
}

function SalesChart({ entries, days, money }) {
  if (!entries.length)
    return (
      <div className="chart-empty">
        No completed payments in the last {days} days.
      </div>
    );
  const points = entries.map(({ x, y }) => `${x * 7.2},${y * 1.75}`).join(" ");
  const area = `0,196 ${points} 720,196`;
  return (
    <div className="chart-wrap" aria-label="Daily paid revenue chart">
      <div className="chart-y-labels">
        <span>{money(Math.max(...entries.map(({ amount }) => amount)))}</span>
        <span>{money(0)}</span>
      </div>
      <div className="chart-main">
        <div className="chart-gridlines">
          <i />
          <i />
          <i />
          <i />
          <i />
        </div>
        <svg
          className="sales-chart"
          viewBox="0 0 720 196"
          preserveAspectRatio="none"
          role="img"
          aria-label="Daily paid revenue"
        >
          <defs>
            <linearGradient id="areaFill" x1="0" x2="0" y1="0" y2="1">
              <stop offset="0%" stopColor="#18846b" stopOpacity=".18" />
              <stop offset="100%" stopColor="#18846b" stopOpacity="0" />
            </linearGradient>
          </defs>
          <polygon points={area} fill="url(#areaFill)" />
          <polyline
            points={points}
            fill="none"
            stroke="#18846b"
            strokeWidth="3"
            vectorEffect="non-scaling-stroke"
          />
          {entries.map((entry) => (
            <circle
              key={entry.day}
              cx={entry.x * 7.2}
              cy={entry.y * 1.75}
              r="4"
              fill="#fff"
              stroke="#18846b"
              strokeWidth="2"
              vectorEffect="non-scaling-stroke"
            />
          ))}
        </svg>
        <div className="chart-x-labels">
          {entries.slice(-7).map((entry) => (
            <span key={entry.day}>
              {new Date(`${entry.day}T12:00:00`).toLocaleDateString(undefined, {
                weekday: "short",
                day: "numeric",
              })}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}

function EmptyMessage({ loading, text }) {
  return (
    <div className="empty-message">
      {loading ? "Loading workspace data…" : text}
    </div>
  );
}

function nameInitials(name) {
  return String(name)
    .split(/[\s@.]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0])
    .join("")
    .toUpperCase();
}

function formatDate(value) {
  if (!value) return "—";
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(new Date(value));
}

function OrderStatus({ status }) {
  const normalized = String(status || "").toLowerCase();
  const state =
    normalized === "completed" || normalized === "delivered"
      ? "complete"
      : normalized === "preparing" || normalized === "confirmed"
        ? "processing"
        : normalized.includes("delivery")
          ? "delivery"
          : "ready";
  const label = String(status || "Unknown")
    .toLowerCase()
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
  return (
    <span className={`status-pill status-${state}`}>
      <i />
      {label}
    </span>
  );
}

function MoreDots() {
  return (
    <span className="more-dots" aria-hidden="true">
      <i />
      <i />
      <i />
    </span>
  );
}

export default App;
