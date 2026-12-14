import { useEffect, useMemo, useState } from "react";
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  Bell,
  Building2,
  Check,
  CheckCircle2,
  ChevronDown,
  CircleHelp,
  CreditCard,
  ExternalLink,
  FileText,
  LayoutDashboard,
  LayoutTemplate,
  LogOut,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Plus,
  Settings,
  ShieldCheck,
  ShoppingBag,
  Store,
  TrendingUp,
  UserRound,
  X,
} from "lucide-react";
import { apiRequest } from "./api.js";
import StorefrontTemplateGallery from "./StorefrontTemplateGallery.jsx";
import "./owner-workspace.css";

const sections = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "pharmacies", label: "My Pharmacies", icon: Building2 },
  { id: "templates", label: "Storefront Templates", icon: LayoutTemplate },
  { id: "orders", label: "Orders", icon: ShoppingBag },
  { id: "analytics", label: "Analytics", icon: TrendingUp },
  { id: "billing", label: "Subscriptions & Billing", icon: CreditCard },
  { id: "notifications", label: "Notifications", icon: Bell },
];

const profileSections = [
  { id: "help", label: "Help & Support", icon: CircleHelp },
  { id: "account", label: "Account Settings", icon: Settings },
];

const sectionNames = Object.fromEntries(
  [...sections, ...profileSections].map(({ id, label }) => [id, label]),
);
const unwrap = (payload) =>
  Array.isArray(payload) ? payload : payload?.results || [];
async function fetchAllPages(path, options) {
  let payload = await apiRequest(path, options);
  const results = [...unwrap(payload)];
  while (payload?.next) {
    const next = new URL(payload.next, window.location.origin);
    payload = await apiRequest(`${next.pathname}${next.search}`, options);
    results.push(...unwrap(payload));
  }
  return results;
}
const money = (amount, currency = "KES") => {
  try {
    return new Intl.NumberFormat(undefined, {
      style: "currency",
      currency,
      maximumFractionDigits: 0,
    }).format(Number(amount) || 0);
  } catch {
    return `${currency} ${Number(amount || 0).toLocaleString()}`;
  }
};
const dateTime = (value) =>
  value
    ? new Intl.DateTimeFormat(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      }).format(new Date(value))
    : "—";
const pageFromUrl = () => {
  const requested = new URLSearchParams(window.location.search).get("section");
  return sectionNames[requested] ? requested : "overview";
};

