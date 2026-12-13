import { useEffect, useState } from "react";

export function OrgActionModals({
  rejectModal,
  quotaModalOrg,
  resetPwdMember,
  confirmModal,
  busyKey,
  onCloseReject,
  onSubmitReject,
  onCloseQuota,
  onSubmitQuota,
  onCloseResetPwd,
  onSubmitResetPwd,
  onCloseConfirm,
  onSubmitConfirm,
}) {
  const [rejectReason, setRejectReason] = useState("");
  const [newPassword, setNewPassword] = useState("");

  const hasOpenModal = Boolean(
    rejectModal || quotaModalOrg || resetPwdMember || confirmModal
  );

  useEffect(() => {
    if (!hasOpenModal) return undefined;
    function onKeyDown(e) {
      if (e.key !== "Escape" || busyKey) return;
      if (rejectModal) onCloseReject();
      else if (quotaModalOrg) onCloseQuota();
      else if (resetPwdMember) onCloseResetPwd();
      else if (confirmModal) onCloseConfirm();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [
    hasOpenModal,
    busyKey,
    rejectModal,
    quotaModalOrg,
    resetPwdMember,
    confirmModal,
    onCloseReject,
    onCloseQuota,
    onCloseResetPwd,
    onCloseConfirm,
  ]);

  return (
    <>
      {rejectModal && (
        <div
          className="modal-overlay"
          onClick={() => {
            if (!busyKey) onCloseReject();
          }}
        >
          <div
            className="modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="org-reject-modal-title"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="modal-header">
              <h2 id="org-reject-modal-title">{rejectModal.title}</h2>
              <p>{rejectModal.subtitle}</p>
            </div>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                onSubmitReject(rejectReason.trim(), () => setRejectReason(""));
              }}
            >
              <div className="modal-content">
                <div className="form-group">
                  <label htmlFor="reject-reason-input">
                    Alasan Penolakan (min. 3 karakter)
                  </label>
                  <textarea
                    id="reject-reason-input"
                    rows={3}
                    autoFocus
                    value={rejectReason}
                    onChange={(e) => setRejectReason(e.target.value)}
                    placeholder="Jelaskan alasan penolakan agar pemohon dapat memperbaiki pengajuan"
                    disabled={Boolean(busyKey)}
                    required
                  />
                </div>
              </div>
              <div className="modal-footer">
                <button
                  type="button"
                  className="secondary-button"
                  disabled={Boolean(busyKey)}
                  onClick={() => {
                    setRejectReason("");
                    onCloseReject();
                  }}
                >
                  Batal
                </button>
                <button
                  type="submit"
                  className="primary-button"
                  disabled={Boolean(busyKey)}
                >
                  {busyKey ? "Mengirim..." : "Kirim Penolakan"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {quotaModalOrg && (
        <div
          className="modal-overlay"
          onClick={() => {
            if (!busyKey) onCloseQuota();
          }}
        >
          <div
            className="modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="quota-modal-title"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="modal-header">
              <h2 id="quota-modal-title">Atur Kuota AI Harian</h2>
              <p>{quotaModalOrg.name}</p>
            </div>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const formData = new FormData(e.currentTarget);
                onSubmitQuota(String(formData.get("ai_daily_limit") ?? ""));
              }}
            >
              <div className="modal-content">
                <div className="form-group">
                  <label htmlFor="org-ai-limit-input">
                    Batas Panggilan AI per Hari
                  </label>
                  <input
                    key={quotaModalOrg.id}
                    id="org-ai-limit-input"
                    name="ai_daily_limit"
                    type="number"
                    min={0}
                    step={1}
                    autoFocus
                    defaultValue={String(quotaModalOrg.ai_daily_limit ?? 50)}
                    disabled={Boolean(busyKey)}
                    required
                  />
                </div>
              </div>
              <div className="modal-footer">
                <button
                  type="button"
                  className="secondary-button"
                  disabled={Boolean(busyKey)}
                  onClick={onCloseQuota}
                >
                  Batal
                </button>
                <button
                  type="submit"
                  className="primary-button"
                  disabled={Boolean(busyKey)}
                >
                  {busyKey ? "Menyimpan..." : "Simpan Kuota"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {resetPwdMember && (
        <div
          className="modal-overlay"
          onClick={() => {
            if (!busyKey) onCloseResetPwd();
          }}
        >
          <div
            className="modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="reset-pwd-modal-title"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="modal-header">
              <h2 id="reset-pwd-modal-title">Reset Kata Sandi Anggota</h2>
              <p>
                {resetPwdMember.full_name || resetPwdMember.username} (@
                {resetPwdMember.username})
              </p>
            </div>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                onSubmitResetPwd(newPassword, () => setNewPassword(""));
              }}
            >
              <div className="modal-content">
                <div className="form-group">
                  <label htmlFor="reset-member-password-input">
                    Kata Sandi Sementara (min. 8 karakter)
                  </label>
                  <input
                    id="reset-member-password-input"
                    type="password"
                    autoComplete="new-password"
                    minLength={8}
                    autoFocus
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="Masukkan kata sandi sementara"
                    disabled={Boolean(busyKey)}
                    required
                  />
                </div>
              </div>
              <div className="modal-footer">
                <button
                  type="button"
                  className="secondary-button"
                  disabled={Boolean(busyKey)}
                  onClick={() => {
                    setNewPassword("");
                    onCloseResetPwd();
                  }}
                >
                  Batal
                </button>
                <button
                  type="submit"
                  className="primary-button"
                  disabled={Boolean(busyKey)}
                >
                  {busyKey ? "Menyimpan..." : "Simpan Sandi Baru"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {confirmModal && (
        <div
          className="modal-overlay"
          onClick={() => {
            if (!busyKey) onCloseConfirm();
          }}
        >
          <div
            className="modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="org-confirm-modal-title"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="modal-header">
              <h2 id="org-confirm-modal-title">{confirmModal.title}</h2>
              <p>{confirmModal.message}</p>
            </div>
            <div className="modal-footer">
              <button
                type="button"
                className="secondary-button"
                autoFocus
                disabled={Boolean(busyKey)}
                onClick={onCloseConfirm}
              >
                Batal
              </button>
              <button
                type="button"
                className="primary-button"
                disabled={Boolean(busyKey)}
                onClick={onSubmitConfirm}
              >
                {busyKey ? "Memproses..." : confirmModal.confirmLabel || "Lanjutkan"}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
