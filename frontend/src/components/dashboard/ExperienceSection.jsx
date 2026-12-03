import { BriefcaseIcon } from "../Icons";

export default function ExperienceSection({ experience }) {
  const items = Array.isArray(experience) ? experience : [];

  return (
    <section className="card dashboard-section">
      <div className="section-header">
        <span className="section-icon" aria-hidden="true">
          <BriefcaseIcon size={18} />
        </span>
        <div>
          <h2 className="section-title">Work Experience</h2>
          <p className="section-subtitle">
            Roles, employers, dates, and key responsibilities
          </p>
        </div>
      </div>

      {items.length === 0 ? (
        <div className="empty-section">
          <p>No work experience entries were found in this resume.</p>
        </div>
      ) : (
        <div className="entry-list">
          {items.map((job, index) => (
            <article key={`${job.company || "job"}-${index}`} className="entry-card">
              <div className="entry-top">
                <div>
                  <h3 className="entry-title">
                    {job.job_title || "Role not specified"}
                  </h3>
                  <p className="entry-org">
                    {job.company || "Organization not specified"}
                  </p>
                </div>
                {job.employment_dates && (
                  <span className="entry-meta">{job.employment_dates}</span>
                )}
              </div>

              {Array.isArray(job.responsibilities) && job.responsibilities.length > 0 ? (
                <ul className="bullet-list">
                  {job.responsibilities.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              ) : (
                <p className="empty-inline">No responsibilities listed.</p>
              )}
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
