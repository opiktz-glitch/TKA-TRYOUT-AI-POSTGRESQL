import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import toast from "react-hot-toast";
import { IconGraduationCap } from "../components/Icons";
import { resendVerification, verifyEmail } from "../services/api";
import "../components/LoginForm.css";

function VerifyEmailPage() {
  const [searchParams] = useSearchParams();
  const token = (searchParams.get("token") || "").trim();

  const [status, setStatus] = useState(token ? "loading" : "missing");
  const [message, setMessage] = useState("");
  const [resendEmail, setResendEmail] = useState("");
  const [resending, setResending] = useState(false);

  useEffect(() => {
    if (!token) return;
    let active = true;
    verifyEmail(token)
      .then((res) => {
        if (!active) return;
        setStatus("success");
        setMessage(res?.message || "Email Anda berhasil diverifikasi.");
      })
      .catch((err) => {
        if (!active) return;
        setStatus("error");
        setMessage(err.message || "Tautan verifikasi tidak valid atau kedaluwarsa.");
      });
    return () => {
      active = false;
    };
  }, [token]);

  const handleResend = async (event) => {
    event.preventDefault();
    if (!resendEmail.trim()) {
      toast.error("Masukkan alamat email Anda.");
      return;
    }
    setResending(true);
    try {
      const res = await resendVerification(resendEmail.trim());
      toast.success(res?.message || "Tautan verifikasi baru telah dikirim.");
    } catch (err) {
      toast.error(err.message || "Gagal mengirim ulang verifikasi.");
    } finally {
      setResending(false);
    }
  };

  return (
    <main className="login-page">
      <div className="login-shell">
        <section className="login-brand-panel" aria-label="Verifikasi email">
          <div className="login-brand-mark">
            <span className="login-brand-icon" aria-hidden="true">
              <IconGraduationCap size={20} />
            </span>
            <span>TKA Tryout</span>
          </div>

          <div className="login-brand-copy">
            <h2 className="login-brand-title">Verifikasi alamat email akun Anda.</h2>
            <p className="login-brand-desc">
              Verifikasi memastikan akun Anda terlindungi dan membuka akses penuh
              untuk mengerjakan tryout serta latihan.
            </p>
          </div>
        </section>

        <section className="login-form-panel">
          <div className="login-form-header">
            <h1>Verifikasi Email</h1>
          </div>

          {status === "loading" && (
            <div className="login-info-banner" role="status">
              Memverifikasi tautan email Anda...
            </div>
          )}

          {status === "success" && (
            <div>
              <div className="login-info-banner" role="status">
                {message}
              </div>
              <Link to="/login" className="login-submit-btn login-btn-link">
                Masuk ke Aplikasi
              </Link>
            </div>
          )}

          {(status === "error" || status === "missing") && (
            <div>
              <div className="login-error-banner" role="alert">
                {status === "missing"
                  ? "Token verifikasi tidak ditemukan di tautan."
                  : message}
              </div>

              <form onSubmit={handleResend}>
                <div className="login-field">
                  <label htmlFor="resend-email">Kirim Ulang Tautan Verifikasi</label>
                  <input
                    id="resend-email"
                    type="email"
                    className="login-input"
                    value={resendEmail}
                    onChange={(e) => setResendEmail(e.target.value)}
                    placeholder="nama@email.com"
                    autoComplete="username"
                    spellCheck={false}
                    required
                  />
                </div>
                <button
                  type="submit"
                  className="login-submit-btn"
                  disabled={resending}
                >
                  {resending ? "Mengirim..." : "Kirim Ulang Verifikasi"}
                </button>
              </form>

              <p className="login-help-note">
                <Link to="/login">Kembali ke halaman Masuk</Link>
              </p>
            </div>
          )}
        </section>
      </div>
    </main>
  );
}

export default VerifyEmailPage;