export default function OwnerWorkspace({
  session,
  onCreatePharmacy,
  onManageStore,
  onLogout,
  onAccountUpdate,
}) {
  const [section, setSection] = useState(pageFromUrl);
  const [data, setData] = useState({
    pharmacies: [],
    notifications: [],
    account: session.user,
    orders: [],
    reports: {},
    catalogCounts: {},
    profiles: {},
  });
  const [loading, setLoading] = useState(true);
  const [loadingMoreOrders, setLoadingMoreOrders] = useState(false);
  const [error, setError] = useState("");
  const [notificationError, setNotificationError] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [notice, setNotice] = useState("");

  const load = async () => {
    setLoading(true);
    setError("");
    setNotificationError("");
    try {
      const [membershipPayload, accountPayload, notificationPayload] =
        await Promise.all([
          fetchAllPages("/api/workspaces/mine/", { token: session.access }),
          apiRequest("/api/auth/me/", { token: session.access }),
          fetchAllPages("/api/notifications/", { token: session.access }).catch(
            (requestError) => {
              setNotificationError(requestError.message);
              return [];
            },
          ),
        ]);
      const memberships = membershipPayload;
      const pharmacyRows = await Promise.all(
        memberships.map(async (membership) => {
          const pharmacyId = membership.pharmacy_id;
          const headers = { token: session.access, pharmacyId };
          const [profile, report, orderPayload, catalogPayload] =
            await Promise.all([
              apiRequest("/api/workspaces/current/", headers).catch(() => null),
              apiRequest("/api/workspaces/report/?days=30", headers).catch(
                () => null,
              ),
              apiRequest("/api/orders/", headers).catch(() => null),
              apiRequest("/api/catalog/medications/", headers).catch(
                () => null,
              ),
            ]);
          return {
            membership,
            profile,
            report,
            orders: unwrap(orderPayload),
            orderCount: orderPayload
              ? (orderPayload.count ?? unwrap(orderPayload).length)
              : null,
            ordersAvailable: orderPayload !== null,
            orderNext: orderPayload?.next || null,
            catalogCount:
              catalogPayload?.count ?? unwrap(catalogPayload).length,
            pharmacyId,
          };
        }),
      );
      const pharmacies = pharmacyRows.map(({ membership, profile }) => ({
        ...membership,
        ...(profile || {}),
      }));
      const profiles = Object.fromEntries(
        pharmacyRows.map((item) => [item.pharmacyId, item.profile]),
      );
      const reports = Object.fromEntries(
        pharmacyRows.map((item) => [item.pharmacyId, item.report]),
      );
      const catalogCounts = Object.fromEntries(
        pharmacyRows.map((item) => [item.pharmacyId, item.catalogCount]),
      );
      const orderNextPages = Object.fromEntries(
        pharmacyRows.map((item) => [item.pharmacyId, item.orderNext]),
      );
      const orders = pharmacyRows
        .flatMap((item) =>
          item.orders.map((order) => ({
            ...order,
            pharmacyName: item.profile?.name || item.membership.pharmacy_name,
            pharmacyId: item.pharmacyId,
          })),
        )
        .sort((a, b) => new Date(b.created_at) - new Date(a.created_at));
      const orderCountAvailable = pharmacyRows.every(
        (item) => item.ordersAvailable,
      );
      setData({
        pharmacies,
        profiles,
        reports,
        catalogCounts,
        orders,
        orderNextPages,
        orderCount: orderCountAvailable
          ? pharmacyRows.reduce((sum, item) => sum + item.orderCount, 0)
          : null,
        ordersAvailable: orderCountAvailable,
        notifications: notificationPayload,
        account: accountPayload,
      });
      onAccountUpdate?.(accountPayload);
    } catch (requestError) {
      setError(
        requestError.message ||
          "We could not load your workspace. Please try again.",
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let alive = true;
    const run = async () => {
      if (alive) await load();
    };
    run();
    const restoreSection = () => setSection(pageFromUrl());
    window.addEventListener("popstate", restoreSection);
    return () => {
      alive = false;
      window.removeEventListener("popstate", restoreSection);
    };
    // A new login or a newly created pharmacy refreshes the owner view.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [session.access, session.workspaces?.length]);

  const navigate = (next) => {
    setSection(next);
    setMenuOpen(false);
    const url = new URL(window.location.href);
    url.pathname = "/dashboard";
    url.searchParams.delete("page");
    url.searchParams.delete("mode");
    url.searchParams.delete("pharmacy");
    url.searchParams.set("section", next);
    window.history.pushState({}, "", `${url.pathname}${url.search}`);
  };

  const unreadCount = data.notifications.filter((item) => !item.is_read).length;
  const publishedCount = data.pharmacies.filter(
    (item) => item.storefront_enabled && item.status === "ACTIVE",
  ).length;
  const salesByCurrency = useMemo(
    () => aggregateSales(data.reports, data.pharmacies),
    [data.reports, data.pharmacies],
  );
  const mixedCurrencies = Object.keys(salesByCurrency).length > 1;
  const reportsAvailable =
    !data.pharmacies.length || Object.values(data.reports).some(Boolean);
  const totalProducts = Object.values(data.catalogCounts).reduce(
    (sum, count) => sum + (Number(count) || 0),
    0,
  );
  const revenueSeries = useMemo(
    () => (mixedCurrencies ? [] : aggregateRevenue(data.reports)),
    [data.reports, mixedCurrencies],
  );
  const ownerName =
    [data.account?.first_name, data.account?.last_name]
      .filter(Boolean)
      .join(" ") ||
    data.account?.email ||
    "there";
  const currentSection = sectionNames[section] || "Overview";

  async function markRead(item) {
    if (item.is_read) return;
    try {
      const updated = await apiRequest(
        `/api/notifications/${item.id}/mark-read/`,
        { token: session.access, method: "POST" },
      );
      setData((current) => ({
        ...current,
        notifications: current.notifications.map((row) =>
          row.id === item.id ? updated : row,
        ),
      }));
    } catch (requestError) {
      setNotificationError(requestError.message);
    }
  }

  async function markAllRead() {
    try {
      await apiRequest("/api/notifications/mark-all-read/", {
        token: session.access,
        method: "POST",
      });
      setData((current) => ({
        ...current,
        notifications: current.notifications.map((item) => ({
          ...item,
          is_read: true,
        })),
      }));
      setNotice("All notifications marked as read.");
    } catch (requestError) {
      setNotificationError(requestError.message);
    }
  }

  async function loadMoreOrders() {
    setLoadingMoreOrders(true);
    try {
      const nextRows = await Promise.all(
        Object.entries(data.orderNextPages || {})
          .filter(([, next]) => next)
          .map(async ([pharmacyId, next]) => {
            const url = new URL(next, window.location.origin);
            const payload = await apiRequest(`${url.pathname}${url.search}`, {
              token: session.access,
              pharmacyId,
            });
            const pharmacy = data.pharmacies.find(
              (item) => item.pharmacy_id === Number(pharmacyId),
            );
            return {
              pharmacyId: Number(pharmacyId),
              next: payload?.next || null,
              pharmacyName: pharmacy?.name || pharmacy?.pharmacy_name,
              orders: unwrap(payload),
            };
          }),
      );
      setData((current) => {
        const orderNextPages = { ...current.orderNextPages };
        let added = [];
        nextRows.forEach((row) => {
          orderNextPages[row.pharmacyId] = row.next;
          added = added.concat(
            row.orders.map((order) => ({
              ...order,
              pharmacyName: row.pharmacyName,
              pharmacyId: row.pharmacyId,
            })),
          );
        });
        return {
          ...current,
          orderNextPages,
          orders: [...current.orders, ...added].sort(
            (a, b) => new Date(b.created_at) - new Date(a.created_at),
          ),
        };
      });
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoadingMoreOrders(false);
    }
  }

  return (
    <div className={`owner-shell ${collapsed ? "owner-shell-collapsed" : ""}`}>
      {menuOpen && (
        <button
          className="owner-scrim"
          aria-label="Close navigation"
          onClick={() => setMenuOpen(false)}
        />
      )}
      <aside
        className={`owner-sidebar ${menuOpen ? "owner-sidebar-open" : ""}`}
      >
        <div className="owner-brand-row">
          <a className="owner-brand" href="/">
            <span>
              <Activity size={20} />
            </span>
            <b>
              pharmora<i>.</i>
            </b>
          </a>
          <button
            className="owner-collapse"
            onClick={() => setCollapsed(!collapsed)}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? (
              <PanelLeftOpen size={17} />
            ) : (
              <PanelLeftClose size={17} />
            )}
          </button>
        </div>
        <div className="owner-context">
          <span className="owner-context-icon">
            <Building2 size={17} />
          </span>
          <span>
            <b>Owner workspace</b>
            <small>Personal account</small>
          </span>
          <ChevronDown size={14} />
        </div>
        <div className="owner-nav-label">WORKSPACE</div>
        <nav className="owner-nav" aria-label="Owner workspace">
          {sections.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              className={section === id ? "active" : ""}
              onClick={() => navigate(id)}
              title={collapsed ? label : undefined}
            >
              <Icon size={18} />
              <span>{label}</span>
              {id === "notifications" && unreadCount > 0 && (
                <b className="owner-nav-badge">{unreadCount}</b>
              )}
            </button>
          ))}
        </nav>
        <div className="owner-nav-label owner-nav-label-lower">PREFERENCES</div>
        <nav className="owner-nav" aria-label="Account preferences">
          {profileSections.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              className={section === id ? "active" : ""}
              onClick={() => navigate(id)}
              title={collapsed ? label : undefined}
            >
              <Icon size={18} />
              <span>{label}</span>
            </button>
          ))}
        </nav>
        <div className="owner-sidebar-bottom">
          <a href="/#faq" className="owner-support-shortcut">
            <CircleHelp size={17} />
            <span>
              <b>Need help?</b>
              <small>Visit support & FAQs</small>
            </span>
            <ArrowUpRight size={14} />
          </a>
          <button className="owner-profile" onClick={onLogout}>
            <span className="owner-avatar">{initials(ownerName)}</span>
            <span>
              <b>{ownerName}</b>
              <small>{data.account?.email || "Account"}</small>
            </span>
            <LogOut size={16} />
          </button>
        </div>
      </aside>

      <main className="owner-main">
        <header className="owner-topbar">
          <button
            className="owner-mobile-menu"
            aria-label="Open navigation"
            onClick={() => setMenuOpen(true)}
          >
            <Menu size={20} />
          </button>
          <div className="owner-breadcrumb">
            <span>Workspace</span>
            <i>/</i>
            <b>{currentSection}</b>
          </div>
          <div className="owner-top-actions">
            <span className="owner-plan-chip">
              <span /> Subscription not configured
            </span>
            <button
              className="owner-icon-button"
              aria-label={`Notifications${unreadCount ? `, ${unreadCount} unread` : ""}`}
              onClick={() => navigate("notifications")}
            >
              <Bell size={18} />
              {unreadCount > 0 && <i />}
            </button>
            <span className="owner-top-divider" />
            <button
              className="owner-user-chip"
              onClick={() => navigate("account")}
            >
              <span className="owner-avatar small">{initials(ownerName)}</span>
              <span>{ownerName}</span>
              <ChevronDown size={14} />
            </button>
            <button className="owner-signout-button" onClick={onLogout}>
              <LogOut size={15} />
              <span>Sign out</span>
            </button>
          </div>
        </header>
        <div className="owner-content">
          {error && (
            <div className="owner-error" role="alert">
              <span>{error}</span>
              <button onClick={load}>Retry</button>
            </div>
          )}
          {notice && (
            <div className="owner-notice">
              <Check size={15} />
              {notice}
              <button onClick={() => setNotice("")}>
                <X size={14} />
              </button>
            </div>
          )}
          {section === "overview" && (
            <OverviewPage
              {...{
                loading,
                pharmacies: data.pharmacies,
                reports: data.reports,
                catalogCounts: data.catalogCounts,
                orderCount: data.orderCount,
                orders: data.orders,
                notifications: data.notifications,
                unreadCount,
                salesByCurrency,
                mixedCurrencies,
                reportsAvailable,
                publishedCount,
                totalProducts,
                ownerName,
                revenueSeries,
                navigate,
                onCreatePharmacy,
                onManageStore,
                markRead,
              }}
            />
          )}
          {section === "pharmacies" && (
            <PharmaciesPage
              {...{
                loading,
                pharmacies: data.pharmacies,
                reports: data.reports,
                onCreatePharmacy,
                onManageStore,
              }}
            />
          )}
          {section === "templates" && <StorefrontTemplateGallery />}
          {section === "orders" && (
            <OrdersPage
              {...{
                loading,
                pharmacies: data.pharmacies,
                orders: data.orders,
                orderCount: data.orderCount,
                ordersAvailable: data.ordersAvailable,
                ordersHasMore: Object.values(data.orderNextPages || {}).some(
                  Boolean,
                ),
                loadingMoreOrders,
                onLoadMore: loadMoreOrders,
                onManageStore,
              }}
            />
          )}
          {section === "analytics" && (
            <AnalyticsPage
              {...{
                loading,
                pharmacies: data.pharmacies,
                reports: data.reports,
                salesByCurrency,
                mixedCurrencies,
                reportsAvailable,
                orderCount: data.orderCount,
                revenueSeries,
              }}
            />
          )}
          {section === "billing" && <BillingPage />}
          {section === "notifications" && (
            <NotificationsPage
              {...{
                loading,
                error: notificationError,
                notifications: data.notifications,
                markRead,
                markAllRead,
                onRetry: load,
              }}
            />
          )}
          {section === "help" && <HelpPage />}
          {section === "account" && (
            <AccountPage
              account={data.account}
              session={session}
              onSaved={(account) => {
                setData((current) => ({ ...current, account }));
                onAccountUpdate?.(account);
                setNotice("Profile updated successfully.");
              }}
            />
          )}
          <footer className="owner-footer">
            <span>© {new Date().getFullYear()} Pharmora</span>
            <span>
              <ShieldCheck size={13} /> Your pharmacy data is isolated by
              workspace permissions
            </span>
          </footer>
        </div>
      </main>
    </div>
  );
}

