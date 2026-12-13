import { useState } from "react";
import { Link } from "react-router-dom";
import toast from "react-hot-toast";
import { IconEye, IconEyeOff, IconGraduationCap } from "./Icons";
import { POJOKBERKAH_LINKS } from "../constants/pojokberkahLinks";
import "./LoginForm.css";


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


  return (

    <main className="login-page">

      <div className="login-shell">

        <section className="login-brand-panel" aria-label="Tentang aplikasi">

          <div className="login-brand-mark">
            <span className="login-brand-icon" aria-hidden="true">
              <IconGraduationCap size={20} />
            </span>
            <span>TKA Tryout</span>
          </div>

          <div className="login-brand-copy">
            <h2 className="login-brand-title">
              Ruang ujian terukur dan latihan mandiri dalam satu tempat.
            </h2>
            <p className="login-brand-desc">
              Dirancang untuk siswa, guru, dan sekolah dalam menyiapkan evaluasi
              akademik yang rapi dan mudah dipantau.
            </p>
          </div>

          <ul className="login-highlights">
            <li>Tryout resmi berbatas waktu dan riwayat nilai lengkap</li>
            <li>Latihan mandiri per materi dengan pembahasan langsung</li>
            <li>Rekap hasil dan analisis butir soal untuk guru dan admin</li>
          </ul>

        </section>

        <section className="login-form-panel">

          <div className="login-form-header">
            <h1 id="login-heading">Masuk ke akun Anda</h1>
            <p className="login-form-subtitle">
              Gunakan username atau email yang terdaftar.
            </p>
          </div>

          {/* PESAN INFO — mis. setelah SECRET_KEY diganti admin dan
              semua orang di-logout paksa (lihat AdminSettings.jsx).
              Bukan error, jadi dibedakan gayanya dari pesan error. */}

          {infoMessage && (

            <div className="login-info-banner" role="status">
              {infoMessage}
            </div>

          )}


          <form
            aria-labelledby="login-heading"
            onSubmit={handleSubmit}
          >

            <div className="login-field">

              <label htmlFor="login-username">
                Username atau Email
              </label>

              <input
                id="login-username"
                name="username"
                type="text"
                className="login-input"
                value={username}
                onChange={(e) =>
                  setUsername(
                    e.target.value
                  )
                }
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

              <label htmlFor="login-password">
                Kata Sandi
              </label>

              <div className="login-password-wrap">

                <input
                  id="login-password"
                  name="password"
                  type={showPassword ? "text" : "password"}
                  className="login-input"
                  value={password}
                  onChange={(e) =>
                    setPassword(
                      e.target.value
                    )
                  }
                  placeholder="Masukkan kata sandi"
                  autoComplete="current-password"
                  enterKeyHint="done"
                  required
                />

                <button
                  type="button"
                  className="login-password-toggle"
                  aria-label={showPassword ? "Sembunyikan kata sandi" : "Tampilkan kata sandi"}
                  aria-pressed={showPassword}
                  onClick={() => setShowPassword((prev) => !prev)}
                >
                  {showPassword ? <IconEyeOff size={18} /> : <IconEye size={18} />}
                </button>

              </div>

            </div>


            <button
              type="submit"
              className="login-submit-btn"
              disabled={loading}
            >

              {loading
                ? "Memeriksa akun..."
                : "Masuk"}

            </button>

          </form>

          <div className="login-auth-links">
            <Link to="/register">Daftar akun baru</Link>
            <Link to="/lupa-password">Lupa kata sandi?</Link>
          </div>

          <p className="login-help-note">
            Akun dibuatkan sekolah tanpa email? Hubungi guru atau administrator
            sekolah bila lupa kata sandi.
          </p>

          <div className="login-external-links">
            <a
              href={POJOKBERKAH_LINKS.home}
              target="_blank"
              rel="noopener noreferrer"
            >
              Tentang aplikasi
            </a>
            <span aria-hidden="true">·</span>
            <a
              href={POJOKBERKAH_LINKS.help}
              target="_blank"
              rel="noopener noreferrer"
            >
              Bantuan
            </a>
            <span aria-hidden="true">·</span>
            <Link to="/katalog">Katalog Publik</Link>
            <span aria-hidden="true">·</span>
            <Link to="/daftar-organisasi">Daftarkan Sekolah</Link>
            <span aria-hidden="true">·</span>
            <a
              href={POJOKBERKAH_LINKS.terms}
              target="_blank"
              rel="noopener noreferrer"
            >
              Syarat
            </a>
            <span aria-hidden="true">·</span>
            <a
              href={POJOKBERKAH_LINKS.privacy}
              target="_blank"
              rel="noopener noreferrer"
            >
              Privasi
            </a>
          </div>

        </section>

      </div>

    </main>

  );

}


export default LoginForm;
