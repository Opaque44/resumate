import { UserIcon } from "../Icons";

export default function PersonalInfoCard({ personalInfo }) {
  const info = personalInfo || {};
  const details = [
    { label: "Full Name", value: info.name },
    { label: "Email", value: info.email },
    { label: "Phone", value: info.phone },
    { label: "Location", value: info.location },
  ];

  return (
    <section className="card dashboard-section">
      <div className="section-header">
        <span className="section-icon" aria-hidden="true">
          <UserIcon size={18} />
        </span>
        <div>
          <h2 className="section-title">Personal Information &amp; Summary</h2>
          <p className="section-subtitle">
            Contact details and overview extracted directly from your resume
          </p>
        </div>
      </div>

      <dl className="details-grid">
        {details.map((item) => (
          <div key={item.label} className="detail-item">
            <dt className="detail-label">{item.label}</dt>
            <dd className={`detail-value ${item.value ? "" : "detail-missing"}`}>
              {item.value || "Not provided in resume"}
            </dd>
          </div>
        ))}
      </dl>

      <div className="summary-block">
        <h3 className="subsection-title">Professional Summary</h3>
        {info.professional_summary ? (
          <p className="summary-text">{info.professional_summary}</p>
        ) : (
          <p className="empty-inline">
            No professional summary was found in this resume.
          </p>
        )}
      </div>
    </section>
  );
}