function OverviewPage({
  loading,
  pharmacies,
  reports,
  catalogCounts,
  orderCount,
  orders,
  notifications,
  unreadCount,
  salesByCurrency,
  mixedCurrencies,
  reportsAvailable,
  publishedCount,
  totalProducts,
  ownerName,
  revenueSeries,
  navigate,
  onCreatePharmacy,
  onManageStore,
  markRead,
}) {
  const pharmacyNeedsPublishing = pharmacies.find(
    (pharmacy) => pharmacy.status === "ACTIVE" && !pharmacy.storefront_enabled,
  );
  const setupSteps = [
    {
      title: "Create your first pharmacy",
      detail: "Set up a private workspace for your pharmacy.",
      done: pharmacies.length > 0,
      action: pharmacies.length ? null : onCreatePharmacy,
      actionLabel: "Create pharmacy",
    },
    {
      title: "Add your first product",
      detail: "Create categories and add product details and photos; maintain stock in Inventory.",
      done: totalProducts > 0,
      action: pharmacies[0]
        ? () => onManageStore(pharmacies[0].pharmacy_id, "Products")
        : null,
      actionLabel: "Manage catalog",
    },
    {
      title: "Publish a storefront",
      detail: "Make your pharmacy website available to customers.",
      done: pharmacies.length > 0 && !pharmacyNeedsPublishing,
      action: pharmacyNeedsPublishing
        ? () => onManageStore(pharmacyNeedsPublishing.pharmacy_id, "Storefront")
        : null,
      actionLabel: "Open Storefront Design",
    },
  ];
  const recentNotifications = notifications.slice(0, 4);
  return (
    <>
      <PageHeading
        kicker="YOUR BUSINESS, AT A GLANCE"
        title={`Good ${greeting()}, ${ownerName.split(" ")[0]}`}
        subtitle="Here’s what’s happening across your pharmacy workspace."
        action={
          <button className="owner-primary-button" onClick={onCreatePharmacy}>
            <Plus size={16} /> Create Pharmacy
          </button>
        }
      />
      <div className="owner-kpi-grid">
        <Kpi
          icon={Building2}
          label="Total pharmacies"
          value={loading ? "…" : pharmacies.length}
          caption="Authorized workspaces"
          accent="green"
        />
        <Kpi
          icon={Store}
          label="Published stores"
          value={loading ? "…" : publishedCount}
          caption={`of ${pharmacies.length} pharmacies`}
          accent="mint"
        />
        <Kpi
          icon={ShoppingBag}
          label="Total orders"
          value={
            loading
              ? "…"
              : orderCount === null
                ? "Unavailable"
                : Number(orderCount || 0).toLocaleString()
          }
          caption="Across your pharmacies"
          accent="blue"
        />
        <Kpi
          icon={CreditCard}
          label="Subscription"
          value="Not configured"
          caption="Billing is not connected"
          accent="amber"
          compact
        />
      </div>
      <div className="owner-dashboard-grid">
        <section className="owner-panel owner-revenue-panel">
          <div className="owner-panel-heading">
            <div>
              <span className="owner-panel-eyebrow">LAST 30 DAYS</span>
              <h2>Sales overview</h2>
              <p>Paid sales from each available pharmacy report</p>
            </div>
            <span className="owner-panel-icon">
              <TrendingUp size={17} />
            </span>
          </div>
          <div className="owner-revenue-total">
            {loading
              ? "Loading…"
              : reportsAvailable
                ? formatCurrencyTotals(salesByCurrency)
                : "Unavailable"}
            <span>
              <ArrowUpRight size={15} /> 30 days
            </span>
          </div>
          {mixedCurrencies ? (
            <div className="owner-currency-note">
              Stores use different currencies. Totals are listed separately and
              aren’t combined.
            </div>
          ) : reportsAvailable ? (
            <RevenueChart values={revenueSeries} />
          ) : (
            <div className="owner-revenue-empty">
              <b>Sales report unavailable</b>
              <small>
                Your role may not have reporting access for these pharmacies.
              </small>
            </div>
          )}
          <div className="owner-chart-legend">
            <span>
              <i /> Paid sales
            </span>
            <span>Data from pharmacy workspaces</span>
          </div>
        </section>
        <section className="owner-panel owner-checklist-panel">
          <div className="owner-panel-heading">
            <div>
              <span className="owner-panel-eyebrow">YOUR FIRST STEPS</span>
              <h2>Getting started</h2>
              <p>Make your Pharmora workspace your own.</p>
            </div>
            <span className="owner-panel-icon">
              <CheckCircle2 size={17} />
            </span>
          </div>
          <div className="owner-checklist">
            {setupSteps.map((step, index) => (
              <div
                className={`owner-check-row ${step.done ? "is-done" : ""}`}
                key={step.title}
              >
                <span className="owner-step-index">
                  {step.done ? <Check size={14} /> : `0${index + 1}`}
                </span>
                <div>
                  <b>{step.title}</b>
                  <small>{step.detail}</small>
                </div>
                {step.action && (
                  <button onClick={step.action} aria-label={step.actionLabel}>
                    <ArrowRight size={15} />
                  </button>
                )}
              </div>
            ))}
          </div>
        </section>
      </div>
      <div className="owner-dashboard-grid secondary">
        <section className="owner-panel">
          <PanelHeading
            title="Recent activity"
            subtitle="Latest orders and account updates"
            action={
              <button
                className="owner-text-link"
                onClick={() => navigate("notifications")}
              >
                View all <ArrowRight size={14} />
              </button>
            }
          />
          <div className="owner-activity-list">
            {loading ? (
              <LoadingRows />
            ) : (
              [
                ...orders
                  .slice(0, 4)
                  .map((order) => ({
                    id: `order-${order.id}`,
                    type: "order",
                    title: `Order ${order.order_number}`,
                    detail: `${order.pharmacyName} · ${statusLabel(order.status)}`,
                    time: order.created_at,
                  })),
                ...recentNotifications.map((item) => ({
                  id: `notice-${item.id}`,
                  type: "notice",
                  title: item.title,
                  detail: item.message,
                  time: item.created_at,
                  notification: item,
                })),
              ]
                .sort((a, b) => new Date(b.time) - new Date(a.time))
                .slice(0, 6)
                .map((item) => (
                  <button
                    className="owner-activity-row"
                    key={item.id}
                    onClick={() =>
                      item.notification
                        ? markRead(item.notification)
                        : navigate("orders")
                    }
                  >
                    <span className={`owner-activity-icon ${item.type}`}>
                      {item.type === "order" ? (
                        <ShoppingBag size={16} />
                      ) : (
                        <Bell size={16} />
                      )}
                    </span>
                    <span className="owner-activity-copy">
                      <b>{item.title}</b>
                      <small>{item.detail}</small>
                    </span>
                    <time>{relativeTime(item.time)}</time>
                  </button>
                ))
            )}
            {!loading &&
              orders.length === 0 &&
              recentNotifications.length === 0 && (
                <EmptyInline
                  title="No recent activity"
                  detail="New order and account updates will appear here."
                />
              )}
          </div>
        </section>
        <section className="owner-panel owner-pharmacy-snapshot">
          <PanelHeading
            title="Your pharmacies"
            subtitle="Jump back into a store workspace"
            action={
              <button
                className="owner-text-link"
                onClick={() => navigate("pharmacies")}
              >
                See all <ArrowRight size={14} />
              </button>
            }
          />
          {loading ? (
            <LoadingRows />
          ) : (
            pharmacies.slice(0, 3).map((pharmacy) => (
              <div className="owner-mini-pharmacy" key={pharmacy.pharmacy_id}>
                <PharmacyLogo pharmacy={pharmacy} />
                <span>
                  <b>{pharmacy.name || pharmacy.pharmacy_name}</b>
                  <small>
                    {pharmacy.storefront_enabled
                      ? "Store published"
                      : "Store unpublished"}
                  </small>
                </span>
                <button
                  onClick={() =>
                    onManageStore(pharmacy.pharmacy_id, "Overview")
                  }
                  aria-label={`Manage ${pharmacy.name}`}
                >
                  <ArrowRight size={15} />
                </button>
              </div>
            ))
          )}
          {!loading && pharmacies.length === 0 && (
            <EmptyInline
              title="Your first pharmacy is waiting"
              detail="Create a pharmacy workspace when you’re ready."
              action={
                <button
                  className="owner-secondary-button"
                  onClick={onCreatePharmacy}
                >
                  <Plus size={14} /> Create pharmacy
                </button>
              }
            />
          )}
        </section>
      </div>
    </>
  );
}

