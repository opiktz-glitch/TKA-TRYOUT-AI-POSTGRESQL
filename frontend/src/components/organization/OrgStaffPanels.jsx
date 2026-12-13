import toast from "react-hot-toast";
import { IconUsers } from "../Icons";
import { ROLES } from "../../constants/roles";
import { formatDateTime } from "../../utils/date";
import { formatRoleLabel } from "../../utils/orgLabels";

export function OrgOverviewPanel({
  myOrg,
  isAdmin,
  joinRequests,
  busyKey,
  onRequestRotateCode,
  onChangeJoinPolicy,
  onApproveJoinRequest,
  onRejectJoinRequest,
}) {
  const aiUsed = myOrg.ai_used_today ?? 0;
  const aiLimit = myOrg.ai_daily_limit ?? 50;
  const aiPct = Math.min(100, Math.round((aiUsed / Math.max(1, aiLimit)) * 100));
  const aiStatus =
    aiLimit > 0 && aiUsed >= aiLimit
      ? "danger"
      : aiPct >= 80
        ? "warn"
        : "normal";
  const aiStatusText =
    aiStatus === "danger"
      ? "Kuota hari ini habis"
      : aiStatus === "warn"
        ? "Mendekati batas harian"
        : "";

  return (
    <div className="org-two-col">
      <section className="dashboard-card org-card">
        <h2>Kode &amp; Kebijakan Gabung</h2>
        <p className="org-muted org-desc-gap">
          Bagikan kode gabung kepada siswa agar dapat bergabung ke{" "}
          <strong>{myOrg.name}</strong>.
        </p>
        <div className="org-actions-inline org-desc-gap">
          <span className="org-code-box">{myOrg.join_code || "BELUM ADA"}</span>
          {myOrg.join_code && (
            <button
              type="button"
              className="secondary-button org-btn-sm"
              onClick={() => {
                navigator.clipboard?.writeText(myOrg.join_code);
                toast.success("Kode gabung disalin.");
              }}
            >
              Salin
            </button>
          )}
          {isAdmin && (
            <button
              type="button"
              className="secondary-button org-btn-sm"
              disabled={Boolean(busyKey)}
              onClick={onRequestRotateCode}
            >
              Rotasi Kode
            </button>
          )}
        </div>

        {isAdmin && (
          <div className="org-form">
            <div className="form-group">
              <label htmlFor="mine-join-policy">Kebijakan Kode Gabung</label>
              <select
                id="mine-join-policy"
                value={myOrg.join_policy}
                disabled={busyKey === "join-policy"}
                onChange={(e) => onChangeJoinPolicy(e.target.value)}
              >
                <option value="APPROVAL">Perlu Persetujuan Admin/Guru</option>
                <option value="AUTO">Otomatis Diterima</option>
                <option value="CLOSED">Tutup Pendaftaran Kode</option>
              </select>
            </div>
          </div>
        )}

        <div className={`org-ai-quota-box is-${aiStatus}`}>
          <div className="org-ai-quota-head">
            <span>Kuota AI Harian Organisasi</span>
            <div className="org-ai-quota-meta">
              {aiStatusText && (
                <span className={`org-ai-status-pill is-${aiStatus}`}>
                  {aiStatusText}
                </span>
              )}
              <strong>
                {aiUsed} / {aiLimit} panggilan
              </strong>
            </div>
          </div>
          <div
            className="org-ai-quota-bar"
            role="progressbar"
            aria-valuenow={Math.min(aiUsed, aiLimit)}
            aria-valuemin={0}
            aria-valuemax={aiLimit}
          >
            <div
              className={`org-ai-quota-fill is-${aiStatus}`}
              style={{ width: `${aiPct}%` }}
            />
          </div>
          <p className="org-muted org-quota-note">
            Dihitung per hari (UTC) untuk pembuatan atau impor soal dengan AI.
          </p>
        </div>
      </section>

      <section className="dashboard-card org-card">
        <h2>Permintaan Gabung Masuk</h2>
        {joinRequests.length === 0 ? (
          <div className="org-empty-state">
            <span className="org-empty-icon" aria-hidden="true">
              <IconUsers size={18} />
            </span>
            <p className="org-empty-title">Belum ada permintaan gabung baru</p>
            <p className="org-muted">
              Siswa yang memasukkan kode gabung sekolah akan muncul di sini saat kebijakan membutuhkan persetujuan.
            </p>
          </div>
        ) : (
          <div className="org-list">
            {joinRequests.map((jr) => (
              <article key={jr.id} className="org-app-item">
                <div className="org-app-item-head">
                  <strong>{jr.full_name || jr.username}</strong>
                  <div className="org-actions-inline">
                    <button
                      type="button"
                      className="primary-button org-btn-sm"
                      disabled={Boolean(busyKey)}
                      onClick={() => onApproveJoinRequest(jr.id)}
                    >
                      Setujui
                    </button>
                    <button
                      type="button"
                      className="secondary-button org-btn-sm"
                      disabled={Boolean(busyKey)}
                      onClick={() => onRejectJoinRequest(jr.id)}
                    >
                      Tolak
                    </button>
                  </div>
                </div>
                <div className="org-app-meta">
                  <span>{jr.email || jr.username}</span>
                  <span>{formatDateTime(jr.created_at)}</span>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

export function OrgInvitesPanel({
  invites,
  inviteRole,
  inviteEmail,
  inviteMaxUses,
  latestInviteUrl,
  busyKey,
  onInviteRoleChange,
  onInviteEmailChange,
  onInviteMaxUsesChange,
  onCreateInvite,
  onRevokeInvite,
}) {
  return (
    <div className="org-split-layout">
      <section className="dashboard-card org-card">
        <h2>Buat Undangan Anggota / Guru</h2>
        <form onSubmit={onCreateInvite} className="org-form">
          <div className="form-group">
            <label htmlFor="inv-role">Peran Undangan</label>
            <select
              id="inv-role"
              value={inviteRole}
              disabled={busyKey === "create-invite"}
              onChange={(e) => onInviteRoleChange(e.target.value)}
            >
              <option value={ROLES.SISWA}>Siswa</option>
              <option value={ROLES.GURU}>Guru (Wajib Email, 1x pakai)</option>
            </select>
          </div>
          <div className="form-group">
            <label htmlFor="inv-email">
              Email Penerima {inviteRole === ROLES.GURU ? "(Wajib)" : "(Opsional)"}
            </label>
            <input
              id="inv-email"
              type="email"
              value={inviteEmail}
              disabled={busyKey === "create-invite"}
              onChange={(e) => onInviteEmailChange(e.target.value)}
              required={inviteRole === ROLES.GURU}
              placeholder="guru@sekolah.sch.id"
            />
          </div>
          {inviteRole === ROLES.SISWA && (
            <div className="form-group">
              <label htmlFor="inv-uses">Batas Pemakaian</label>
              <input
                id="inv-uses"
                type="number"
                min="1"
                max="500"
                value={inviteMaxUses}
                disabled={busyKey === "create-invite"}
                onChange={(e) => onInviteMaxUsesChange(e.target.value)}
              />
            </div>
          )}
          <div className="org-form-actions">
            <button
              type="submit"
              className="primary-button"
              disabled={busyKey === "create-invite"}
            >
              {busyKey === "create-invite" ? "Membuat..." : "Buat Tautan Undangan"}
            </button>
          </div>
        </form>

        {latestInviteUrl && (
          <div className="org-alert-warn org-invite-result">
            <div>
              <strong>Tautan undangan baru:</strong>
            </div>
            <div className="org-invite-url">{latestInviteUrl}</div>
            <button
              type="button"
              className="secondary-button org-btn-sm"
              onClick={() => {
                navigator.clipboard?.writeText(latestInviteUrl);
                toast.success("Tautan undangan disalin.");
              }}
            >
              Salin Tautan
            </button>
          </div>
        )}
      </section>

      <section className="dashboard-card org-card">
        <h2>Riwayat Undangan</h2>
        {invites.length === 0 ? (
          <div className="org-empty-state">
            <span className="org-empty-icon" aria-hidden="true">
              <IconUsers size={18} />
            </span>
            <p className="org-empty-title">Belum ada undangan dibuat</p>
            <p className="org-muted">
              Buat tautan undangan di panel kiri untuk mengundang guru atau siswa baru.
            </p>
          </div>
        ) : (
          <div className="org-table-wrap">
            <table className="score-table">
              <thead>
                <tr>
                  <th>Peran</th>
                  <th>Email</th>
                  <th>Pakai</th>
                  <th>Kedaluwarsa</th>
                  <th>Aksi</th>
                </tr>
              </thead>
              <tbody>
                {invites.map((inv) => (
                  <tr key={inv.id}>
                    <td>{formatRoleLabel(inv.role)}</td>
                    <td>{inv.invited_email || "Terbuka"}</td>
                    <td>
                      {inv.used_count}/{inv.max_uses}
                    </td>
                    <td>{formatDateTime(inv.expires_at)}</td>
                    <td>
                      {inv.revoked_at ? (
                        "Dicabut"
                      ) : (
                        <button
                          type="button"
                          className="secondary-button org-btn-sm"
                          disabled={Boolean(busyKey)}
                          onClick={() => onRevokeInvite(inv.id)}
                        >
                          Cabut
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

export function OrgMembersPanel({
  members,
  busyKey,
  onChangeMemberRole,
  onToggleMemberActive,
  onOpenResetPwdModal,
}) {
  return (
    <section className="dashboard-card org-card">
      <h2>Daftar Anggota Organisasi</h2>
      <div className="org-table-wrap">
        <table className="score-table">
          <thead>
            <tr>
              <th>Nama / Username</th>
              <th>Email</th>
              <th>Peran</th>
              <th>Status</th>
              <th>Aksi</th>
            </tr>
          </thead>
          <tbody>
            {members.map((member) => (
              <tr key={member.id}>
                <td>
                  <strong>{member.full_name || member.username}</strong>
                  <div className="org-muted">@{member.username}</div>
                </td>
                <td>
                  {member.email || "-"}
                  {member.email && (
                    <div className="org-muted">
                      {member.email_verified ? "Terverifikasi" : "Belum verifikasi"}
                    </div>
                  )}
                </td>
                <td>
                  <select
                    className="org-inline-select"
                    aria-label={`Peran ${member.username}`}
                    value={member.role}
                    disabled={Boolean(busyKey)}
                    onChange={(e) => onChangeMemberRole(member, e.target.value)}
                  >
                    <option value={ROLES.SISWA}>Siswa</option>
                    <option value={ROLES.GURU}>Guru</option>
                    <option value={ROLES.ADMIN}>Admin</option>
                  </select>
                </td>
                <td>
                  <span
                    className={`org-status-badge ${
                      member.is_active ? "is-active" : "is-inactive"
                    }`}
                  >
                    {member.is_active ? "Aktif" : "Nonaktif"}
                  </span>
                </td>
                <td className="org-actions-inline">
                  <button
                    type="button"
                    className="secondary-button org-btn-sm"
                    disabled={Boolean(busyKey)}
                    onClick={() => onToggleMemberActive(member)}
                  >
                    {member.is_active ? "Nonaktifkan" : "Aktifkan"}
                  </button>
                  <button
                    type="button"
                    className="secondary-button org-btn-sm"
                    disabled={Boolean(busyKey)}
                    onClick={() => onOpenResetPwdModal(member)}
                  >
                    Reset Sandi
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
