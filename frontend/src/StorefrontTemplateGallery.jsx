import { useEffect, useRef, useState } from "react";
import { ArrowRight, Eye, Monitor, Smartphone, X } from "lucide-react";
import { storefrontThemes } from "./StorefrontCustomizer.jsx";
import StorefrontPreview from "./StorefrontPreview.jsx";

const showcaseContent = {
  professional: {
    tagline: "YOUR HEALTH, OUR PRIORITY",
    storefrontDescription:
      "Trusted pharmacy essentials and convenient care, close to home.",
  },
  luxury: {
    tagline: "THOUGHTFULLY SELECTED FOR YOUR WELLBEING",
    storefrontDescription:
      "Discover carefully selected healthcare and wellness essentials from your trusted pharmacy.",
  },
  clinical_care: {
    tagline: "RELIABLE PHARMACY SERVICES",
    storefrontDescription:
      "Explore healthcare essentials, submit prescriptions securely, and contact your pharmacy team for support.",
  },
  digital_pharmacy: {
    tagline: "PHARMACY, CONNECTED",
    storefrontDescription:
      "Discover healthcare essentials, manage prescriptions, and order with convenient digital pharmacy services.",
  },
  care: {
    tagline: "CARE CLOSE TO HOME",
    storefrontDescription:
      "Trusted pharmacy care and everyday essentials, right in your neighborhood.",
  },
  wellness: {
    tagline: "FEEL WELL, EVERY DAY",
    storefrontDescription:
      "Explore trusted health essentials and pharmacy care, made simple.",
  },
  clinical: {
    tagline: "HERE FOR YOUR WHOLE FAMILY",
    storefrontDescription:
      "Thoughtful pharmacy services and everyday essentials for every generation.",
  },
  simple: {
    tagline: "A STOREFRONT MADE YOUR WAY",
    storefrontDescription:
      "Start with the essentials, then customize your pharmacy storefront.",
  },
};

const templates = [
  ...storefrontThemes.map((theme) => ({
    ...theme,
    theme: theme.id,
    ...showcaseContent[theme.id],
  })),
];

function templateValues(template) {
  return {
    name: "Your Pharmacy",
    storefront_tagline: template.tagline || "YOUR LOCAL PHARMACY, ONLINE",
    storefront_description:
      template.storefrontDescription || template.description,
    storefront_delivery_enabled: true,
    storefront_pickup_enabled: true,
  };
}

function TemplateArtwork({ template }) {
  const previewTheme = template.theme;
  const headline = {
    professional: "Your Health, Our Priority.",
    luxury: "Elevating Your Everyday Wellness.",
    clinical_care: "Healthcare You Can Trust.",
    digital_pharmacy: "Healthcare, Reimagined for You.",
    care: "Care close to home.",
    wellness: "Wellness, thoughtfully made simple.",
    clinical: "Clear care for the whole family.",
    simple: "Your pharmacy, simply online.",
  }[previewTheme];
  const header = (
    <div className="owner-template-art-header">
      <span className="owner-template-art-mark">+</span>
      <b>Your Pharmacy</b>
      <i />
      <i />
    </div>
  );
  const nav = (
    <div className="owner-template-art-nav">
      <i />
      <i />
      <i />
      <i />
      <i />
    </div>
  );
  const hero = (
    <div className="owner-template-art-hero">
      <span>{template.name.toUpperCase()}</span>
      <b>{headline}</b>
      <i>
        Explore the pharmacy <ArrowRight size={11} />
      </i>
      <div className="owner-template-art-image">
        <span>+</span>
      </div>
    </div>
  );
  const cards = (
    <div className="owner-template-art-products">
      <i />
      <i />
      <i />
    </div>
  );

  return (
    <div
      className={`owner-template-art owner-template-art-${previewTheme}`}
      style={{
        "--template-primary": template.primary,
        "--template-accent": template.accent,
      }}
      aria-hidden="true"
    >
      {previewTheme === "professional" && (
        <div className="owner-template-art-page owner-template-art-professional">
          {header}
          {nav}
          <div className="owner-template-art-split">{hero}<aside>TRUSTED<br />LOCAL CARE</aside></div>
          <div className="owner-template-art-categories"><i /><i /><i /><i /></div>
          {cards}
        </div>
      )}
      {previewTheme === "luxury" && (
        <div className="owner-template-art-page owner-template-art-luxury">
          {header}
          <div className="owner-template-art-luxury-nav"><i /><i /><i /></div>
          <div className="owner-template-art-luxury-editorial"><div><span>THE WELLNESS EDIT</span><b>{headline}</b></div><i /></div>
          <div className="owner-template-art-luxury-collections"><i /><i /><i /></div>
          {cards}
        </div>
      )}
      {previewTheme === "clinical_care" && (
        <div className="owner-template-art-page owner-template-art-clinical-care">
          {header}
          {nav}
          <div className="owner-template-art-clinical-hero">{hero}</div>
          <div className="owner-template-art-service-cards"><i /><i /><i /><i /></div>
          <div className="owner-template-art-rx">PRESCRIPTION SERVICES <b>Upload a prescription</b></div>
        </div>
      )}
      {previewTheme === "digital_pharmacy" && (
        <div className="owner-template-art-page owner-template-art-digital">
          {header}
          {nav}
          <div className="owner-template-art-digital-hero">{hero}<aside><i /><i /><i /></aside></div>
          <div className="owner-template-art-service-cards"><i /><i /><i /><i /></div>
          <div className="owner-template-art-steps"><i /><i /><i /></div>
        </div>
      )}
      {previewTheme === "care" && (
        <div className="owner-template-art-page owner-template-art-care">
          {header}
          <div className="owner-template-art-centered-hero"><span>YOUR NEIGHBORHOOD PHARMACY</span><b>{headline}</b><i>Shop local essentials</i></div>
          <div className="owner-template-art-fulfillment"><i /><i /><i /></div>
          <div className="owner-template-art-care-products">{cards}</div>
        </div>
      )}
      {previewTheme === "wellness" && (
        <div className="owner-template-art-page owner-template-art-wellness">
          {header}
          <div className="owner-template-art-wellness-hero"><div><span>WELLNESS, AT YOUR PACE</span><b>{headline}</b></div><i /></div>
          <div className="owner-template-art-wellness-mosaic"><i /><i /><i /><i /></div>
          {cards}
        </div>
      )}
      {previewTheme === "clinical" && (
        <div className="owner-template-art-page owner-template-art-family">
          {header}
          <div className="owner-template-art-family-layout">
            <aside><span>PHARMACY SUPPORT</span><b>{headline}</b><i /><i /></aside>
            <div className="owner-template-art-family-catalog"><i /><i /><i /><i /><i /><i /></div>
          </div>
          <div className="owner-template-art-family-footer"><i /><i /><i /></div>
        </div>
      )}
      {previewTheme === "simple" && (
        <div className="owner-template-art-page owner-template-art-simple">
          {header}
          <div className="owner-template-art-simple-search"><i />Search pharmacy products</div>
          <div className="owner-template-art-simple-hero"><span>START WITH THE ESSENTIALS</span><b>{headline}</b></div>
          {cards}
          <div className="owner-template-art-categories"><i /><i /><i /><i /></div>
        </div>
      )}
    </div>
  );
}

