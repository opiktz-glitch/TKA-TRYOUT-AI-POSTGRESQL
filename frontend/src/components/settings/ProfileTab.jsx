import { useState } from "react";
import { useNavigate } from "react-router-dom";
import "./settings.css";

import { IconUser, IconKey } from "../Icons";
import { updateMyAccountProfile } from "../../services/api";
import { useAuth } from "../../auth/AuthContext";
import AccountPrivacyCard from "./AccountPrivacyCard";
import MyAiConfigCard from "./MyAiConfigCard";

// ======================================================
// TAB "PROFIL SAYA" (Pengaturan)
//
// Kartu akun (read-only + tombol ubah password) dan form edit
// nama lengkap. Semua state-nya milik tab ini sendiri -- tidak
// ada yang dipakai tab lain di AdminSettings.jsx.
// ======================================================

function ProfileTab() {
  const navigate = useNavigate();
  const { user, refreshUser } = useAuth();

  const [fullName, setFullName] = useState(user?.full_name || "");
  const [email, setEmail] = useState(user?.email || "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  function handleCancel() {
    navigate(-1);
  }

  async function handleSubmit(event) {
    event.preventDefault();

    setError("");
    setSuccess("");

    if (!fullName.trim()) {
      setError("Nama lengkap wajib diisi");
      return;
    }

    try {
      setSaving(true);

      const result = await updateMyAccountProfile(
        fullName.trim(),
        email.trim()
      );

      await refreshUser();

      setSuccess(result.message || "Profil berhasil diperbarui");
    } catch (err) {
      setError(err.message || "Gagal memperbarui profil");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="settings-grid is-profile">

      {/* KARTU AKUN (read-only) + tombol ubah password */}

      <div className="dashboard-card settings-card">
        <div className="settings-account">
          <div className="settings-avatar">
            <IconUser size={24} />
          </div>

          <div className="settings-account-details">
            <strong className="settings-account-name">{user?.full_name}</strong>
            <div className="settings-account-meta">
              @{user?.username} &middot; {user?.role}
            </div>
          </div>
        </div>

        <button
          type="button"
          className="secondary-button settings-full"
          onClick={() => navigate("/change-password")}
        >
          <IconKey size={15} />
          Ubah Password
        </button>
      </div>

      {/* FORM EDIT PROFIL */}

      <div className="dashboard-card settings-card">

        <h2>Edit Profil</h2>
        <p className="settings-desc">
          Username dan role tidak bisa diubah di sini.
        </p>

        {error && (
          <div className="form-error-message">
            {error}
          </div>
        )}

        {success && (
          <div className="success-message">
            {success}
          </div>
        )}

        <form onSubmit={handleSubmit}>

          <div className="settings-fields">
            <div className="form-group">
              <label htmlFor="profile-full-name">Nama Lengkap</label>
              <input
                id="profile-full-name"
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Masukkan nama lengkap"
                required
              />
            </div>

            <div className="form-group">
              <label htmlFor="profile-email">Email</label>
              <input
                id="profile-email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="contoh@sekolah.sch.id"
              />
            </div>

            <div className="form-group">
              <label htmlFor="profile-username">Username</label>
              <input
                id="profile-username"
                type="text"
                value={user?.username || ""}
                disabled
              />
            </div>
          </div>

          <div className="settings-form-actions">
            <button
              type="button"
              className="secondary-button"
              disabled={saving}
              onClick={handleCancel}
            >
              Batal
            </button>

            <button
              type="submit"
              className="primary-button"
              disabled={saving}
            >
              {saving ? "Menyimpan..." : "Simpan Perubahan"}
            </button>
          </div>

        </form>
      </div>

      <MyAiConfigCard />

      <AccountPrivacyCard />
    </div>
  );
}

export default ProfileTab;
