import { formatOrgType } from "../../utils/orgLabels";
import { POJOKBERKAH_LINKS } from "../../constants/pojokberkahLinks";

export function OrgMembershipPanel({
  myOrg,
  joinCodeInput,
  busyKey,
  onJoinCodeChange,
  onJoinByCode,
  onRequestLeaveOrg,
}) {
  return (
    <section className="dashboard-card org-card">
      <h2>Status Keanggotaan Anda</h2>
      <p className="org-muted org-desc-gap">
        Saat ini Anda tergabung di <strong>{myOrg.name}</strong> ({formatOrgType(myOrg.org_type)}).{" "}
        <a
          className="org-inline-link"
          href={POJOKBERKAH_LINKS.helpStudentOrg}
          target="_blank"
          rel="noopener noreferrer"
        >
          Panduan gabung organisasi
        </a>
      </p>

      {myOrg.org_type === "PLATFORM" ? (
        <form onSubmit={onJoinByCode} className="org-form">
          <div className="form-group">
            <label htmlFor="student-join-code">Gabung ke Sekolah / Lembaga via Kode</label>
            <input
              id="student-join-code"
              type="text"
              value={joinCodeInput}
              disabled={busyKey === "join-code"}
              onChange={(e) => onJoinCodeChange(e.target.value)}
              placeholder="Masukkan kode 8 karakter dari sekolah"
              required
            />
          </div>
          <div className="org-form-actions">
            <button
              type="submit"
              className="primary-button"
              disabled={busyKey === "join-code"}
            >
              {busyKey === "join-code" ? "Mengirim..." : "Gabung Organisasi"}
            </button>
          </div>
        </form>
      ) : (
        <button
          type="button"
          className="secondary-button"
          disabled={Boolean(busyKey)}
          onClick={onRequestLeaveOrg}
        >
          Keluar dari Organisasi
        </button>
      )}
    </section>
  );
}