export default function StorefrontTemplateGallery() {
  const [selectedTemplate, setSelectedTemplate] = useState(null);
  const [previewMode, setPreviewMode] = useState("desktop");
  const dialogRef = useRef(null);

  useEffect(() => {
    if (selectedTemplate) dialogRef.current?.showModal();
  }, [selectedTemplate]);

  function closePreview() {
    if (dialogRef.current?.open) dialogRef.current.close();
  }

  const selectedTheme = selectedTemplate?.theme || "professional";
  const selectedContent = selectedTemplate
    ? showcaseContent[selectedTheme] || selectedTemplate
    : null;
  const values = selectedTemplate
    ? templateValues({ ...selectedTemplate, ...selectedContent })
    : templateValues(templates[0]);

  return (
    <>
      <header className="owner-page-heading">
        <div>
          <span className="owner-page-kicker">DESIGN YOUR ONLINE STORE</span>
          <h1>Storefront templates</h1>
          <p>
            Browse all eight storefront starting points and preview each design
            without changing a pharmacy.
          </p>
        </div>
      </header>

      <div className="owner-template-gallery-grid">
        {templates.map((template) => (
          <article className="owner-template-gallery-card" key={template.id}>
            <TemplateArtwork template={template} />
            <div className="owner-template-gallery-copy">
              <div className="owner-template-gallery-title">
                <h2>{template.name}</h2>
                <span
                  className="owner-template-colors"
                  aria-label="Template colors"
                >
                  <i style={{ backgroundColor: template.primary }} />
                  <i style={{ backgroundColor: template.accent }} />
                </span>
              </div>
              <p>{template.description}</p>
              <button
                type="button"
                className="owner-secondary-button"
                onClick={() => {
                  setPreviewMode("desktop");
                  setSelectedTemplate(template);
                }}
              >
                <Eye size={15} /> View template
              </button>
            </div>
          </article>
        ))}
      </div>

      <dialog
        className="owner-template-preview-dialog"
        ref={dialogRef}
        aria-labelledby="owner-template-preview-title"
        onClose={() => setSelectedTemplate(null)}
      >
        {selectedTemplate && (
          <>
            <div className="owner-template-dialog-heading">
              <div>
                <span className="owner-page-kicker">STOREFRONT PREVIEW</span>
                <h2 id="owner-template-preview-title">
                  {selectedTemplate.name}
                </h2>
                <p>{selectedTemplate.description}</p>
              </div>
              <button
                type="button"
                className="owner-icon-button"
                onClick={closePreview}
                aria-label="Close preview"
              >
                <X size={18} />
              </button>
            </div>
            <div
              className="owner-template-preview-controls"
              role="group"
              aria-label="Preview device"
            >
              <button
                type="button"
                className={previewMode === "desktop" ? "active" : ""}
                onClick={() => setPreviewMode("desktop")}
                aria-pressed={previewMode === "desktop"}
              >
                <Monitor size={15} /> Desktop
              </button>
              <button
                type="button"
                className={previewMode === "mobile" ? "active" : ""}
                onClick={() => setPreviewMode("mobile")}
                aria-pressed={previewMode === "mobile"}
              >
                <Smartphone size={15} /> Mobile
              </button>
            </div>
            <div className={`owner-template-preview-frame ${previewMode}`}>
              <div
                className={`store-live-preview ${previewMode} preview-theme-${selectedTheme}`}
              >
                <div className="preview-browser">
                  <div className="preview-browser-bar">
                    <i />
                    <i />
                    <i />
                    <span>your-pharmacy.pharmora</span>
                  </div>
                  <StorefrontPreview
                    previewTheme={selectedTheme}
                    values={values}
                    profile={{ city: "Your town" }}
                    previewPrimary={selectedTemplate.primary}
                    previewAccent={selectedTemplate.accent}
                    previewLogo={null}
                    previewBanner={null}
                    sections={{
                      categories: true,
                      services: true,
                      featured: true,
                      promotion: true,
                      bestsellers: true,
                      benefits: true,
                      brands: true,
                      editorial: true,
                    }}
                    details={{}}
                  />
                </div>
              </div>
            </div>
          </>
        )}
      </dialog>
    </>
  );
}
