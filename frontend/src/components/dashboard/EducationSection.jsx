import { GraduationCapIcon } from "../Icons";

function formatYears(startYear, endYear) {
  if (startYear && endYear) return `${startYear} – ${endYear}`;
  if (startYear) return `${startYear} – Present`;
  if (endYear) return endYear;
  return null;
}

export default function EducationSection({ education }) {
  const items = Array.isArray(education) ? education : [];

  return (
    <section className="card dashboard-section">
      <div className="section-header">
        <span className="section-icon" aria-hidden="true">
          <GraduationCapIcon size={18} />
        </span>
        <div>
          <h2 className="section-title">Education</h2>
          <p className="section-subtitle">
            Academic institutions, degrees, dates, and grades
          </p>
        </div>
      </div>

      {items.length === 0 ? (
        <div className="empty-section">
          <p>No education entries were found in this resume.</p>
        </div>
      ) : (
        <div className="entry-list">
          {items.map((edu, index) => {
            const years = formatYears(edu.start_year, edu.end_year);
            const degreeLine = [edu.degree, edu.field_of_study]
              .filter(Boolean)
              .join(" · ");

            return (
              <article
                key={`${edu.institution || "edu"}-${index}`}
                className="entry-card"
              >
                <div className="entry-top">
                  <div>
                    <h3 className="entry-title">
                      {degreeLine || "Degree not specified"}
                    </h3>
                    <p className="entry-org">
                      {edu.institution || "Institution not specified"}
                    </p>
                  </div>
                  {years && <span className="entry-meta">{years}</span>}
                </div>

                {edu.grade_or_cgpa && (
                  <p className="entry-submeta">
                    Grade / CGPA: <strong>{edu.grade_or_cgpa}</strong>
                  </p>
                )}
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
