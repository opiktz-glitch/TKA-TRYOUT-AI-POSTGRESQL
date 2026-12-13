import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import toast from "react-hot-toast";
import { IconEye, IconEyeOff } from "../components/Icons";
import AuthPageShell from "../components/AuthPageShell";
import { resetPassword } from "../services/api";

function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const token = (searchParams.get("token") || "").trim();

  const [newPassword, setNewPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [done, setDone] = useState(false);

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!token) {
      toast.error("Token reset kata sandi tidak ditemukan di URL.");
      return;
    }
    if (newPassword.length < 8) {
      toast.error("Kata sandi baru minimal 8 karakter.");
      return;
    }

    setLoading(true);
    try {
      const res = await resetPassword(token, newPassword);
      setDone(true);
      toast.success(res?.message || "Kata sandi berhasil diperbarui.");
    } catch (err) {
      toast.error(err.message || "Gagal memperbarui kata sandi.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthPageShell topLinkTo="/login" topLinkLabel="Masuk">
      <div className="login-form-header">
        <h1 id="reset-heading">Buat Kata Sandi Baru</h1>
        <p className="login-form-subtitle">
          Masukkan kata sandi baru minimal 8 karakter. Sesi login lama di
          perangkat lain akan otomatis dicabut.
        </p>
      </div>

      {!token ? (
        <div className="login-error-banner" role="alert">
          Tautan reset tidak lengkap atau token hilang. Silakan ajukan ulang
          di halaman <Link to="/lupa-password">Lupa Kata Sandi</Link>.
        </div>
      ) : done ? (
        <div className="login-stack-actions">
          <div className="login-info-banner" role="status">
            Kata sandi berhasil diperbarui. Silakan masuk menggunakan kata
            sandi baru Anda.
          </div>
          <Link to="/login" className="login-submit-btn login-btn-link">
            Masuk Sekarang
          </Link>
        </div>
      ) : (
        <form aria-labelledby="reset-heading" onSubmit={handleSubmit}>
          <div className="login-field">
            <label htmlFor="reset-password">Kata Sandi Baru</label>
            <span id="reset-password-hint" className="login-field-hint">
              Minimal 8 karakter.
            </span>
            <div className="login-password-wrap">
              <input
                id="reset-password"
                name="new_password"
                type={showPassword ? "text" : "password"}
                className="login-input"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="Minimal 8 karakter"
                autoComplete="new-password"
                minLength={8}
                aria-describedby="reset-password-hint"
                enterKeyHint="done"
                required
              />
              <button
                type="button"
                className="login-password-toggle"
                aria-label={
                  showPassword
                    ? "Sembunyikan kata sandi"
                    : "Tampilkan kata sandi"
                }
                aria-pressed={showPassword}
                onClick={() => setShowPassword((prev) => !prev)}
              >
                {showPassword ? (
                  <IconEyeOff size={18} />
                ) : (
                  <IconEye size={18} />
                )}
              </button>
            </div>
          </div>

          <button
            type="submit"
            className="login-submit-btn"
            disabled={loading}
          >
            {loading ? "Menyimpan..." : "Simpan Kata Sandi Baru"}
          </button>
        </form>
      )}
    </AuthPageShell>
  );
}

export default ResetPasswordPage;
