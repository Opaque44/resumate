import { Link } from "react-router-dom";
import { useDocumentTitle } from "../hooks/useDocumentTitle";

export default function NotFoundPage() {
  useDocumentTitle("Page Not Found");

  return (
    <section className="card">
      <div className="page-header">
        <h1 className="page-title">Page not found</h1>
        <p className="page-subtitle">
          The route you visited does not exist in ResuMate.
        </p>
      </div>
      <div className="button-group">
        <Link to="/" className="btn btn-primary">
          Return Home
        </Link>
      </div>
    </section>
  );
}
