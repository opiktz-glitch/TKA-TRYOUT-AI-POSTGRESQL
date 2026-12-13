import { useState } from "react";
import { Link } from "react-router-dom";
import toast from "react-hot-toast";
import { IconEye, IconEyeOff, IconGraduationCap } from "../components/Icons";
import TurnstileWidget from "../components/TurnstileWidget";
import { registerPublic, resendVerification } from "../services/api";
import { POJOKBERKAH_LINKS } from "../constants/pojokberkahLinks";
import "../components/LoginForm.css";

function RegisterPage() {
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [joinCode, setJoinCode] = useState("");
  const [agreeTerms, setAgreeTerms] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [turnstileToken, setTurnstileToken] = useState(null);
  const [turnstileResetKey, setTurnstileResetKey] = useState(0);
  const [loading, setLoading] = useState(false);
  const [registeredEmail, setRegisteredEmail] = useState("");
  const [joinStatus, setJoinStatus] = useState(null);
  const [resending, setResending] = useState(false);

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!fullName.trim() || !email.trim() || password.length < 8) {
      toast.error("Nama, email valid, dan kata sandi minimal 8 karakter wajib diisi.");
      return;
    }
    if (!agreeTerms) {
      toast.error("Anda wajib menyetujui Syarat & Ketentuan serta Kebijakan Privasi.");
      return;
    }

    setLoading(true);
    try {
      const res = await registerPublic({
        full_name: fullName.trim(),
        email: email.trim(),
        password,
        agree_terms: agreeTerms,
        turnstile_token: turnstileToken,
        join_code: joinCode.trim() || null,
      });
      setRegisteredEmail(email.trim().toLowerCase());
      setJoinStatus(res?.join_status || null);
      toast.success(res?.message || "Pendaftaran berhasil.");
    } catch (err) {
      toast.error(err.message || "Pendaftaran gagal.");
      setTurnstileResetKey((k) => k + 1);
      setTurnstileToken(null);
    } finally {
      setLoading(false);
    }
  };

  const handleResend = async () => {
    if (!registeredEmail) return;
    setResending(true);
    try {
      const res = await resendVerification(registeredEmail);
      toast.success(res?.message || "Tautan verifikasi baru dikirim.");
    } catch (err) {
      toast.error(err.message || "Gagal mengirim ulang verifikasi.");
    } finally {
      setResending(false);
    }
  };

  return (
    <main className="login-page">
      <div className="login-shell">
        <section className="login-brand-panel" aria-label="Tentang pendaftaran">
          <div className="login-brand-mark">
            <span className="login-brand-icon" aria-hidden="true">
              <IconGraduationCap size={20} />
            </span>
            <span>TKA Tryout</span>
          </div>

          <div className="login-brand-copy">
            <h2 className="login-brand-title">
              Mulai berlatih tryout dan soal mandiri secara gratis.
            </h2>
            <p className="login-brand-desc">
              Daftar akun umum untuk mengerjakan paket latihan publik, atau
              masukkan kode gabung bila sekolah atau bimbingan belajar Anda sudah
              terdaftar.
            </p>
          </div>

          <ul className="login-highlights">
            <li>Akses tryout &amp; latihan publik setelah verifikasi email</li>
            <li>Riwayat nilai dan analisis kelemahan per materi</li>
            <li>Dapat bergabung ke sekolah kapan saja dengan kode gabung</li>
          </ul>
        </section>

        <section className="login-form-panel">
          {registeredEmail ? (
            <div>
              <div className="login-form-header">
                <h1 id="register-done-heading">Periksa Email Anda</h1>
                <p className="login-form-subtitle">
                  Kami telah mengirim tautan verifikasi ke{" "}
                  <strong>{registeredEmail}</strong>.
                </p>
              </div>
              <div className="login-info-banner" role="status">
                Buka tautan verifikasi untuk mengaktifkan pengerjaan tryout dan
                latihan. Jika tidak terlihat di kotak masuk, periksa folder{" "}
                <strong>Spam / Promosi</strong>.
              </div>
              {joinStatus === "PENDING" && (
                <p className="login-field-hint">
                  Permintaan gabung sekolah Anda telah dikirim dan menunggu
                  persetujuan admin/guru.
                </p>
              )}
              {joinStatus === "JOINED" && (
                <p className="login-field-hint">
                  Akun Anda langsung tergabung ke sekolah berdasarkan kode gabung.
                </p>
              )}
              <div className="login-stack-actions">
                <button
                  type="button"
                  className="login-submit-btn"
                  onClick={handleResend}
                  disabled={resending}
                >
                  {resending ? "Mengirim ulang..." : "Kirim Ulang Email Verifikasi"}
                </button>
                <Link to="/login" className="login-secondary-link">
                  Kembali ke halaman Masuk
                </Link>
              </div>
            </div>
          ) : (
            <>
              <div className="login-form-header">
                <h1 id="register-heading">Daftar Akun Baru</h1>
                <p className="login-form-subtitle">
                  Buat akun siswa umum atau gabung ke sekolah dengan kode.
                </p>
              </div>

              <form aria-labelledby="register-heading" onSubmit={handleSubmit}>
                <div className="login-field">
                  <label htmlFor="reg-fullname">Nama Lengkap</label>
                  <input
                    id="reg-fullname"
                    name="full_name"
                    type="text"
                    className="login-input"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Contoh: Siti Rahmawati"
                    autoComplete="name"
                    enterKeyHint="next"
                    required
                  />
                </div>

                <div className="login-field">
                  <label htmlFor="reg-email">Alamat Email</label>
                  <span id="reg-email-hint" className="login-field-hint">
                    Dipakai untuk masuk dan verifikasi akun.
                  </span>
                  <input
                    id="reg-email"
                    name="email"
                    type="email"
                    className="login-input"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="nama@email.com"
                    autoComplete="username"
                    spellCheck={false}
                    aria-describedby="reg-email-hint"
                    enterKeyHint="next"
                    required
                  />
                </div>

                <div className="login-field">
                  <label htmlFor="reg-password">Kata Sandi</label>
                  <span id="reg-password-hint" className="login-field-hint">
                    Minimal 8 karakter.
                  </span>
                  <div className="login-password-wrap">
                    <input
                      id="reg-password"
                      name="password"
                      type={showPassword ? "text" : "password"}
                      className="login-input"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="Minimal 8 karakter"
                      autoComplete="new-password"
                      minLength={8}
                      aria-describedby="reg-password-hint"
                      enterKeyHint="next"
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

                <div className="login-field">
                  <label htmlFor="reg-joincode">
                    Punya kode sekolah/les? (Opsional)
                  </label>
                  <input
                    id="reg-joincode"
                    name="join_code"
                    type="text"
                    className="login-input"
                    value={joinCode}
                    onChange={(e) => setJoinCode(e.target.value)}
                    placeholder="Kosongkan jika daftar sebagai peserta umum"
                    autoComplete="off"
                    spellCheck={false}
                    enterKeyHint="done"
                  />
                </div>

                <label className="login-checkbox-row">
                  <input
                    type="checkbox"
                    checked={agreeTerms}
                    onChange={(e) => setAgreeTerms(e.target.checked)}
                    required
                  />
                  <span>
                    Saya menyetujui{" "}
                    <a
                      href={POJOKBERKAH_LINKS.terms}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      Syarat &amp; Ketentuan
                    </a>{" "}
                    serta{" "}
                    <a
                      href={POJOKBERKAH_LINKS.privacy}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      Kebijakan Privasi
                    </a>
                    .
                  </span>
                </label>

                <TurnstileWidget
                  onToken={setTurnstileToken}
                  resetKey={turnstileResetKey}
                />

                <button
                  type="submit"
                  className="login-submit-btn"
                  disabled={loading}
                >
                  {loading ? "Mendaftarkan akun..." : "Daftar Akun"}
                </button>
              </form>

              <p className="login-help-note">
                Sudah punya akun? <Link to="/login">Masuk di sini</Link>.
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
              </div>
            </>
          )}
        </section>
      </div>
    </main>
  );
}

export default RegisterPage;
