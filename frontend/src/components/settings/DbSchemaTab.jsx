import { useState } from "react";
import { IconRefresh, IconSettings } from "../Icons";

export default function DbSchemaTab({ data }) {
  const {
    dbSchemaStatus,
    dbSchemaLoading,
    dbSchemaError,
    dbSchemaUpdating,
    dbSchemaSuccess,
    handleUpdateDbSchema,
    loadDbSchemaStatus,
  } = data;

  const [confirmOpen, setConfirmOpen] = useState(false);

  const needsUpdate = Boolean(dbSchemaStatus?.needs_update);
  const pending = dbSchemaStatus?.pending_migrations ?? [];
  const currentVersionLabel =
    dbSchemaStatus?.current_version === 0
      ? "v0 (belum tercatat)"
      : `v${dbSchemaStatus?.current_version}`;

  return (
    <div className="dashboard-card settings-card">
      <h2>
        <IconSettings size={18} /> Status &amp; Pembaruan Skema Database
      </h2>
      <p className="settings-desc">
        Samakan struktur tabel dan index database dengan versi aplikasi yang sedang berjalan.
      </p>

      {dbSchemaLoading && <div className="settings-loading">Memeriksa versi skema database...</div>}

      {!dbSchemaLoading && dbSchemaError && (
        <div className="error-message" style={{ marginBottom: 16 }}>
          {dbSchemaError}
        </div>
      )}

      {dbSchemaSuccess && (
        <div className="success-message" style={{ marginBottom: 16 }}>
          {dbSchemaSuccess}
        </div>
      )}

      {!dbSchemaLoading && dbSchemaStatus && (
        <>
          {needsUpdate && (
            <div className="settings-notice--warning" role="note">
              <strong>Database belum diperbarui.</strong> Aplikasi membutuhkan skema versi{" "}
              <code>v{dbSchemaStatus.target_version}</code>, sedangkan database masih berada pada{" "}
              <code>{currentVersionLabel}</code>. Pembaruan ini hanya menambahkan kolom atau index
              baru dan tidak menghapus data.
              {pending.length > 0 && (
                <ul style={{ margin: "8px 0 0 18px", padding: 0 }}>
                  {pending.map((item) => (
                    <li key={item.version}>
                      <strong>v{item.version}:</strong> {item.description}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          <div className="settings-secret-key-status">
            <div>
              <div className="settings-secret-key-value">
                Status Skema:{" "}
                <strong>{needsUpdate ? "Perlu Pembaruan" : "Sudah Mutakhir"}</strong> · Versi
                Database <code>{currentVersionLabel}</code> / Target{" "}
                <code>v{dbSchemaStatus.target_version}</code>
              </div>
              <div className="settings-muted">
                Versi aplikasi berjalan: <code>v{dbSchemaStatus.app_version}</code>
                {!needsUpdate &&
                  " · Seluruh kolom dan index database sudah sesuai dengan versi aplikasi saat ini."}
              </div>
              {dbSchemaStatus.db_name && (
                <div className="settings-muted" style={{ marginTop: 6 }}>
                  Koneksi Database Aktif:{" "}
                  <code>
                    {dbSchemaStatus.db_host || "localhost"}
                    {dbSchemaStatus.db_port ? `:${dbSchemaStatus.db_port}` : ""}
                  </code>{" "}
                  · Database <code>{dbSchemaStatus.db_name}</code>
                  {dbSchemaStatus.db_engine_version && (
                    <> · {dbSchemaStatus.db_engine_version}</>
                  )}
                  {dbSchemaStatus.app_mode && (
                    <> · Mode <code>{dbSchemaStatus.app_mode}</code></>
                  )}
                </div>
              )}
            </div>
          </div>

          <div className="settings-cols">
            <div className="settings-block">
              <h3 className="settings-block-title">Perbarui Skema Database</h3>
              <p className="settings-block-description">
                {needsUpdate
                  ? `Jalankan migrasi tertunda untuk menyamakan skema ke v${dbSchemaStatus.target_version}.`
                  : `Skema database sudah berada pada versi terbaru (v${dbSchemaStatus.target_version}).`}
              </p>

              {needsUpdate ? (
                !confirmOpen ? (
                  <button
                    type="button"
                    className="primary-button"
                    disabled={dbSchemaUpdating}
                    onClick={() => setConfirmOpen(true)}
                  >
                    Perbarui Skema Database
                  </button>
                ) : (
                  <div className="settings-confirm-actions">
                    <span className="settings-confirm-message">
                      Jalankan pembaruan skema ke v{dbSchemaStatus.target_version} sekarang?
                    </span>
                    <button
                      type="button"
                      className="primary-button"
                      disabled={dbSchemaUpdating}
                      onClick={async () => {
                        await handleUpdateDbSchema();
                        setConfirmOpen(false);
                      }}
                    >
                      {dbSchemaUpdating ? "Memperbarui..." : "Ya, Perbarui Sekarang"}
                    </button>
                    <button
                      type="button"
                      className="secondary-button"
                      disabled={dbSchemaUpdating}
                      onClick={() => setConfirmOpen(false)}
                    >
                      Batal
                    </button>
                  </div>
                )
              ) : (
                <button type="button" className="secondary-button" disabled>
                  Tidak Ada Pembaruan Tertunda
                </button>
              )}
            </div>

            <div className="settings-block">
              <h3 className="settings-block-title">Pemeriksaan Ulang Status</h3>
              <p className="settings-block-description">
                Periksa kembali versi skema PostgreSQL saat ini terhadap versi aplikasi yang aktif.
              </p>
              <button
                type="button"
                className="secondary-button"
                disabled={dbSchemaLoading || dbSchemaUpdating}
                onClick={loadDbSchemaStatus}
              >
                <IconRefresh size={16} /> Periksa Ulang
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
