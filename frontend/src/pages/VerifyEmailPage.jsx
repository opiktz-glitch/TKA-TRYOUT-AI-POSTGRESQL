import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import toast from "react-hot-toast";
import AuthPageShell from "../components/AuthPageShell";
import { resendVerification, verifyEmail } from "../services/api";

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
    <AuthPageShell topLinkTo="/login" topLinkLabel="Masuk">
      <div className="login-form-header">
        <h1>Verifikasi Email</h1>
        <p className="login-form-subtitle">
          Verifikasi membuka akses penuh untuk mengerjakan tryout dan latihan.
        </p>
      </div>

      {status === "loading" && (
        <div className="login-info-banner" role="status">
          Memverifikasi tautan email Anda...
        </div>
      )}

      {status === "success" && (
        <div className="login-stack-actions">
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

          <p className="login-register-row">
            <Link to="/login">Kembali ke halaman Masuk</Link>
          </p>
        </div>
      )}
    </AuthPageShell>
  );
}

export default VerifyEmailPage;
