import { useState } from "react";
import { Link } from "react-router-dom";
import toast from "react-hot-toast";
import { IconGraduationCap } from "../components/Icons";
import TurnstileWidget from "../components/TurnstileWidget";
import { forgotPassword } from "../services/api";
import "../components/LoginForm.css";

function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [turnstileToken, setTurnstileToken] = useState(null);
  const [turnstileResetKey, setTurnstileResetKey] = useState(0);
  const [loading, setLoading] = useState(false);
  const [submitted, setSubmitted] = useState(false);

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!email.trim()) {
      toast.error("Alamat email wajib diisi.");
      return;
    }

    setLoading(true);
    try {
      const res = await forgotPassword(email.trim(), turnstileToken);
      setSubmitted(true);
      toast.success(
        res?.message || "Jika email terdaftar, tautan reset kata sandi telah dikirim."
      );
    } catch (err) {
      toast.error(err.message || "Gagal memproses permintaan.");
      setTurnstileResetKey((k) => k + 1);
      setTurnstileToken(null);
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="login-page">
      <div className="login-shell">
        <section className="login-brand-panel" aria-label="Bantuan reset kata sandi">
          <div className="login-brand-mark">
            <span className="login-brand-icon" aria-hidden="true">
              <IconGraduationCap size={20} />
            </span>
            <span>TKA Tryout</span>
          </div>

          <div className="login-brand-copy">
            <h2 className="login-brand-title">
              Pulihkan akses akun Anda dengan aman.
            </h2>
            <p className="login-brand-desc">
              Tautan pengaturan ulang kata sandi hanya berlaku 45 menit dan
              hanya bisa digunakan satu kali.
            </p>
          </div>

          <ul className="login-highlights">
            <li>Jika akun dibuat guru tanpa email, minta reset ke admin/guru</li>
            <li>Periksa folder Spam bila email belum masuk dalam 1–2 menit</li>
          </ul>
        </section>

        <section className="login-form-panel">
          <div className="login-form-header">
            <h1 id="forgot-heading">Lupa Kata Sandi</h1>
            <p className="login-form-subtitle">
              Masukkan email akun Anda untuk menerima tautan reset.
            </p>
          </div>

          {submitted && (
            <div className="login-info-banner" role="status">
              Jika email tersebut terdaftar dan aktif, tautan reset kata sandi
              telah dikirim. Silakan cek kotak masuk atau folder Spam.
            </div>
          )}

          <form aria-labelledby="forgot-heading" onSubmit={handleSubmit}>
            <div className="login-field">
              <label htmlFor="fp-email">Alamat Email</label>
              <input
                id="fp-email"
                name="email"
                type="email"
                className="login-input"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="nama@email.com"
                autoComplete="username"
                spellCheck={false}
                enterKeyHint="done"
                required
              />
            </div>

            <TurnstileWidget
              onToken={setTurnstileToken}
              resetKey={turnstileResetKey}
            />

            <button
              type="submit"
              className="login-submit-btn"
              disabled={loading}
            >
              {loading ? "Mengirim tautan..." : "Kirim Tautan Reset"}
            </button>
          </form>

          <p className="login-help-note">
            Ingat kata sandi Anda? <Link to="/login">Kembali ke Masuk</Link>.
          </p>
        </section>
      </div>
    </main>
  );
}

export default ForgotPasswordPage;
