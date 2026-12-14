import { ArrowRight, Store } from "lucide-react";

const themePreviewClasses = {
  professional: "preview-theme-professional",
  luxury: "preview-theme-luxury",
  clinical_care: "preview-theme-clinical-care",
  digital_pharmacy: "preview-theme-digital-pharmacy",
  care: "preview-theme-care",
  wellness: "preview-theme-wellness",
  clinical: "preview-theme-clinical",
  simple: "preview-theme-simple",
};

const navigation = {
  professional: ["Home", "Shop", "Categories", "About", "Contact"],
  luxury: ["Shop", "Collections", "Our story"],
  clinical_care: ["Home", "Shop", "Services", "Prescriptions", "About"],
  digital_pharmacy: ["Home", "Shop", "Services", "Collections", "How it works"],
  care: ["Home", "Shop", "Pickup & delivery", "Our pharmacy"],
  wellness: ["Discover", "Collections", "Our approach"],
  clinical: ["Shop", "Health support", "Contact"],
  simple: ["Home", "Shop", "Contact"],
};

function ProductRow({ title, className = "" }) {
  return (
    <section className={`preview-extra-section ${className}`}>
      <b>{title}</b>
      <div>
        <i />
        <i />
        <i />
      </div>
    </section>
  );
}

function CategoryRow({ title, className = "" }) {
  return (
    <section className={`preview-catalog ${className}`}>
      <div>
        <b>{title}</b>
        <span>Browse all products</span>
      </div>
      <section>
        <i />
        <i />
        <i />
      </section>
    </section>
  );
}

