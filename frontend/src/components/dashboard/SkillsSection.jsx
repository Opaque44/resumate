import { CodeIcon } from "../Icons";

function SkillGroup({ title, items, emptyText }) {
  return (
    <div className="skill-group">
      <h3 className="subsection-title">{title}</h3>
      {items && items.length > 0 ? (
        <ul className="tag-list">
          {items.map((skill, index) => (
            <li key={`${skill}-${index}`} className="tag-pill">
              {skill}
            </li>
          ))}
        </ul>
      ) : (
        <p className="empty-inline">{emptyText}</p>
      )}
    </div>
  );
}

export default function SkillsSection({ skills }) {
  const data = skills || {};

  return (
    <section className="card dashboard-section">
      <div className="section-header">
        <span className="section-icon" aria-hidden="true">
          <CodeIcon size={18} />
        </span>
        <div>
          <h2 className="section-title">Skills &amp; Technologies</h2>
          <p className="section-subtitle">
            Grouped into programming languages, frameworks/tools, and general skills
          </p>
        </div>
      </div>

      <div className="skills-grid">
        <SkillGroup
          title="Programming Languages"
          items={data.programming_languages}
          emptyText="No programming languages listed."
        />
        <SkillGroup
          title="Frameworks & Tools"
          items={data.frameworks_and_tools}
          emptyText="No frameworks or tools listed."
        />
        <SkillGroup
          title="General Skills"
          items={data.general_skills}
          emptyText="No additional general skills listed."
        />
      </div>
    </section>
  );
}
