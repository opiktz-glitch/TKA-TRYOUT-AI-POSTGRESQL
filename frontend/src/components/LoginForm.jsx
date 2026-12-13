import { useState } from "react";
import { Link } from "react-router-dom";
import toast from "react-hot-toast";
import { IconEye, IconEyeOff } from "./Icons";
import AuthPageShell from "./AuthPageShell";


function LoginForm({
  onLogin,
  infoMessage
}) {

  const [username, setUsername] =
    useState("");

  const [password, setPassword] =
    useState("");

  const [showPassword, setShowPassword] =
    useState(false);

  const [loading, setLoading] =
    useState(false);

  const handleSubmit = async (
    event
  ) => {

    event.preventDefault();

    if (!username.trim() || !password) {

      toast.error("Nama pengguna dan kata sandi harus diisi");

      return;

    }


    setLoading(true);


    try {

      const result =
        await onLogin(
          username.trim(),
          password
        );


      if (!result.success) {

        toast.error(result.message ||
          "Nama pengguna atau kata sandi salah");

      }

      // Kalau berhasil, tidak perlu menampilkan apa pun di
      // sini — AuthContext akan meng-update state user, dan
      // App.jsx otomatis mengarahkan ke /dashboard.

    } catch (error) {

      toast.error(error.message ||
        "Tidak dapat terhubung ke server");

    } finally {

      setLoading(false);

    }

  };


  const schoolCard = (
    <section
      className="login-school-card"
      aria-label="Pendaftaran sekolah atau lembaga"
    >
      <div className="login-school-copy">
        <strong className="login-school-title">
          Untuk Sekolah &amp; Lembaga
        </strong>
        <p className="login-school-desc">
          Kelola kelas, bank soal, dan tryout mandiri.
        </p>
      </div>

      <Link to="/daftar-organisasi" className="login-school-btn">
        Daftarkan Sekolah
      </Link>
    </section>
  );

  return (
    <AuthPageShell
      topLinkTo="/katalog"
      topLinkLabel="Katalog Publik"
      belowCard={schoolCard}
    >
      <div className="login-form-header">
        <h1 id="login-heading">Masuk ke akun Anda</h1>
        <p className="login-form-subtitle">
          Ruang tryout terukur dan latihan mandiri dalam satu tempat.
        </p>
      </div>

      {/* PESAN INFO — mis. setelah SECRET_KEY diganti admin dan
          semua orang di-logout paksa (lihat AdminSettings.jsx). */}
      {infoMessage && (
        <div className="login-info-banner" role="status">
          {infoMessage}
        </div>
      )}

      <form aria-labelledby="login-heading" onSubmit={handleSubmit}>
        <div className="login-field">
          <label htmlFor="login-username">Username atau Email</label>
          <input
            id="login-username"
            name="username"
            type="text"
            className="login-input"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            placeholder="Masukkan username atau email"
            autoComplete="username"
            autoCorrect="off"
            autoCapitalize="none"
            spellCheck={false}
            enterKeyHint="next"
            required
          />
        </div>

        <div className="login-field">
          <div className="login-field-head">
            <label htmlFor="login-password">Kata Sandi</label>
            <Link to="/lupa-password" className="login-forgot-link">
              Lupa kata sandi?
            </Link>
          </div>

          <div className="login-password-wrap">
            <input
              id="login-password"
              name="password"
              type={showPassword ? "text" : "password"}
              className="login-input"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Masukkan kata sandi"
              autoComplete="current-password"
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
          {loading ? "Memeriksa akun..." : "Masuk"}
        </button>
      </form>

      <p className="login-register-row">
        Belum punya akun?{" "}
        <Link to="/register">Daftar akun baru</Link>
      </p>

      <p className="login-help-note">
        Akun dibuatkan sekolah tanpa email? Hubungi guru atau administrator
        sekolah bila lupa kata sandi.
      </p>
    </AuthPageShell>
  );

}


export default LoginForm;
