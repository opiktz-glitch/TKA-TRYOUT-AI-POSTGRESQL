import { Link } from "react-router-dom";
import { IconGraduationCap } from "../components/Icons";
import "../components/LoginForm.css";

function PublicInfoShell({ title, subtitle, children }) {
  return (
    <main className="public-doc-page">
      <div className="public-doc-card">
        <header className="public-doc-header">
          <div className="public-doc-brand">
            <span className="login-brand-icon" aria-hidden="true">
              <IconGraduationCap size={18} />
            </span>
            <span>TKA Tryout</span>
          </div>
          <h1>{title}</h1>
          {subtitle && <p className="public-doc-subtitle">{subtitle}</p>}
        </header>

        <div className="public-doc-body">{children}</div>

        <footer className="public-doc-footer">
          <Link to="/login">Masuk</Link>
          <Link to="/register">Daftar Akun</Link>
          <Link to="/katalog">Katalog Publik</Link>
          <Link to="/bantuan">Bantuan</Link>
          <Link to="/syarat">Syarat</Link>
          <Link to="/privasi">Privasi</Link>
        </footer>
      </div>
    </main>
  );
}

export function HelpPage() {
  return (
    <PublicInfoShell
      title="Bantuan & Cara Kerja TKA Tryout"
      subtitle="Panduan singkat bagi siswa umum, siswa sekolah, dan pengajar."
    >
      <section>
        <h2>1. Pengguna Umum (Belajar Mandiri)</h2>
        <ul>
          <li>Daftar melalui halaman <Link to="/register">Daftar Akun</Link> menggunakan email aktif.</li>
          <li>Buka tautan verifikasi yang dikirim ke email (cek folder Spam bila perlu).</li>
          <li>Setelah terverifikasi, Anda dapat langsung mengerjakan paket Tryout &amp; Latihan publik.</li>
        </ul>
      </section>
      <section>
        <h2>2. Siswa &amp; Guru Sekolah / Bimbingan Belajar</h2>
        <ul>
          <li>Jika sudah memiliki akun dari sekolah, langsung masuk menggunakan <strong>Username atau Email</strong>.</li>
          <li>Jika memiliki <strong>kode gabung</strong> sekolah/les, masukkan saat pendaftaran atau setelah login.</li>
          <li>Lupa kata sandi? Gunakan <Link to="/lupa-password">Lupa Kata Sandi</Link> (untuk akun ber-email) atau hubungi admin sekolah.</li>
        </ul>
      </section>
    </PublicInfoShell>
  );
}

export function TermsPage() {
  return (
    <PublicInfoShell
      title="Syarat & Ketentuan"
      subtitle="Ketentuan penggunaan layanan TKA Tryout."
    >
      <p>
        Dengan membuat akun atau menggunakan layanan TKA Tryout, Anda setuju untuk
        menggunakan platform secara jujur, tidak membagikan akun saat ujian berlangsung,
        dan menjaga kerahasiaan kredensial Anda.
      </p>
      <p>
        Konten soal dan paket tryout milik sekolah atau organisasi tidak boleh disebarluaskan
        tanpa izin pemiliknya.
      </p>
    </PublicInfoShell>
  );
}

export function PrivacyPage() {
  return (
    <PublicInfoShell
      title="Kebijakan Privasi"
      subtitle="Ringkasan pengelolaan data pengguna di TKA Tryout."
    >
      <p>
        Kami menyimpan data akun (nama, username/email, dan riwayat pengerjaan tryout/latihan)
        hanya untuk menyelenggarakan pembelajaran, penilaian, dan pelaporan akademik.
      </p>
      <p>
        Data peserta di dalam suatu sekolah/organisasi terisolasi dan hanya dapat diakses
        oleh pengajar atau admin organisasi terkait.
      </p>
    </PublicInfoShell>
  );
}
