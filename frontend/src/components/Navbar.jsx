import { Link, NavLink } from "react-router-dom";
import { useResumeSession } from "../context/ResumeSessionContext";
import { TrashIcon } from "./Icons";

export default function Navbar() {
  const { hasActiveSession, uploadMeta, openResetModal } = useResumeSession();

  return (
    <header className="navbar">
      <div className="container navbar-inner">
        <Link to="/" className="brand" aria-label="ResuMate Home">
          <span className="brand-mark" aria-hidden="true">
            R
          </span>
          <span>ResuMate</span>
        </Link>

        <nav className="nav-links" aria-label="Primary navigation">
          <NavLink
            to="/"
            end
            className={({ isActive }) =>
              isActive ? "nav-link active" : "nav-link"
            }
          >
            Home
          </NavLink>
          <NavLink
            to="/dashboard"
            className={({ isActive }) =>
              isActive ? "nav-link active" : "nav-link"
            }
          >
            Dashboard
          </NavLink>
          <NavLink
            to="/chat"
            className={({ isActive }) =>
              isActive ? "nav-link active" : "nav-link"
            }
          >
            AI Chat
          </NavLink>

          {hasActiveSession && (
            <button
              type="button"
              className="btn btn-ghost-danger btn-sm"
              onClick={openResetModal}
              title={`Reset session for ${uploadMeta?.filename || "resume"}`}
            >
              <TrashIcon size={15} />
              <span className="hide-xs">Reset</span>
            </button>
          )}
        </nav>
      </div>
    </header>
  );
}