export default function StorefrontPreview({
  previewTheme,
  values,
  profile,
  previewPrimary,
  previewAccent,
  previewLogo,
  previewBanner,
  sections,
  details,
}) {
  const previewClass = themePreviewClasses[previewTheme] || "";
  const headline = {
    professional: "Your Health, Our Priority.",
    luxury: "Elevating Your Everyday Wellness.",
    clinical_care: "Healthcare You Can Trust. Care You Deserve.",
    digital_pharmacy: "Healthcare, Reimagined for You.",
    care: "Care close to home.",
    wellness: "Wellness, thoughtfully made simple.",
    clinical: "Clear care for the whole family.",
    simple: "Your pharmacy, simply online.",
  }[previewTheme];
  const navigationItems = navigation[previewTheme] || navigation.professional;

  return (
    <div
      className={`preview-store-page ${previewClass}`}
      style={{
        "--preview-primary": previewPrimary,
        "--preview-accent": previewAccent,
      }}
    >
      <div className="preview-store-header">
        {previewLogo ? <img src={previewLogo} alt="" /> : <Store size={18} />}
        <strong>{values.name || "Your pharmacy"}</strong>
        <span>{profile?.city}</span>
      </div>
      <nav className={`preview-store-nav preview-store-nav-${previewTheme}`}>
        {navigationItems.map((item) => (
          <span key={item}>{item}</span>
        ))}
      </nav>
      <div
        className={`preview-store-banner preview-store-banner-${previewTheme}`}
        style={
          previewBanner
            ? {
                backgroundImage: `linear-gradient(90deg,#102a25c9,#102a2555),url(${previewBanner})`,
              }
            : undefined
        }
      >
        <small>
          {values.storefront_tagline || "YOUR LOCAL PHARMACY, ONLINE"}
        </small>
        <h3>{headline}</h3>
        <p>
          {values.storefront_description ||
            "Browse trusted products and contact your pharmacy team for support."}
        </p>
        <span>
          {previewTheme === "luxury"
            ? "Explore Collection"
            : previewTheme === "clinical_care"
              ? "Shop healthcare · Prescription services"
              : previewTheme === "digital_pharmacy"
                ? "Explore the pharmacy"
                : previewTheme === "wellness"
                  ? "Explore collections"
                  : previewTheme === "simple"
                    ? "Browse products"
                    : "Shop products"}{" "}
          <ArrowRight size={13} />
        </span>
      </div>

      {previewTheme === "professional" && sections.services !== false && (
        <div className="preview-services">
          <b>Pharmacy services</b>
          <div>
            {values.storefront_pickup_enabled && <span>Pickup</span>}
            {values.storefront_delivery_enabled && <span>Local delivery</span>}
            <span>Contact the pharmacy</span>
          </div>
        </div>
      )}
      {previewTheme === "professional" && sections.categories !== false && (
        <CategoryRow title="Shop by category" />
      )}
      {previewTheme === "professional" && sections.featured !== false && (
        <ProductRow title="Featured products · Popular picks · Why choose us?" />
      )}
      {previewTheme === "professional" && sections.promotion !== false && (
        <div className="preview-promotion">
          <b>{details.promotion_title || "Trusted essentials, close to home."}</b>
          <span>
            {details.promotion_description ||
              "A space for a current offer or welcome message."}
          </span>
        </div>
      )}
      {previewTheme === "professional" && sections.benefits !== false && (
        <div className="preview-professional-benefits">
          Trusted pharmacy · Convenient ordering · Delivery and pickup
        </div>
      )}

      {previewTheme === "luxury" && sections.categories !== false && (
        <section className="preview-luxury-collections">
          <span>CURATED COLLECTIONS</span>
          <div>
            <i>Wellness</i>
            <i>Skincare</i>
            <i>Daily care</i>
          </div>
        </section>
      )}
      {previewTheme === "luxury" && sections.featured !== false && (
        <ProductRow title="Featured products" className="preview-luxury-products" />
      )}
      {previewTheme === "luxury" && (
        <section className="preview-luxury-story">
          <span>OUR PHARMACY</span>
          <b>A considered approach to everyday wellbeing.</b>
          {sections.brands !== false && <small>Featured brands · Selected for you</small>}
        </section>
      )}
      {previewTheme === "luxury" && sections.editorial !== false && (
        <div className="preview-promotion">
          <b>{details.editorial_title || "The Wellness Journal"}</b>
          <span>{details.editorial_description || "Stories and guidance from your pharmacy."}</span>
        </div>
      )}

      {previewTheme === "clinical_care" && sections.services !== false && (
        <div className="preview-services preview-clinical-services">
          <b>Healthcare services</b>
          <div>
            <span>Prescription management</span>
            <span>Medication guidance</span>
            {(Array.isArray(details.clinical_services)
              ? details.clinical_services
              : []
            )
              .slice(0, 2)
              .map((service) => (
                <span key={service}>{service}</span>
              ))}
          </div>
        </div>
      )}
      {previewTheme === "clinical_care" && sections.categories !== false && (
        <CategoryRow title="Shop healthcare categories" className="preview-clinical-categories" />
      )}
      {previewTheme === "clinical_care" && (
        <div className="preview-prescription">
          <b>Need to submit a prescription?</b>
          <span>Private upload for pharmacy review</span>
        </div>
      )}
      {previewTheme === "clinical_care" && (
        <div className="preview-clinical-trust">
          <b>Pharmacy information &amp; support</b>
          <span>Contact details · Pickup and delivery options</span>
        </div>
      )}
      {previewTheme === "clinical_care" && sections.featured !== false && (
        <ProductRow title="Featured healthcare products" />
      )}

      {previewTheme === "digital_pharmacy" && sections.services !== false && (
        <div className="preview-services preview-digital-services">
          <b>Digital pharmacy services</b>
          <div>
            <span>Online ordering</span>
            <span>Prescription submissions</span>
            <span>Order tracking</span>
            <span>Customer account</span>
          </div>
        </div>
      )}
      {previewTheme === "digital_pharmacy" && sections.categories !== false && (
        <section className="preview-digital-collections">
          <span>PRODUCT DISCOVERY</span>
          <b>Explore by category</b>
          <div><i>Medicines</i><i>Wellness</i><i>Personal care</i><i>Supplies</i></div>
        </section>
      )}
      {previewTheme === "digital_pharmacy" && (
        <section className="preview-digital-steps">
          <span>HOW IT WORKS</span>
          <div><i>01 · Find products</i><i>02 · Place an order</i><i>03 · Collect or receive</i></div>
        </section>
      )}
      {previewTheme === "digital_pharmacy" && (
        <div className="preview-prescription">
          <b>Prescription services</b>
          <span>Private online submission</span>
        </div>
      )}
      {previewTheme === "digital_pharmacy" && sections.featured !== false && (
        <ProductRow title="Selected for you" />
      )}

      {previewTheme === "care" && sections.services !== false && (
        <section className="preview-care-options">
          <b>Care that fits your day</b>
          <div><span>Pick up in store</span><span>Local delivery</span><span>Talk to the team</span></div>
        </section>
      )}
      {previewTheme === "care" && sections.categories !== false && (
        <CategoryRow title="Popular in your neighborhood" className="preview-care-categories" />
      )}
      {previewTheme === "care" && sections.featured !== false && (
        <ProductRow title="Neighborhood favorites" className="preview-care-products" />
      )}

      {previewTheme === "wellness" && sections.categories !== false && (
        <section className="preview-wellness-mosaic">
          <div><span>SHOP BY ROUTINE</span><b>Everyday wellness</b></div>
          <i>Vitamins</i><i>Skincare</i><i>Personal care</i>
        </section>
      )}
      {previewTheme === "wellness" && sections.featured !== false && (
        <ProductRow title="Wellness essentials" className="preview-wellness-products" />
      )}
      {previewTheme === "wellness" && (
        <section className="preview-wellness-story">
          <span>THE WELLNESS EDIT</span>
          <b>Thoughtful essentials for your daily rituals.</b>
        </section>
      )}

      {previewTheme === "clinical" && sections.services !== false && (
        <section className="preview-family-directory">
          <div>
            <span>PHARMACY SUPPORT</span>
            <b>Clear help, when you need it.</b>
            <small>Speak with the pharmacy team about products and orders.</small>
          </div>
          <div><i>Shop healthcare essentials</i><i>Check order options</i><i>Contact the pharmacy</i></div>
        </section>
      )}
      {previewTheme === "clinical" && sections.categories !== false && (
        <section className="preview-clinical-categories">
          <span>SHOP BY CATEGORY</span>
          <div><i>Medicines</i><i>Care essentials</i><i>Health supplies</i></div>
        </section>
      )}
      {previewTheme === "clinical" && sections.featured !== false && (
        <ProductRow title="Available at your pharmacy" className="preview-clean-clinical-products" />
      )}
      {previewTheme === "clinical" && (
        <div className="preview-clinical-support">
          <b>Pharmacy information</b>
          <span>Contact details · Pickup and delivery · Support</span>
        </div>
      )}

      {previewTheme === "simple" && sections.categories !== false && (
        <section className="preview-simple-shortcuts">
          <b>What are you looking for?</b>
          <div><i>Medicines</i><i>Wellness</i><i>Personal care</i><i>Browse all</i></div>
        </section>
      )}
      {previewTheme === "simple" && sections.featured !== false && (
        <ProductRow title="In stock now" className="preview-simple-products" />
      )}
    </div>
  );
}
