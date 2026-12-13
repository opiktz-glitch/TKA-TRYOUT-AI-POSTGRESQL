import { useEffect, useState } from "react";
import toast from "react-hot-toast";
import TurnstileWidget from "../components/TurnstileWidget";
import {
  cancelOrgApplication,
  getMyOrgApplications,
  submitOrgApplication,
} from "../services/api";
import { formatDateTime } from "../utils/date";
import { POJOKBERKAH_LINKS } from "../constants/pojokberkahLinks";
import "./OrganizationManagement.css";

const STATUS_LABELS = {
  PENDING: "Menunggu Tinjauan",
  APPROVED: "Disetujui",
  REJECTED: "Ditolak",
  CANCELLED: "Dibatalkan",
};

function OrgApplyPage() {
  const [orgName, setOrgName] = useState("");
  const [orgType, setOrgType] = useState("SCHOOL");
  const [city, setCity] = useState("");
  const [whatsapp, setWhatsapp] = useState("");
  const [estimatedMembers, setEstimatedMembers] = useState("");
  const [note, setNote] = useState("");
  const [confirmAge18, setConfirmAge18] = useState(false);
  const [turnstileToken, setTurnstileToken] = useState(null);
  const [turnstileKey, setTurnstileKey] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [similarWarning, setSimilarWarning] = useState([]);
  const [applications, setApplications] = useState([]);
  const [loadingList, setLoadingList] = useState(true);

  const loadMine = async () => {
    setLoadingList(true);
    try {
      const rows = await getMyOrgApplications();
      setApplications(Array.isArray(rows) ? rows : []);
    } catch (err) {
      toast.error(err.message || "Gagal memuat status pengajuan.");
    } finally {
      setLoadingList(false);
    }
  };

  useEffect(() => {
    loadMine();
  }, []);

  const hasPending = applications.some((a) => a.status === "PENDING");

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (orgName.trim().length < 3) {
      toast.error("Nama sekolah atau organisasi minimal 3 karakter.");
      return;
    }
    if (!confirmAge18) {
      toast.error(
        "Pengajuan organisasi hanya dapat dilakukan oleh penanggung jawab berusia minimal 18 tahun."
      );
      return;
    }
    setSubmitting(true);
    try {
      const res = await submitOrgApplication({
        org_name: orgName.trim(),
        org_type: orgType,
        city: city.trim() || null,
        whatsapp: whatsapp.trim() || null,
        estimated_members: estimatedMembers ? Number(estimatedMembers) : null,
        note: note.trim() || null,
        confirm_min_age_18: true,
        turnstile_token: turnstileToken,
      });
      setSimilarWarning(res?.similar_warning || []);
      toast.success("Pengajuan organisasi berhasil dikirim dan menunggu tinjauan.");
      setOrgName("");
      setCity("");
      setWhatsapp("");
      setEstimatedMembers("");
      setNote("");
      setConfirmAge18(false);
      await loadMine();
    } catch (err) {
      toast.error(err.message || "Gagal mengirim pengajuan.");
      setTurnstileKey((k) => k + 1);
      setTurnstileToken(null);
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancel = async (appId) => {
    if (!window.confirm("Batalkan pengajuan organisasi ini?")) return;
    try {
      await cancelOrgApplication(appId);
      toast.success("Pengajuan dibatalkan.");
      await loadMine();
    } catch (err) {
      toast.error(err.message || "Gagal membatalkan pengajuan.");
    }
  };

  return (
    <div className="org-page">
      <div className="page-header">
        <div>
          <h1>Daftarkan Sekolah / Lembaga</h1>
          <p className="page-subtitle">
            Ajukan ruang organisasi terisolasi untuk mengelola siswa, guru, bank
            soal, dan tryout resmi Anda sendiri.{" "}
            <a
              className="org-inline-link"
              href={POJOKBERKAH_LINKS.helpRegisterOrg}
              target="_blank"
              rel="noopener noreferrer"
            >
              Lihat panduan pendaftaran
            </a>
          </p>
        </div>
      </div>

      {similarWarning.length > 0 && (
        <div className="org-alert-warn" role="status">
          <strong>Catatan kemiripan nama:</strong> terdapat organisasi terdaftar
          dengan nama serupa ({similarWarning.map((s) => s.name).join(", ")}).
          Pastikan Anda tidak membuat duplikat jika sekolah Anda sudah punya
          kode gabung.
        </div>
      )}

      <div className="org-two-col">
        <section className="dashboard-card org-card">
          <h2>Formulir Pengajuan Organisasi</h2>
          {hasPending ? (
            <p className="org-muted">
              Anda memiliki pengajuan yang sedang menunggu tinjauan. Anda dapat
              membatalkannya di panel sebelah jika ingin mengajukan ulang.
            </p>
          ) : (
            <form onSubmit={handleSubmit} className="org-form">
              <div className="form-group">
                <label htmlFor="apply-org-name">Nama Sekolah / Lembaga</label>
                <input
                  id="apply-org-name"
                  type="text"
                  value={orgName}
                  onChange={(e) => setOrgName(e.target.value)}
                  placeholder="Contoh: SMA Negeri 1 Bandung"
                  required
                />
              </div>

              <div className="org-form-row">
                <div className="form-group">
                  <label htmlFor="apply-org-type">Jenis</label>
                  <select
                    id="apply-org-type"
                    value={orgType}
                    onChange={(e) => setOrgType(e.target.value)}
                  >
                    <option value="SCHOOL">Sekolah / Madrasah</option>
                    <option value="INDIVIDUAL">Bimbel / Komunitas</option>
                  </select>
                </div>
                <div className="form-group">
                  <label htmlFor="apply-city">Kota / Kabupaten</label>
                  <input
                    id="apply-city"
                    type="text"
                    value={city}
                    onChange={(e) => setCity(e.target.value)}
                    placeholder="Contoh: Bandung"
                  />
                </div>
              </div>

              <div className="org-form-row">
                <div className="form-group">
                  <label htmlFor="apply-wa">Nomor WhatsApp</label>
                  <input
                    id="apply-wa"
                    type="tel"
                    value={whatsapp}
                    onChange={(e) => setWhatsapp(e.target.value)}
                    placeholder="0812xxxxxxxx"
                  />
                </div>
                <div className="form-group">
                  <label htmlFor="apply-members">Perkiraan Jumlah Anggota</label>
                  <input
                    id="apply-members"
                    type="number"
                    min="1"
                    max="100000"
                    value={estimatedMembers}
                    onChange={(e) => setEstimatedMembers(e.target.value)}
                    placeholder="Contoh: 150"
                  />
                </div>
              </div>

              <div className="form-group">
                <label htmlFor="apply-note">Tujuan / Catatan Tambahan</label>
                <textarea
                  id="apply-note"
                  rows={3}
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="Ceritakan singkat kebutuhan tryout di lembaga Anda"
                />
              </div>

              <label className="org-checkbox-row">
                <input
                  type="checkbox"
                  checked={confirmAge18}
                  onChange={(e) => setConfirmAge18(e.target.checked)}
                  required
                />
                <span>
                  Saya menyatakan berusia minimal <strong>18 tahun</strong>,
                  berwenang mewakili sekolah/lembaga ini, serta menyetujui{" "}
                  <a
                    href={POJOKBERKAH_LINKS.terms}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    Syarat &amp; Ketentuan
                  </a>{" "}
                  dan{" "}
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

              <TurnstileWidget onToken={setTurnstileToken} resetKey={turnstileKey} />

              <div className="org-form-actions">
                <button type="submit" className="primary-button" disabled={submitting}>
                  {submitting ? "Mengirim..." : "Kirim Pengajuan Organisasi"}
                </button>
              </div>
            </form>
          )}
        </section>

        <section className="dashboard-card org-card">
          <h2>Status Pengajuan Saya</h2>
          {loadingList ? (
            <p className="org-muted">Memuat riwayat pengajuan...</p>
          ) : applications.length === 0 ? (
            <p className="org-muted">Belum ada pengajuan organisasi.</p>
          ) : (
            <div className="org-list">
              {applications.map((item) => (
                <article key={item.id} className="org-app-item">
                  <div className="org-app-item-head">
                    <strong>{item.org_name}</strong>
                    <span className={`org-badge org-badge-${item.status.toLowerCase()}`}>
                      {STATUS_LABELS[item.status] || item.status}
                    </span>
                  </div>
                  <div className="org-app-meta">
                    <span>{item.city || "Kota tidak diisi"}</span>
                    <span>Diajukan: {formatDateTime(item.created_at)}</span>
                  </div>
                  {item.reject_reason && (
                    <p className="org-reject-reason">Alasan: {item.reject_reason}</p>
                  )}
                  {item.status === "PENDING" && (
                    <button
                      type="button"
                      className="secondary-button org-btn-sm"
                      onClick={() => handleCancel(item.id)}
                    >
                      Batalkan Pengajuan
                    </button>
                  )}
                </article>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}

export default OrgApplyPage;
