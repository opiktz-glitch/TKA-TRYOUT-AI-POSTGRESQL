import { IconClipboard, IconUsers } from "../Icons";
import { formatDateTime } from "../../utils/date";
import { formatContentType, formatOrgType } from "../../utils/orgLabels";

export function OrgModerationPanel({
  orgApps,
  busyKey,
  onApproveApp,
  onOpenRejectApp,
}) {
  return (
    <section className="dashboard-card org-card">
      <h2>Antrean Pengajuan Organisasi</h2>
      {orgApps.length === 0 ? (
        <div className="org-empty-state">
          <span className="org-empty-icon" aria-hidden="true">
            <IconUsers size={18} />
          </span>
          <p className="org-empty-title">Belum ada pengajuan masuk</p>
          <p className="org-muted">
            Pengajuan pendaftaran sekolah atau lembaga baru akan tampil di sini untuk ditinjau.
          </p>
        </div>
      ) : (
        <div className="org-list">
          {orgApps.map((appRow) => {
            const isBusy = busyKey === `approve-app-${appRow.id}`;
            return (
              <article key={appRow.id} className="org-app-item">
                <div className="org-app-item-head">
                  <div>
                    <strong>{appRow.org_name}</strong>{" "}
                    <span className="org-badge org-badge-pending">
                      {formatOrgType(appRow.org_type)}
                    </span>
                    {appRow.is_stale_pending && (
                      <span className="org-badge org-badge-rejected">
                        &gt; 3 hari
                      </span>
                    )}
                  </div>
                  <div className="org-actions-inline">
                    <button
                      type="button"
                      className="primary-button org-btn-sm"
                      disabled={Boolean(busyKey)}
                      onClick={() => onApproveApp(appRow)}
                    >
                      {isBusy ? "Memproses..." : "Setujui"}
                    </button>
                    <button
                      type="button"
                      className="secondary-button org-btn-sm"
                      disabled={Boolean(busyKey)}
                      onClick={() => onOpenRejectApp(appRow)}
                    >
                      Tolak
                    </button>
                  </div>
                </div>
                <div className="org-app-meta">
                  <span>
                    Pemohon: {appRow.applicant?.full_name} ({appRow.applicant?.email})
                  </span>
                  <span>Kota: {appRow.city || "-"}</span>
                  <span>WA: {appRow.whatsapp || "-"}</span>
                  <span>Perkiraan: {appRow.estimated_members || "-"} anggota</span>
                  <span>Diajukan: {formatDateTime(appRow.created_at)}</span>
                </div>
                {appRow.note && <p className="org-muted">Catatan: {appRow.note}</p>}
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}

export function OrgAllOrgsPanel({
  allOrgs,
  newOrgName,
  newOrgType,
  busyKey,
  onNewOrgNameChange,
  onNewOrgTypeChange,
  onCreateOrg,
  onOpenQuotaModal,
  onToggleOrgActive,
  onRotateOrgCode,
}) {
  return (
    <div className="org-split-layout">
      <section className="dashboard-card org-card">
        <h2>Buat Organisasi Langsung</h2>
        <form onSubmit={onCreateOrg} className="org-form">
          <div className="form-group">
            <label htmlFor="super-org-name">Nama Organisasi</label>
            <input
              id="super-org-name"
              type="text"
              value={newOrgName}
              onChange={(e) => onNewOrgNameChange(e.target.value)}
              disabled={busyKey === "create-org"}
              required
            />
          </div>
          <div className="form-group">
            <label htmlFor="super-org-type">Jenis</label>
            <select
              id="super-org-type"
              value={newOrgType}
              onChange={(e) => onNewOrgTypeChange(e.target.value)}
              disabled={busyKey === "create-org"}
            >
              <option value="SCHOOL">Sekolah / Lembaga</option>
              <option value="INDIVIDUAL">Mandiri / Bimbel</option>
            </select>
          </div>
          <div className="org-form-actions">
            <button
              type="submit"
              className="primary-button"
              disabled={busyKey === "create-org"}
            >
              {busyKey === "create-org" ? "Membuat..." : "Buat Organisasi"}
            </button>
          </div>
        </form>
      </section>

      <section className="dashboard-card org-card">
        <h2>Daftar Organisasi</h2>
        <div className="org-table-wrap">
          <table className="score-table">
            <thead>
              <tr>
                <th>Nama</th>
                <th>Kode Gabung</th>
                <th>Anggota</th>
                <th>Kuota AI/Hari</th>
                <th>Status</th>
                <th>Aksi</th>
              </tr>
            </thead>
            <tbody>
              {allOrgs.map((org) => (
                <tr key={org.id}>
                  <td>
                    <strong>{org.name}</strong>
                    <div className="org-muted">{org.slug}</div>
                  </td>
                  <td>{org.join_code || "-"}</td>
                  <td>{org.member_count ?? 0}</td>
                  <td>{org.ai_daily_limit ?? 50}</td>
                  <td>
                    <span
                      className={`org-status-badge ${
                        org.is_active ? "is-active" : "is-inactive"
                      }`}
                    >
                      {org.is_active ? "Aktif" : "Nonaktif"}
                    </span>
                  </td>
                  <td className="org-actions-inline">
                    <button
                      type="button"
                      className="secondary-button org-btn-sm"
                      disabled={Boolean(busyKey)}
                      onClick={() => onOpenQuotaModal(org)}
                    >
                      Atur Kuota
                    </button>
                    {org.org_type !== "PLATFORM" && (
                      <button
                        type="button"
                        className="secondary-button org-btn-sm"
                        disabled={Boolean(busyKey)}
                        onClick={() => onToggleOrgActive(org)}
                      >
                        {org.is_active ? "Nonaktifkan" : "Aktifkan"}
                      </button>
                    )}
                    <button
                      type="button"
                      className="secondary-button org-btn-sm"
                      disabled={Boolean(busyKey)}
                      onClick={() => onRotateOrgCode(org)}
                    >
                      Rotasi Kode
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

export function OrgPublicModPanel({
  publicReqs,
  busyKey,
  onApprovePublicReq,
  onOpenRejectPublicReq,
}) {
  return (
    <section className="dashboard-card org-card">
      <h2>Antrean Moderasi Konten Publik</h2>
      {publicReqs.length === 0 ? (
        <div className="org-empty-state">
          <span className="org-empty-icon" aria-hidden="true">
            <IconClipboard size={18} />
          </span>
          <p className="org-empty-title">Belum ada konten menunggu moderasi</p>
          <p className="org-muted">
            Paket tryout atau latihan yang diajukan ke katalog publik akan tampil di sini.
          </p>
        </div>
      ) : (
        <div className="org-list">
          {publicReqs.map((pr) => (
            <article key={pr.id} className="org-app-item">
              <div className="org-app-item-head">
                <div>
                  <strong>{pr.title}</strong>{" "}
                  <span className="org-badge org-badge-pending">
                    {formatContentType(pr.content_type)}
                  </span>
                </div>
                <div className="org-actions-inline">
                  <button
                    type="button"
                    className="primary-button org-btn-sm"
                    disabled={Boolean(busyKey)}
                    onClick={() => onApprovePublicReq(pr)}
                  >
                    {busyKey === `approve-pub-${pr.id}`
                      ? "Memproses..."
                      : "Setujui Publik"}
                  </button>
                  <button
                    type="button"
                    className="secondary-button org-btn-sm"
                    disabled={Boolean(busyKey)}
                    onClick={() => onOpenRejectPublicReq(pr)}
                  >
                    Tolak
                  </button>
                </div>
              </div>
              <div className="org-app-meta">
                <span>Organisasi: {pr.organization_name}</span>
                <span>Pengaju: {pr.requested_by_name}</span>
                <span>Diajukan: {formatDateTime(pr.created_at)}</span>
              </div>
              {pr.note && <p className="org-muted">Catatan: {pr.note}</p>}
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