function PharmaciesPage({
  loading,
  pharmacies,
  reports,
  onCreatePharmacy,
  onManageStore,
}) {
  return (
    <>
      <PageHeading
        kicker="YOUR STORES"
        title="My Pharmacies"
        subtitle="Manage your pharmacy workspaces and storefronts."
        action={
          <button className="owner-primary-button" onClick={onCreatePharmacy}>
            <Plus size={16} /> Create Pharmacy
          </button>
        }
      />
      {loading ? (
        <div className="owner-pharmacy-grid">
          <PharmacySkeleton />
          <PharmacySkeleton />
        </div>
      ) : pharmacies.length === 0 ? (
        <div className="owner-empty-state">
          <span>
            <Building2 size={28} />
          </span>
          <div className="owner-panel-eyebrow">A FRESH START</div>
          <h2>Your pharmacy workspace starts here</h2>
          <p>
            Create a pharmacy whenever you’re ready. Your personal account is
            already set up, and you can manage multiple pharmacies from this
            workspace.
          </p>
          <button className="owner-primary-button" onClick={onCreatePharmacy}>
            <Plus size={16} /> Create your first pharmacy
          </button>
          <small>
            Each pharmacy keeps its products, orders, staff and storefront
            securely separated.
          </small>
        </div>
      ) : (
        <div className="owner-pharmacy-grid">
          {pharmacies.map((pharmacy) => (
            <PharmacyCard
              key={pharmacy.pharmacy_id}
              pharmacy={pharmacy}
              report={reports[pharmacy.pharmacy_id]}
              onManage={() => onManageStore(pharmacy.pharmacy_id, "Overview")}
              onPublish={() => onManageStore(pharmacy.pharmacy_id, "Storefront")}
            />
          ))}
          <button
            className="owner-add-pharmacy-card"
            onClick={onCreatePharmacy}
          >
            <span>
              <Plus size={19} />
            </span>
            <b>Add another pharmacy</b>
            <small>Set up another independent workspace</small>
          </button>
        </div>
      )}
    </>
  );
}

