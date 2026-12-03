import ConfirmResetModal from "./ConfirmResetModal";
import Navbar from "./Navbar";

export default function Layout({ children }) {
  return (
    <div className="app-shell">
      <Navbar />
      <main className="app-main">
        <div className="container">{children}</div>
      </main>
      <footer className="app-footer">
        <div className="container footer-inner">
          <span>ResuMate — AI-Powered Resume Assistant</span>
          <span>Temporary in-memory sessions (cleared on backend restart)</span>
        </div>
      </footer>
      <ConfirmResetModal />
    </div>
  );
}
