import { AwardIcon } from "../Icons";

export default function CertificationsSection({ certifications }) {
  const items = Array.isArray(certifications) ? certifications : [];

  return (
    <section className="card dashboard-section">
      <div className="section-header">
        <span className="section-icon" aria-hidden="true">
          <AwardIcon size={18} />
        </span>
        <div>
          <h2 className="section-title">Certifications</h2>
          <p className="section-subtitle">
            Credentials, licenses, and issuing organizations
          </p>
        </div>
      </div>

      {items.length === 0 ? (
        <div className="empty-section">
          <p>No certifications were found in this resume.</p>
        </div>
      ) : (
        <div className="entry-list">
          {items.map((cert, index) => (
            <article
              key={`${cert.certification_name || "cert"}-${index}`}
              className="entry-card"
            >
              <div className="entry-top">
                <div>
                  <h3 className="entry-title">
                    {cert.certification_name || "Certification name not specified"}
                  </h3>
                  <p className="entry-org">
                    {cert.issuing_organization || "Issuer not specified"}
                  </p>
                </div>
                {cert.date && <span className="entry-meta">{cert.date}</span>}
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
