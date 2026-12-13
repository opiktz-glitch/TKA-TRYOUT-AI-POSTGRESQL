import { useEffect, useState } from "react";
import toast from "react-hot-toast";
import { submitContentPublic } from "../services/api";

export default function SubmitPublicModal({
  item,
  contentType,
  isSuperAdmin,
  onClose,
  onSuccess,
}) {
  const [note, setNote] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!item) return undefined;
    function onKeyDown(e) {
      if (e.key === "Escape" && !submitting) onClose();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [item, submitting, onClose]);

  if (!item) return null;

  const isTryout = contentType === "tryouts";
  const typeLabel = isTryout ? "Paket Tryout" : "Latihan Mandiri";

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const res = await submitContentPublic(
        contentType,
        item.id,
        note.trim() || null
      );
      if (res?.status === "APPROVED" || res?.visibility === "PUBLIC") {
        toast.success(`"${item.title}" berhasil diterbitkan ke Katalog Publik.`);
      } else {
        toast.success(
          `Pengajuan "${item.title}" ke Katalog Publik berhasil dikirim untuk ditinjau Super Admin.`
        );
      }
      onSuccess?.();
      onClose();
    } catch (err) {
      toast.error(err.message || "Gagal mengajukan konten ke Katalog Publik.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="modal-overlay"
      onClick={() => {
        if (!submitting) onClose();
      }}
    >
      <div
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="submit-public-modal-title"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="modal-header">
          <h2 id="submit-public-modal-title">
            {isSuperAdmin
              ? `Terbitkan ${typeLabel} ke Katalog Publik`
              : `Ajukan ${typeLabel} ke Katalog Publik`}
          </h2>
          <p>{item.title}</p>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="modal-content">
            <p className="org-muted" style={{ marginBottom: 12 }}>
              {isSuperAdmin
                ? "Sebagai Super Admin, paket ini akan langsung tampil di Katalog Publik (/katalog & /app/katalog) dan dapat dikerjakan pengguna umum atau disalin oleh organisasi lain."
                : "Pengajuan ini akan masuk ke antrean Moderasi Konten Super Admin. Setelah disetujui, paket akan tampil di Katalog Publik tanpa mengubah paket internal organisasi Anda."}
            </p>
            {!isSuperAdmin && (
              <div className="form-group">
                <label htmlFor="submit-public-note">Catatan untuk Moderator (Opsional)</label>
                <textarea
                  id="submit-public-note"
                  rows={3}
                  maxLength={500}
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="Contoh: Paket persiapan TKA Matematika kelas 6 semester genap"
                  disabled={submitting}
                />
              </div>
            )}
          </div>

          <div className="modal-footer">
            <button
              type="button"
              className="secondary-button"
              disabled={submitting}
              onClick={onClose}
            >
              Batal
            </button>
            <button
              type="submit"
              className="primary-button"
              disabled={submitting}
            >
              {submitting
                ? "Memproses..."
                : isSuperAdmin
                  ? "Terbitkan ke Publik"
                  : "Kirim Pengajuan"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
