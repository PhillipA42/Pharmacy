import { useEffect, useState } from "react";
import {
  Activity,
  ArrowRight,
  BarChart3,
  Check,
  ClipboardList,
  CreditCard,
  Menu,
  PackageSearch,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
  Store,
  Users,
  X,
} from "lucide-react";
import { apiRequest, saveSession } from "./api.js";

export default function PublicSite({ initialRegistrationOpen = false }) {
  const [registering, setRegistering] = useState(initialRegistrationOpen);
  const [menuOpen, setMenuOpen] = useState(false);
  const [summary, setSummary] = useState(null);
  const [stores, setStores] = useState([]);
  const [directoryLoaded, setDirectoryLoaded] = useState(false);

  useEffect(() => {
    let active = true;
    Promise.allSettled([
      apiRequest("/api/storefront/summary/", { anonymous: true }),
      apiRequest("/api/storefront/directory/", { anonymous: true }),
    ]).then(([summaryResult, directoryResult]) => {
      if (!active) return;
      if (summaryResult.status === "fulfilled") setSummary(summaryResult.value);
      if (directoryResult.status === "fulfilled") {
        const payload = directoryResult.value;
        setStores(Array.isArray(payload) ? payload : payload.results || []);
      }
      setDirectoryLoaded(true);
    });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="public-site">
      <header className="public-header">
        <a className="brand" href="/">
          <span className="brand-mark">
            <Activity size={21} />
          </span>
          <span>
            pharmora<span className="brand-dot">.</span>
          </span>
        </a>
        <button
          className="public-menu-toggle"
          onClick={() => setMenuOpen(!menuOpen)}
          aria-label="Toggle navigation"
        >
          {menuOpen ? <X /> : <Menu />}
        </button>
        <nav className={menuOpen ? "public-nav open" : "public-nav"}>
          <a href="#features" onClick={() => setMenuOpen(false)}>
            Features
          </a>
          <a href="#how-it-works" onClick={() => setMenuOpen(false)}>
            How it works
          </a>
          <a href="#storefronts" onClick={() => setMenuOpen(false)}>
            Storefronts
          </a>
          <a href="#pricing" onClick={() => setMenuOpen(false)}>
            Pricing
          </a>
          <a className="public-signin" href="/dashboard">
            Sign in
          </a>
          <button
            className="primary-button"
            onClick={() => {
              setRegistering(true);
              setMenuOpen(false);
            }}
          >
            Create owner account
          </button>
        </nav>
      </header>
      <main>
        <section className="public-hero" id="platform">
          <div className="hero-copy">
            <div className="hero-kicker">
              <span /> PHARMACY MANAGEMENT, REIMAGINED
            </div>
            <h1>
              Your pharmacy.
              <br />
              <em>Your online store.</em>
            </h1>
            <p>
              Manage your pharmacy and bring your products online from one
              connected workspace, built for independent pharmacies.
            </p>
            <div className="hero-buttons">
              <button
                className="primary-button"
                onClick={() => setRegistering(true)}
              >
                Get started <ArrowRight size={17} />
              </button>
              <a className="outline-button" href="#how-it-works">
                Explore Pharmora
              </a>
            </div>
            <div className="hero-points">
              <span>
                <Check size={15} /> Pharmacy operations
              </span>
              <span>
                <Check size={15} /> Online storefront
              </span>
            </div>
            <div className="hero-feature-chips">
              <span>
                <Sparkles size={16} />
                <b>Simple to set up</b>
              </span>
              <i />
              <span>
                <ShoppingBag size={16} />
                <b>Sell online</b>
              </span>
              <i />
              <span>
                <ShieldCheck size={16} />
                <b>Pharmacy focused</b>
              </span>
            </div>
          </div>
          <div className="hero-visual">
            <div className="hero-glow" />
            <div className="hero-orbit orbit-one" />
            <div className="hero-orbit orbit-two" />
            <div className="hero-window">
              <div className="hero-window-top">
                <span className="window-dots">
                  <i />
                  <i />
                  <i />
                </span>
                <span>pharmora.app / your-store</span>
                <span>â€¢â€¢â€¢</span>
              </div>
              <div className="hero-window-content">
                <div className="hero-store-label">
                  <span className="hero-store-icon">
                    <Store size={19} />
                  </span>
                  <span>
                    <b>Your pharmacy store</b>
                    <small>Products, orders and customers</small>
                  </span>
                </div>
                <div className="hero-store-banner">
                  <small>YOUR HEALTH, OUR PRIORITY</small>
                  <b>
                    Care that comes
                    <br />
                    closer to home.
                  </b>
                  <span>Shop this pharmacy</span>
                </div>
                <div className="hero-products">
                  <div />
                  <div />
                  <div />
                </div>
              </div>
            </div>
            <div className="hero-dashboard-preview">
              <div>
                <span className="dashboard-preview-icon">
                  <BarChart3 size={15} />
                </span>
                <b>Pharmacy dashboard</b>
              </div>
              <div className="preview-metrics">
                <span>
                  <small>ORDERS</small>
                  <b>Today</b>
                </span>
                <span>
                  <small>STOCK</small>
                  <b>Up to date</b>
                </span>
              </div>
              <div className="preview-chart">
                <i />
                <i />
                <i />
                <i />
                <i />
                <i />
                <i />
              </div>
              <div className="preview-bottom">
                <span>
                  <ClipboardList size={13} /> Orders
                </span>
                <span>
                  <PackageSearch size={13} /> Stock
                </span>
              </div>
            </div>
            <div className="hero-mobile-preview">
              <div className="mobile-preview-top">
                <span>
                  <Store size={13} />
                </span>
                <i />
                <i />
              </div>
              <div className="mobile-preview-banner">
                <small>YOUR LOCAL PHARMACY</small>
                <b>
                  Care, closer
                  <br />
                  to home.
                </b>
              </div>
              <small className="mobile-featured">Featured products</small>
              <div className="mobile-product-row">
                <span>
                  <ShoppingBag size={15} />
                </span>
                <span>
                  <ShoppingBag size={15} />
                </span>
              </div>
            </div>
            <div className="hero-float float-care">
              <span className="care-dot" />
              <span>
                <b>Built for independent care</b>
                <small>Keep your business yours</small>
              </span>
            </div>
          </div>
        </section>
        <section
          className="trust-strip live-trust"
          aria-label="Pharmora network statistics"
        >
          <span>LIVE PHARMORA NETWORK</span>
          {summary ? (
            <div>
              <b>
                {summary.published_store_count.toLocaleString()} published
                pharmacies
              </b>
              <i />
              <b>
                {summary.listed_product_count.toLocaleString()} listed products
              </b>
              <i />
              <b>{summary.cities_served.toLocaleString()} cities served</b>
            </div>
          ) : (
            <div>
              {directoryLoaded
                ? "Pharmacy network is just getting started."
                : "Loading published pharmacy dataâ€¦"}
            </div>
          )}
        </section>
        <section className="challenge-section" id="challenges">
          <div className="section-intro">
            <span className="hero-kicker">THE EVERYDAY CHALLENGE</span>
            <h2>
              Good pharmacy care deserves
              <br />
              <em>better tools.</em>
            </h2>
            <p>
              Independent pharmacies juggle disconnected systems and have little
              time to build digital services. Pharmora brings the essentials
              together.
            </p>
          </div>
          <div className="challenge-grid">
            <article>
              <span>01</span>
              <h3>Disconnected daily work</h3>
              <p>
                Products, stock, orders and customer records are easier to
                manage when they live in one pharmacy workspace.
              </p>
            </article>
            <article>
              <span>02</span>
              <h3>No simple path online</h3>
              <p>
                Create a branded storefront without having to build and maintain
                a website from scratch.
              </p>
            </article>
            <article>
              <span>03</span>
              <h3>Customers want convenience</h3>
              <p>
                Give customers a direct place to browse, order, share
                prescriptions and follow purchases.
              </p>
            </article>
          </div>
        </section>
        <section className="public-features" id="features">
          <div className="section-intro">
            <span className="hero-kicker">ONE CONNECTED PLATFORM</span>
            <h2>
              Everything in one place.
              <br />
              <em>Built around your pharmacy.</em>
            </h2>
            <p>
              Keep everyday operations connected to your online pharmacy store.
            </p>
          </div>
          <div className="feature-grid">
            <Feature
              number="01"
              title="Manage pharmacy operations"
              text="Work with products, inventory, sales, orders, customers, suppliers and staff from one workspace."
            />
            <Feature
              number="02"
              title="Customize your storefront"
              text="Set up pharmacy branding, colors, logo, delivery and pickup options, and product listings."
            />
            <Feature
              number="03"
              title="See how business is going"
              text="Review pharmacy reports for sales, orders, popular products and stock that needs attention."
            />
          </div>
        </section>
        <section className="how-section" id="how-it-works">
          <div className="section-intro">
            <span className="hero-kicker">GET STARTED IN THREE STEPS</span>
            <h2>
              From owner account to
              <br />
              <em>online pharmacy.</em>
            </h2>
            <p>
              Create your platform account first, then register and set up your
              pharmacy workspace.
            </p>
          </div>
          <div className="steps-grid">
            <Step
              number="01"
              title="Create your owner account"
              text="Sign up to Pharmora with your name, email and password."
            />
            <Step
              number="02"
              title="Register your pharmacy"
              text="Sign in and add your pharmacy details to create its independent workspace."
            />
            <Step
              number="03"
              title="Customize and publish"
              text="Add products, design your storefront and publish your pharmacy website."
            />
          </div>
        </section>
        <section className="showcase-section" id="storefronts">
          <div className="showcase-heading">
            <div>
              <span className="hero-kicker">PHARMACIES ON PHARMORA</span>
              <h2>
                Explore published
                <br />
                <em>pharmacy storefronts.</em>
              </h2>
            </div>
            <a className="text-link" href="#pricing">
              Bring your pharmacy online <ArrowRight size={15} />
            </a>
          </div>
          {stores.length ? (
            <div className="showcase-grid">
              {stores.slice(0, 6).map((store) => (
                <a
                  className="showcase-card"
                  href={`/store/${store.slug}`}
                  key={store.id}
                >
                  <span className="showcase-logo">
                    {store.logo ? (
                      <img src={store.logo} alt="" />
                    ) : (
                      <Store size={21} />
                    )}
                  </span>
                  <span className="showcase-info">
                    <b>{store.name}</b>
                    <small>
                      {store.tagline ||
                        [store.city, store.county].filter(Boolean).join(", ") ||
                        "Pharmacy storefront"}
                    </small>
                    <em>
                      {store.city}
                      {store.county ? `, ${store.county}` : ""}
                    </em>
                  </span>
                  <ArrowRight size={16} />
                </a>
              ))}
            </div>
          ) : (
            <div className="showcase-empty">
              {directoryLoaded
                ? "No public pharmacy storefronts are available yet."
                : "Loading storefrontsâ€¦"}{" "}
              <button onClick={() => setRegistering(true)}>
                Register your pharmacy
              </button>
            </div>
          )}
        </section>
        <section className="benefits-section" id="benefits">
          <div className="section-intro">
            <span className="hero-kicker">MADE FOR PHARMACY OWNERS</span>
            <h2>
              Keep control of your
              <br />
              <em>pharmacy business.</em>
            </h2>
          </div>
          <div className="benefit-list">
            <Benefit
              icon={ShieldCheck}
              title="Your pharmacy stays independent"
              text="Your pharmacy controls its branding, catalog, customer relationships and daily operations."
            />
            <Benefit
              icon={Users}
              title="Give your team the right access"
              text="Invite staff into your workspace with roles for the work they do."
            />
            <Benefit
              icon={Store}
              title="A store that represents you"
              text="Share a dedicated pharmacy storefront that reflects your pharmacy identity."
            />
            <Benefit
              icon={CreditCard}
              title="Operations in one workspace"
              text="Connect sales, orders, payments and inventory in one pharmacy-scoped system."
            />
          </div>
        </section>
        <section className="pricing-section" id="pricing">
          <div className="section-intro">
            <span className="hero-kicker">PRICING</span>
            <h2>
              Plans for your
              <br />
              <em>pharmacy workspace.</em>
            </h2>
            <p>
              Subscription options will be shown here when Pharmoraâ€™s plan and
              billing services are available.
            </p>
          </div>
          <div className="pricing-empty">
            <span className="pricing-icon">
              <CreditCard size={21} />
            </span>
            <h3>Subscription plans are being prepared</h3>
            <p>
              You can register your pharmacy now. Plan selection and billing
              will appear here once subscription services are connected.
            </p>
            <button
              className="primary-button"
              onClick={() => setRegistering(true)}
            >
              Register your pharmacy <ArrowRight size={16} />
            </button>
          </div>
        </section>
        <section className="faq-section" id="faq">
          <div className="section-intro">
            <span className="hero-kicker">QUESTIONS</span>
            <h2>
              Frequently asked
              <br />
              <em>questions.</em>
            </h2>
          </div>
          <div className="faq-list">
            <details>
              <summary>Who can create a Pharmora workspace?</summary>
              <p>
                Independent pharmacy owners can register a pharmacy workspace
                using their pharmacy and owner details.
              </p>
            </details>
            <details>
              <summary>Do I need to build a website?</summary>
              <p>
                No. Pharmora creates a shareable online storefront for each
                pharmacy workspace.
              </p>
            </details>
            <details>
              <summary>Can I manage my own products and customers?</summary>
              <p>
                Yes. Pharmacy owners and authorized staff work with records
                inside their pharmacy workspace.
              </p>
            </details>
            <details>
              <summary>Can I use a custom domain?</summary>
              <p>
                A Pharmora administrator can map a custom domain. Domain routing
                and hosting also need to be configured for that domain.
              </p>
            </details>
            <details>
              <summary>Where can I see subscription prices?</summary>
              <p>
                Subscription plans and billing are not available in the current
                platform API yet.
              </p>
            </details>
          </div>
        </section>
        <section className="public-cta" id="for-pharmacies">
          <div>
            <span className="hero-kicker">MADE FOR INDEPENDENT PHARMACIES</span>
            <h2>
              Bring your pharmacy
              <br />
              online with Pharmora.
            </h2>
            <p>Create your pharmacy workspace to get started.</p>
          </div>
          <button
            className="primary-button"
            onClick={() => setRegistering(true)}
          >
            Register your pharmacy <ArrowRight size={17} />
          </button>
        </section>
      </main>
      <footer className="public-footer">
        <a className="brand" href="/">
          <span className="brand-mark">
            <Activity size={18} />
          </span>
          <span>
            pharmora<span className="brand-dot">.</span>
          </span>
        </a>
        <span>Pharmacy care, connected.</span>
        <nav>
          <a href="#features">Features</a>
          <a href="#storefronts">Storefronts</a>
          <a href="#faq">FAQ</a>
        </nav>
        <a href="/dashboard">Pharmacy sign in</a>
      </footer>
      {registering && (
        <RegistrationModal onClose={() => setRegistering(false)} />
      )}
    </div>
  );
}

function Feature({ number, title, text }) {
  return (
    <article className="feature-card">
      <span>{number}</span>
      <h3>{title}</h3>
      <p>{text}</p>
      <ArrowRight size={17} />
    </article>
  );
}

function Step({ number, title, text }) {
  return (
    <article className="step-card">
      <span>{number}</span>
      <div>
        <h3>{title}</h3>
        <p>{text}</p>
      </div>
    </article>
  );
}
function Benefit({ icon: Icon, title, text }) {
  return (
    <article className="benefit-item">
      <span>
        <Icon size={18} />
      </span>
      <div>
        <h3>{title}</h3>
        <p>{text}</p>
      </div>
    </article>
  );
}

function RegistrationModal({ onClose }) {
  const [form, setForm] = useState({
    email: "",
    password: "",
    first_name: "",
    last_name: "",
    phone_number: "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [created, setCreated] = useState(false);
  const setOwner = (key, value) => setForm((old) => ({ ...old, [key]: value }));

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await apiRequest("/api/auth/register/owner/", {
        method: "POST",
        body: JSON.stringify(form),
      });
      setCreated(true);
      const login = await apiRequest("/api/auth/token/", {
        method: "POST",
        body: JSON.stringify({ email: form.email, password: form.password }),
      });
      saveSession({
        access: login.access,
        refresh: login.refresh,
        user: login.user,
        workspaces: login.workspaces || [],
        pharmacyId: login.workspaces?.[0]?.pharmacy_id || null,
      });
      window.location.assign("/dashboard");
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="modal-backdrop" role="presentation" onClick={onClose}>
      <section
        className="registration-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="registration-title"
        onClick={(event) => event.stopPropagation()}
      >
        <button
          className="modal-close"
          onClick={onClose}
          aria-label="Close account registration"
        >
          <X size={20} />
        </button>
        {created ? (
          <div className="registration-success">
            <span className="success-check">
              <Check />
            </span>
            <h2 id="registration-title">Your account is ready</h2>
            <p>{error || "Opening your personal workspace…"}</p>
            {error && (
              <a className="primary-button" href="/dashboard?login=1">
                Continue to sign in <ArrowRight size={16} />
              </a>
            )}
          </div>
        ) : (
          <>
            <span className="hero-kicker">JOIN PHARMORA</span>
            <h2 id="registration-title">Create your owner account</h2>
            <p className="registration-intro">
              Create your personal account first. You can add a pharmacy from
              your workspace whenever you’re ready.
            </p>
            <form onSubmit={submit} className="registration-form">
              <div className="form-grid">
                <label>
                  First name
                  <input
                    required
                    value={form.first_name}
                    onChange={(event) =>
                      setOwner("first_name", event.target.value)
                    }
                  />
                </label>
                <label>
                  Last name
                  <input
                    required
                    value={form.last_name}
                    onChange={(event) =>
                      setOwner("last_name", event.target.value)
                    }
                  />
                </label>
                <label>
                  Email
                  <input
                    type="email"
                    required
                    value={form.email}
                    onChange={(event) => setOwner("email", event.target.value)}
                  />
                </label>
                <label>
                  Phone
                  <input
                    value={form.phone_number}
                    onChange={(event) =>
                      setOwner("phone_number", event.target.value)
                    }
                  />
                </label>
                <label className="form-span">
                  Password
                  <input
                    type="password"
                    required
                    minLength="8"
                    value={form.password}
                    onChange={(event) =>
                      setOwner("password", event.target.value)
                    }
                  />
                </label>
              </div>
              {error && (
                <div className="api-error" role="alert">
                  {error}
                </div>
              )}
              <button
                className="primary-button registration-submit"
                disabled={busy}
              >
                {busy ? "Creating account…" : "Create owner account"}{" "}
                <ArrowRight size={16} />
              </button>
            </form>
          </>
        )}
      </section>
    </div>
  );
}