function PharmacyCard({ pharmacy, report, onManage, onPublish }) {
  const title = pharmacy.name || pharmacy.pharmacy_name;
  const published = Boolean(
    pharmacy.storefront_enabled && pharmacy.status === "ACTIVE",
  );
  const storeUrl = getStoreUrl(pharmacy);
  return (
    <article className="owner-pharmacy-card">
      <div className="owner-pharmacy-card-top">
        <PharmacyLogo pharmacy={pharmacy} large />
        <span
          className={`owner-status-pill ${published ? "published" : "unpublished"}`}
        >
          <i />
          {published ? "Published" : "Unpublished"}
        </span>
      </div>
      <h2>{title}</h2>
      <p className="owner-pharmacy-location">
        {[pharmacy.city, pharmacy.county].filter(Boolean).join(", ") ||
          "Pharmacy workspace"}{" "}
        · {pharmacy.role}
      </p>
      <a
        className="owner-store-url"
        href={published ? storeUrl : undefined}
        onClick={(event) => {
          if (!published) event.preventDefault();
        }}
        target="_blank"
        rel="noreferrer"
      >
        <ExternalLink size={13} />
        {storeUrl.replace(/^https?:\/\//, "")}
      </a>
      <div className="owner-pharmacy-metrics">
        <div>
          <small>Orders · 30 days</small>
          <b>{report ? report.order_count : "—"}</b>
        </div>
        <div>
          <small>Paid sales · 30 days</small>
          <b>
            {report
              ? money(report.paid_revenue, pharmacy.settings?.currency || "KES")
              : "—"}
          </b>
        </div>
      </div>
      <div className="owner-pharmacy-subscription">
        <CreditCard size={14} />
        <span>Subscription</span>
        <b>Not configured</b>
      </div>
      <div className="owner-card-actions">
        <button className="owner-primary-button" onClick={onManage}>
          Manage Store <ArrowRight size={15} />
        </button>
        {published ? (
          <a
            className="owner-view-store"
            href={storeUrl}
            target="_blank"
            rel="noreferrer"
          >
            View Store <ExternalLink size={14} />
          </a>
        ) : (
          <button className="owner-view-store owner-publish-store" onClick={onPublish}>
            Publish Store <ArrowRight size={14} />
          </button>
        )}
      </div>
    </article>
  );
}

function OrdersPage({
  loading,
  pharmacies,
  orders,
  orderCount,
  ordersAvailable,
  ordersHasMore,
  loadingMoreOrders,
  onLoadMore,
  onManageStore,
}) {
  return (
    <>
      <PageHeading
        kicker="SALES ACROSS YOUR STORES"
        title="Orders"
        subtitle={`${orderCount === null ? "Order totals unavailable for your current permissions" : `${Number(orderCount).toLocaleString()} total orders`} across ${pharmacies.length} authorized pharmacies.`}
      />
      {loading ? (
        <div className="owner-panel">
          <LoadingRows count={6} />
        </div>
      ) : pharmacies.length === 0 ? (
        <div className="owner-empty-state compact">
          <span>
            <ShoppingBag size={26} />
          </span>
          <h2>No orders yet</h2>
          <p>Orders from your pharmacy stores will appear here.</p>
        </div>
      ) : (
        <section className="owner-panel owner-table-panel">
          <div className="owner-table-caption">
            <div>
              <h2>Recent orders</h2>
              <p>Latest orders across your accessible pharmacy workspaces.</p>
            </div>
            <span>
              {ordersAvailable
                ? `Showing ${orders.length} of ${orderCount} orders`
                : "Some order data requires additional pharmacy permissions"}
            </span>
          </div>
          {orders.length ? (
            <div className="owner-table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>ORDER</th>
                    <th>PHARMACY</th>
                    <th>DATE</th>
                    <th>AMOUNT</th>
                    <th>STATUS</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {orders.map((order) => (
                    <tr key={`${order.pharmacyId}-${order.id}`}>
                      <td>
                        <b>{order.order_number}</b>
                        <small>{order.customer_name || "Customer order"}</small>
                      </td>
                      <td>{order.pharmacyName}</td>
                      <td>{dateTime(order.created_at)}</td>
                      <td>{money(order.total_amount)}</td>
                      <td>
                        <span
                          className={`owner-order-status ${statusTone(order.status)}`}
                        >
                          {statusLabel(order.status)}
                        </span>
                      </td>
                      <td>
                        <button
                          className="owner-row-action"
                          onClick={() =>
                            onManageStore(order.pharmacyId, "Orders")
                          }
                        >
                          Open <ArrowUpRight size={13} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyInline
              title="No orders have been placed yet"
              detail="Orders from all your stores will appear here once customers start shopping."
            />
          )}
          {ordersHasMore && (
            <button
              className="owner-load-more"
              onClick={onLoadMore}
              disabled={loadingMoreOrders}
            >
              {loadingMoreOrders ? "Loading more orders…" : "Load more orders"}{" "}
              <ArrowRight size={14} />
            </button>
          )}
        </section>
      )}
    </>
  );
}

function AnalyticsPage({
  loading,
  pharmacies,
  reports,
  salesByCurrency,
  mixedCurrencies,
  reportsAvailable,
  orderCount,
  revenueSeries,
}) {
  return (
    <>
      <PageHeading
        kicker="PERFORMANCE"
        title="Analytics"
        subtitle="A combined view of your pharmacy stores. Sales reflect the latest 30 day reports available to your account."
      />
      <div className="owner-kpi-grid analytics-kpis">
        <Kpi
          icon={CreditCard}
          label="Paid sales · 30 days"
          value={
            loading
              ? "…"
              : reportsAvailable
                ? formatCurrencyTotals(salesByCurrency)
                : "Unavailable"
          }
          caption="Completed payments"
          accent="green"
          compact
        />
        <Kpi
          icon={ShoppingBag}
          label="All orders"
          value={
            loading
              ? "…"
              : orderCount === null
                ? "Unavailable"
                : Number(orderCount || 0).toLocaleString()
          }
          caption="Across authorized pharmacies"
          accent="blue"
        />
        <Kpi
          icon={Building2}
          label="Active pharmacies"
          value={
            loading
              ? "…"
              : pharmacies.filter((item) => item.status === "ACTIVE").length
          }
          caption="Available workspaces"
          accent="mint"
        />
      </div>
      <section className="owner-panel owner-analytics-chart">
        <div className="owner-panel-heading">
          <div>
            <span className="owner-panel-eyebrow">PHARMACY PERFORMANCE</span>
            <h2>Paid sales by day</h2>
            <p>
              {mixedCurrencies
                ? "Daily sales can’t be combined across different currencies."
                : "Revenue totals from each pharmacy’s existing 30 day report."}
            </p>
          </div>
        </div>
        {mixedCurrencies ? (
          <div className="owner-revenue-empty large">
            <b>Multiple currencies in use</b>
            <small>
              Compare each store in the pharmacy performance table below.
            </small>
          </div>
        ) : reportsAvailable ? (
          <RevenueChart values={revenueSeries} large />
        ) : (
          <div className="owner-revenue-empty large">
            <b>Sales report unavailable</b>
            <small>
              Your role may not have reporting access for these pharmacies.
            </small>
          </div>
        )}
      </section>
      <section className="owner-panel owner-table-panel">
        <div className="owner-table-caption">
          <div>
            <h2>Pharmacy performance</h2>
            <p>Compare available sales and order reports.</p>
          </div>
        </div>
        {loading ? (
          <LoadingRows count={4} />
        ) : pharmacies.length ? (
          <div className="owner-table-scroll">
            <table>
              <thead>
                <tr>
                  <th>PHARMACY</th>
                  <th>STATUS</th>
                  <th>ORDERS · 30 DAYS</th>
                  <th>PAID SALES · 30 DAYS</th>
                  <th>REPORT</th>
                </tr>
              </thead>
              <tbody>
                {pharmacies.map((item) => {
                  const report = reports[item.pharmacy_id];
                  return (
                    <tr key={item.pharmacy_id}>
                      <td>
                        <b>{item.name || item.pharmacy_name}</b>
                        <small>{item.city || item.pharmacy_slug}</small>
                      </td>
                      <td>{item.status || "—"}</td>
                      <td>{report?.order_count ?? "Unavailable"}</td>
                      <td>
                        {report
                          ? money(
                              report.paid_revenue,
                              item.settings?.currency || "KES",
                            )
                          : "Unavailable"}
                      </td>
                      <td>{report ? "Live data" : "Role access required"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyInline
            title="No pharmacy performance to show"
            detail="Create a pharmacy to start tracking business performance."
          />
        )}
      </section>
    </>
  );
}

function BillingPage() {
  return (
    <>
      <PageHeading
        kicker="PLANS & PAYMENTS"
        title="Subscriptions & Billing"
        subtitle="Manage your plan and billing records from one place."
      />
      <section className="owner-billing-hero">
        <div className="owner-billing-icon">
          <CreditCard size={21} />
        </div>
        <span className="owner-panel-eyebrow">BILLING NOT CONNECTED</span>
        <h2>Subscription management isn’t available yet</h2>
        <p>
          The platform currently has no subscription plans, billing records, or
          payment provider integration. No plan or payment activity is being
          displayed as if it were real.
        </p>
        <div className="owner-billing-state">
          <span>Current plan</span>
          <b>Not configured</b>
          <span>Billing history</span>
          <b>Not available</b>
        </div>
      </section>
      <section className="owner-panel owner-capability-note">
        <ShieldCheck size={18} />
        <div>
          <b>Your stores are still available</b>
          <p>
            You can create pharmacies, manage storefronts, products and orders
            without subscription data being configured.
          </p>
        </div>
      </section>
    </>
  );
}

function NotificationsPage({
  loading,
  error,
  notifications,
  markRead,
  markAllRead,
  onRetry,
}) {
  const unread = notifications.filter((item) => !item.is_read).length;
  return (
    <>
      <PageHeading
        kicker="ACCOUNT UPDATES"
        title="Notifications"
        subtitle="Pharmacy updates and account notices delivered to you."
        action={
          unread > 0 && (
            <button className="owner-secondary-button" onClick={markAllRead}>
              <Check size={15} /> Mark all read
            </button>
          )
        }
      />
      {error && (
        <div className="owner-error" role="alert">
          {error}
          <button onClick={onRetry}>Retry</button>
        </div>
      )}
      <section className="owner-panel owner-notification-list">
        {loading ? (
          <LoadingRows count={5} />
        ) : notifications.length ? (
          notifications.map((item) => (
            <button
              className={`owner-notification-row ${item.is_read ? "read" : "unread"}`}
              key={item.id}
              onClick={() => markRead(item)}
            >
              <span className="owner-notification-icon">
                <Bell size={17} />
              </span>
              <span className="owner-notification-copy">
                <span>
                  <b>{item.title}</b>
                  {!item.is_read && <i>New</i>}
                </span>
                <small>{item.message}</small>
                <time>{dateTime(item.created_at)}</time>
              </span>
              <ArrowRight size={15} />
            </button>
          ))
        ) : (
          <EmptyInline
            title="You’re all caught up"
            detail="New pharmacy and account updates will appear here."
          />
        )}
      </section>
    </>
  );
}

function HelpPage() {
  return (
    <>
      <PageHeading
        kicker="WE’RE HERE TO HELP"
        title="Help & Support"
        subtitle="Find answers and useful platform information."
      />
      <div className="owner-help-grid">
        <a className="owner-help-card" href="/#faq">
          <span>
            <CircleHelp size={19} />
          </span>
          <h2>Frequently asked questions</h2>
          <p>
            Learn how pharmacy workspaces, storefronts and customer orders work.
          </p>
          <b>
            Browse FAQs <ArrowRight size={14} />
          </b>
        </a>
        <a
          className="owner-help-card"
          href="/api/docs/"
          target="_blank"
          rel="noreferrer"
        >
          <span>
            <FileText size={19} />
          </span>
          <h2>Platform documentation</h2>
          <p>Open the current API reference for available Pharmora services.</p>
          <b>
            View documentation <ExternalLink size={14} />
          </b>
        </a>
        <article className="owner-help-card">
          <span>
            <UserRound size={19} />
          </span>
          <h2>Contact support</h2>
          <p>
            A support email or ticketing channel has not been configured for
            this platform.
          </p>
          <b className="owner-muted-action">Support contact unavailable</b>
        </article>
      </div>
    </>
  );
}

function AccountPage({ account, session, onSaved }) {
  const [form, setForm] = useState({
    first_name: account?.first_name || "",
    last_name: account?.last_name || "",
    phone_number: account?.phone_number || "",
    email: account?.email || "",
    current_password: "",
    new_password: "",
    confirm_password: "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(
    () =>
      setForm((current) => ({
        ...current,
        first_name: account?.first_name || "",
        last_name: account?.last_name || "",
        phone_number: account?.phone_number || "",
        email: account?.email || "",
      })),
    [
      account?.first_name,
      account?.last_name,
      account?.phone_number,
      account?.email,
    ],
  );
  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const changingEmail =
      form.email.trim().toLowerCase() !== account?.email?.toLowerCase();
    const changingPassword = Boolean(form.new_password);
    if ((changingEmail || changingPassword) && !form.current_password) {
      setError("Enter your current password to update your sign-in details.");
      setBusy(false);
      return;
    }
    if (changingPassword && form.new_password !== form.confirm_password) {
      setError("The new password and confirmation do not match.");
      setBusy(false);
      return;
    }
    const payload = {
      first_name: form.first_name,
      last_name: form.last_name,
      phone_number: form.phone_number,
    };
    if (changingEmail) payload.email = form.email.trim();
    if (changingEmail || changingPassword)
      payload.current_password = form.current_password;
    if (changingPassword) payload.new_password = form.new_password;
    try {
      const updated = await apiRequest("/api/auth/me/", {
        token: session.access,
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      setForm((current) => ({
        ...current,
        current_password: "",
        new_password: "",
        confirm_password: "",
      }));
      onSaved(updated);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <PageHeading
        kicker="YOUR PROFILE"
        title="Account Settings"
        subtitle="Update your personal details and review account security options."
      />
      <div className="owner-settings-grid">
        <form className="owner-panel owner-settings-form" onSubmit={save}>
          <div className="owner-panel-heading">
            <div>
              <h2>Personal information</h2>
              <p>These details belong to your Pharmora account.</p>
            </div>
            <UserRound size={18} />
          </div>
          {error && (
            <div className="owner-error" role="alert">
              {error}
            </div>
          )}
          <label>
            First name
            <input
              value={form.first_name}
              onChange={(event) =>
                setForm({ ...form, first_name: event.target.value })
              }
            />
          </label>
          <label>
            Last name
            <input
              value={form.last_name}
              onChange={(event) =>
                setForm({ ...form, last_name: event.target.value })
              }
            />
          </label>
          <label>
            Phone number
            <input
              value={form.phone_number}
              onChange={(event) =>
                setForm({ ...form, phone_number: event.target.value })
              }
            />
          </label>
          <label>
            Sign-in email
            <input
              type="email"
              required
              value={form.email}
              onChange={(event) =>
                setForm({ ...form, email: event.target.value })
              }
            />
            <small>
              Email changes take effect immediately after current-password
              confirmation.
            </small>
          </label>
          <label>
            Current password{" "}
            <span className="owner-optional-label">
              Required to change email or password
            </span>
            <input
              type="password"
              autoComplete="current-password"
              value={form.current_password}
              onChange={(event) =>
                setForm({ ...form, current_password: event.target.value })
              }
            />
          </label>
          <label>
            New password <span className="owner-optional-label">Optional</span>
            <input
              type="password"
              autoComplete="new-password"
              value={form.new_password}
              onChange={(event) =>
                setForm({ ...form, new_password: event.target.value })
              }
            />
          </label>
          {form.new_password && (
            <label>
              Confirm new password
              <input
                type="password"
                autoComplete="new-password"
                value={form.confirm_password}
                onChange={(event) =>
                  setForm({ ...form, confirm_password: event.target.value })
                }
              />
            </label>
          )}
          <button className="owner-primary-button" disabled={busy}>
            {busy ? "Saving…" : "Save account settings"}
          </button>
        </form>
        <section className="owner-panel owner-security-panel">
          <div className="owner-panel-heading">
            <div>
              <h2>Sign-in & security</h2>
              <p>Keep access to your account secure.</p>
            </div>
            <ShieldCheck size={18} />
          </div>
          <div className="owner-security-row">
            <span>
              <b>Password</b>
              <small>Change it in the form using your current password.</small>
            </span>
            <span className="owner-role-tag">Available</span>
          </div>
          <p className="owner-security-note">
            Multi-factor authentication, sign-in history and email verification
            are not available in the current platform.
          </p>
          <div className="owner-security-row">
            <span>
              <b>Account role</b>
              <small>Workspace permissions are assigned per pharmacy.</small>
            </span>
            <span className="owner-role-tag">
              {account?.role || session.user?.role}
            </span>
          </div>
        </section>
      </div>
    </>
  );
}

function PageHeading({ kicker, title, subtitle, action }) {
  return (
    <header className="owner-page-heading">
      <div>
        <span className="owner-page-kicker">{kicker}</span>
        <h1>{title}</h1>
        <p>{subtitle}</p>
      </div>
      {action && <div className="owner-page-actions">{action}</div>}
    </header>
  );
}

function Kpi({ icon: Icon, label, value, caption, accent, compact }) {
  return (
    <article className="owner-kpi">
      <div className="owner-kpi-top">
        <span>{label}</span>
        <i className={`accent-${accent}`}>
          <Icon size={17} />
        </i>
      </div>
      <strong className={compact ? "compact-value" : ""}>{value}</strong>
      <small>{caption}</small>
    </article>
  );
}

function PanelHeading({ title, subtitle, action }) {
  return (
    <div className="owner-panel-heading">
      <div>
        <h2>{title}</h2>
        <p>{subtitle}</p>
      </div>
      {action}
    </div>
  );
}
function EmptyInline({ title, detail, action }) {
  return (
    <div className="owner-empty-inline">
      <span>
        <Activity size={18} />
      </span>
      <b>{title}</b>
      <p>{detail}</p>
      {action}
    </div>
  );
}
function PharmacyLogo({ pharmacy, large }) {
  return pharmacy.logo ? (
    <img
      className={`owner-pharmacy-logo ${large ? "large" : ""}`}
      src={pharmacy.logo}
      alt={`${pharmacy.name || pharmacy.pharmacy_name} logo`}
    />
  ) : (
    <span className={`owner-pharmacy-placeholder ${large ? "large" : ""}`}>
      <Store size={large ? 21 : 17} />
    </span>
  );
}
function PharmacySkeleton() {
  return (
    <div className="owner-pharmacy-skeleton">
      <i />
      <span />
      <span />
      <span />
    </div>
  );
}
function LoadingRows({ count = 3 }) {
  return (
    <div className="owner-loading-rows" aria-label="Loading">
      {Array.from({ length: count }, (_, index) => (
        <i key={index} />
      ))}
    </div>
  );
}
function RevenueChart({ values, large }) {
  if (!values.length || values.every((item) => item.amount <= 0))
    return (
      <div className={`owner-revenue-empty ${large ? "large" : ""}`}>
        <span>
          <TrendingUp size={18} />
        </span>
        <b>No paid sales in this period</b>
        <small>
          Revenue totals will appear here when completed payments are recorded.
        </small>
      </div>
    );
  const max = Math.max(...values.map((item) => item.amount), 1);
  return (
    <div className={`owner-revenue-chart ${large ? "large" : ""}`}>
      {values.map((item) => (
        <span key={item.day} title={`${item.day}: ${money(item.amount)}`}>
          <i style={{ height: `${Math.max(4, (item.amount / max) * 100)}%` }} />
        </span>
      ))}
    </div>
  );
}
function aggregateRevenue(reports) {
  const byDate = new Map();
  Object.values(reports).forEach((report) => {
    (report?.daily_revenue || []).forEach((row) => {
      byDate.set(row.day, (byDate.get(row.day) || 0) + Number(row.amount || 0));
    });
  });
  return [...byDate.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([day, amount]) => ({ day, amount }));
}
function aggregateSales(reports, pharmacies) {
  const totals = {};
  pharmacies.forEach((pharmacy) => {
    const currency = pharmacy.settings?.currency || "KES";
    totals[currency] =
      (totals[currency] || 0) +
      (Number(reports[pharmacy.pharmacy_id]?.paid_revenue) || 0);
  });
  return totals;
}
function formatCurrencyTotals(totals) {
  return (
    Object.entries(totals)
      .map(([currency, amount]) => money(amount, currency))
      .join(" · ") || money(0)
  );
}
function initials(name) {
  return String(name || "P")
    .split(/[\s@.]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0])
    .join("")
    .toUpperCase();
}
function greeting() {
  const hour = new Date().getHours();
  return hour < 12 ? "morning" : hour < 17 ? "afternoon" : "evening";
}
function statusLabel(value) {
  return String(value || "")
    .replaceAll("_", " ")
    .toLowerCase()
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}
function statusTone(value) {
  return ["COMPLETED", "DELIVERED"].includes(value)
    ? "complete"
    : ["CANCELLED", "FAILED"].includes(value)
      ? "cancelled"
      : "pending";
}
function relativeTime(value) {
  if (!value) return "";
  const minutes = Math.max(
    0,
    Math.floor((Date.now() - new Date(value).getTime()) / 60000),
  );
  if (minutes < 60) return `${minutes}m ago`;
  if (minutes < 1440) return `${Math.floor(minutes / 60)}h ago`;
  return `${Math.floor(minutes / 1440)}d ago`;
}
function getStoreUrl(pharmacy) {
  if (pharmacy.custom_domain) return `https://${pharmacy.custom_domain}`;
  const base = import.meta.env.VITE_PHARMACY_BASE_DOMAIN;
  if (base && !["localhost", "127.0.0.1"].includes(base.split(":")[0]))
    return `https://${pharmacy.slug}.${base.replace(/^https?:\/\//, "").replace(/\/+$/, "")}`;
  return `${window.location.origin}/store/${pharmacy.slug}`;
}
