import { useState } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import toast from "react-hot-toast";
import { useAuth } from "../auth/AuthContext";
import AuthPageShell from "../components/AuthPageShell";
import { acceptOrgInvite } from "../services/api";

function AcceptInvitePage() {
  const [searchParams] = useSearchParams();
  const token = (searchParams.get("token") || "").trim();
  const { user, refreshUser } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);

  const loginRedirect = `/login?next=${encodeURIComponent(
    `${location.pathname}${location.search}`
  )}`;

  const handleAccept = async () => {
    if (!token) {
      toast.error("Token undangan tidak ditemukan di tautan.");
      return;
    }
    setLoading(true);
    try {
      const res = await acceptOrgInvite(token);
      await refreshUser();
      toast.success(
        `Berhasil bergabung ke ${res?.organization_name || "organisasi"} sebagai ${res?.role || "anggota"}.`
      );
      navigate("/dashboard", { replace: true });
    } catch (err) {
      toast.error(err.message || "Gagal menerima undangan.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthPageShell
      topLinkTo={user ? "/dashboard" : "/login"}
      topLinkLabel={user ? "Dashboard" : "Masuk"}
    >
      <div className="login-form-header">
        <h1>Terima Undangan Organisasi</h1>
        <p className="login-form-subtitle">
          Konfirmasi keanggotaan untuk terhubung ke sekolah atau lembaga
          pengirim. Undangan guru memerlukan email terverifikasi yang cocok.
        </p>
      </div>

      {!token ? (
        <div className="login-error-banner" role="alert">
          Token undangan tidak ditemukan. Pastikan Anda membuka tautan lengkap
          dari email atau admin sekolah.
        </div>
      ) : !user ? (
        <div className="login-stack-actions">
          <div className="login-info-banner" role="status">
            Silakan masuk terlebih dahulu (atau daftar akun dengan email yang
            diundang) untuk menerima undangan ini.
          </div>
          <Link to={loginRedirect} className="login-submit-btn login-btn-link">
            Masuk untuk Menerima Undangan
          </Link>
          <Link to="/register" className="login-outline-btn">
            Belum punya akun? Daftar di sini
          </Link>
        </div>
      ) : (
        <div className="login-stack-actions">
          <div className="login-info-banner" role="status">
            Masuk sebagai <strong>{user.full_name || user.username}</strong>
            {user.email ? ` (${user.email})` : ""}.
          </div>
          <button
            type="button"
            className="login-submit-btn"
            onClick={handleAccept}
            disabled={loading}
          >
            {loading ? "Memproses..." : "Terima Undangan & Bergabung"}
          </button>
          <Link to="/dashboard" className="login-outline-btn">
            Kembali ke Dashboard
          </Link>
        </div>
      )}
    </AuthPageShell>
  );
}

export default AcceptInvitePage;
