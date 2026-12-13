import { useState } from "react";
import { Link } from "react-router-dom";
import toast from "react-hot-toast";
import AuthPageShell from "../components/AuthPageShell";
import TurnstileWidget from "../components/TurnstileWidget";
import { forgotPassword } from "../services/api";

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
    <AuthPageShell topLinkTo="/login" topLinkLabel="Masuk">
      <div className="login-form-header">
        <h1 id="forgot-heading">Lupa Kata Sandi</h1>
        <p className="login-form-subtitle">
          Masukkan email akun Anda. Tautan reset berlaku 45 menit dan hanya
          dapat dipakai satu kali.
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

      <p className="login-register-row">
        Ingat kata sandi Anda? <Link to="/login">Kembali ke Masuk</Link>
      </p>

      <p className="login-help-note">
        Akun dibuatkan guru tanpa email? Hubungi guru atau administrator sekolah
        untuk mengatur ulang kata sandi Anda.
      </p>
    </AuthPageShell>
  );
}

export default ForgotPasswordPage;
