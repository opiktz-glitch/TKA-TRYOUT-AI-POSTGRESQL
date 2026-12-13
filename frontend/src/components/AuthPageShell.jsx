import { Link } from "react-router-dom";
import { IconGraduationCap } from "./Icons";
import { POJOKBERKAH_LINKS } from "../constants/pojokberkahLinks";
import "./LoginForm.css";

/**
 * Shell bersama untuk halaman autentikasi & pendaftaran publik:
 * Topbar merek TKA Tryout + 1 kartu terpusat + slot kartu tambahan + footer bersih.
 */
function AuthPageShell({
  topLinkTo = "/login",
  topLinkLabel = "Masuk",
  wide = false,
  belowCard = null,
  children,
}) {
  return (
    <main className="login-page">
      <div className={`login-stack${wide ? " is-wide" : ""}`}>
        <header className="login-topbar">
          <Link to="/login" className="login-brand-inline">
            <span className="login-brand-badge" aria-hidden="true">
              <IconGraduationCap size={18} />
            </span>
            <span>TKA Tryout</span>
          </Link>

          {topLinkTo && topLinkLabel && (
            <Link to={topLinkTo} className="login-catalog-link">
              {topLinkLabel}
            </Link>
          )}
        </header>

        <section className="login-card">{children}</section>

        {belowCard}

        <footer className="login-footer-links" aria-label="Tautan informasi">
          <a
            href={POJOKBERKAH_LINKS.home}
            target="_blank"
            rel="noopener noreferrer"
          >
            Tentang aplikasi
          </a>
          <a
            href={POJOKBERKAH_LINKS.help}
            target="_blank"
            rel="noopener noreferrer"
          >
            Bantuan
          </a>
          <a
            href={POJOKBERKAH_LINKS.terms}
            target="_blank"
            rel="noopener noreferrer"
          >
            Syarat
          </a>
          <a
            href={POJOKBERKAH_LINKS.privacy}
            target="_blank"
            rel="noopener noreferrer"
          >
            Privasi
          </a>
        </footer>
      </div>
    </main>
  );
}

export default AuthPageShell;
