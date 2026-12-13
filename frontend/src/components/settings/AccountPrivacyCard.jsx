import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import toast from "react-hot-toast";

import { useAuth } from "../../auth/AuthContext";
import { ROLES } from "../../constants/roles";
import { deleteMyAccount, updateMyPrivacy } from "../../services/api";
import "./settings.css";

function AccountPrivacyCard() {
  const navigate = useNavigate();
  const { user, refreshUser, logout } = useAuth();

  const isDemoViewer = user?.role === ROLES.DEMO_VIEWER;
  const isSuperAdmin = Boolean(user?.is_super_admin);
  const canSelfDelete = !isDemoViewer && !isSuperAdmin;

  const [optimisticOptOut, setOptimisticOptOut] = useState(null);
  const optOut = optimisticOptOut ?? Boolean(user?.leaderboard_opt_out);
  const [savingPrivacy, setSavingPrivacy] = useState(false);

  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [password, setPassword] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState("");

  useEffect(() => {
    if (!showDeleteModal) return undefined;
    function onKeyDown(e) {
      if (e.key === "Escape" && !deleting) {
        setShowDeleteModal(false);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [showDeleteModal, deleting]);

  async function handleToggleOptOut(event) {
    const nextValue = event.target.checked;
    setOptimisticOptOut(nextValue);
    try {
      setSavingPrivacy(true);
      await updateMyPrivacy(nextValue);
      await refreshUser();
      setOptimisticOptOut(null);
      toast.success(
        nextValue
          ? "Nama Anda kini disamarkan di papan peringkat."
          : "Nama Anda akan tampil di papan peringkat."
      );
    } catch (err) {
      setOptimisticOptOut(null);
      toast.error(err.message || "Gagal memperbarui pengaturan privasi.");
    } finally {
      setSavingPrivacy(false);
    }
  }

  function openDeleteModal() {
    setPassword("");
    setDeleteError("");
    setShowDeleteModal(true);
  }

  async function handleConfirmDelete(event) {
    event.preventDefault();
    setDeleteError("");
    if (!password) {
      setDeleteError("Masukkan kata sandi Anda untuk konfirmasi.");
      return;
    }

    try {
      setDeleting(true);
      const res = await deleteMyAccount(password);
      toast.success(res?.message || "Akun Anda telah dinonaktifkan dan dianonimkan.");
      setShowDeleteModal(false);
      await logout();
      navigate("/login", { replace: true });
    } catch (err) {
      setDeleteError(err.message || "Gagal menghapus akun.");
    } finally {
      setDeleting(false);
    }
  }

  return (
    <div className="dashboard-card settings-card settings-span-all">
      <h2>Privasi &amp; Keamanan Akun</h2>
      <p className="settings-desc">
        Atur visibilitas nama Anda pada papan peringkat serta kelola penonaktifan akun mandiri.
      </p>

      <div className="settings-privacy-row">
        <div className="settings-privacy-info">
          <label htmlFor="privacy-leaderboard-opt-out" className="settings-privacy-title">
            Samarkan nama saya di papan peringkat (leaderboard)
          </label>
          <p className="settings-privacy-hint">
            Jika aktif, peserta lain akan melihat nama Anda sebagai &ldquo;Peserta (Disamarkan)&rdquo; pada papan peringkat tryout.
          </p>
        </div>

        <label className="settings-switch">
          <input
            id="privacy-leaderboard-opt-out"
            type="checkbox"
            checked={optOut}
            disabled={savingPrivacy || isDemoViewer}
            onChange={handleToggleOptOut}
          />
          <span>{optOut ? "Disamarkan" : "Ditampilkan"}</span>
        </label>
      </div>

      <div className="settings-danger-zone">
        <div>
          <strong className="settings-danger-title">Hapus Akun Mandiri</strong>
          <p className="settings-privacy-hint">
            {canSelfDelete
              ? "Menonaktifkan akun, mencabut semua sesi login, dan menganonimkan identitas profil Anda secara permanen."
              : "Akun mode demo atau Super Admin tidak dapat dihapus secara mandiri."}
          </p>
        </div>

        {canSelfDelete && (
          <button
            type="button"
            className="settings-danger-btn"
            onClick={openDeleteModal}
          >
            Hapus Akun Saya
          </button>
        )}
      </div>

      {showDeleteModal && (
        <div
          className="modal-overlay"
          onClick={() => {
            if (!deleting) setShowDeleteModal(false);
          }}
        >
          <div
            className="modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="delete-account-modal-title"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="modal-header">
              <h2 id="delete-account-modal-title">Konfirmasi Hapus Akun</h2>
              <p>
                Aksi ini bersifat permanen: akun Anda akan dinonaktifkan dan nama profil akan dianonimkan.
              </p>
            </div>

            <form onSubmit={handleConfirmDelete}>
              <div className="modal-content">
                {deleteError && (
                  <div className="form-error-message" style={{ marginBottom: 12 }}>
                    {deleteError}
                  </div>
                )}
                <div className="form-group">
                  <label htmlFor="delete-account-password">Masukkan Kata Sandi Saat Ini</label>
                  <input
                    id="delete-account-password"
                    type="password"
                    autoComplete="current-password"
                    autoFocus
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Kata sandi akun Anda"
                    disabled={deleting}
                    required
                  />
                </div>
              </div>

              <div className="modal-footer">
                <button
                  type="button"
                  className="secondary-button"
                  disabled={deleting}
                  onClick={() => setShowDeleteModal(false)}
                >
                  Batal
                </button>
                <button
                  type="submit"
                  className="settings-danger-btn"
                  disabled={deleting}
                >
                  {deleting ? "Memproses..." : "Ya, Hapus Akun"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default AccountPrivacyCard;
