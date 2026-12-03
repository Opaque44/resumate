import { FolderIcon } from "../Icons";

export default function ProjectsSection({ projects }) {
  const items = Array.isArray(projects) ? projects : [];

  return (
    <section className="card dashboard-section">
      <div className="section-header">
        <span className="section-icon" aria-hidden="true">
          <FolderIcon size={18} />
        </span>
        <div>
          <h2 className="section-title">Projects</h2>
          <p className="section-subtitle">
            Personal, academic, or professional projects mentioned on your resume
          </p>
        </div>
      </div>

      {items.length === 0 ? (
        <div className="empty-section">
          <p>No projects were found in this resume.</p>
        </div>
      ) : (
        <div className="entry-list">
          {items.map((project, index) => (
            <article
              key={`${project.project_name || "project"}-${index}`}
              className="entry-card"
            >
              <h3 className="entry-title">
                {project.project_name || "Untitled Project"}
              </h3>

              {project.description ? (
                <p className="entry-description">{project.description}</p>
              ) : (
                <p className="empty-inline">No project description provided.</p>
              )}

              {Array.isArray(project.technologies_used) &&
              project.technologies_used.length > 0 ? (
                <ul className="tag-list" style={{ marginTop: "0.75rem" }}>
                  {project.technologies_used.map((tech, idx) => (
                    <li key={`${tech}-${idx}`} className="tag-pill tag-pill-subtle">
                      {tech}
                    </li>
                  ))}
                </ul>
              ) : null}
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
