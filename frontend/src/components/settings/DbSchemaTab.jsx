import { useState } from "react";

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

  return (
    <div className="settings-grid">
      <section className="settings-card">
        <div className="settings-card-header">
          <div>
            <h3>Status &amp; Pembaruan Skema Database</h3>
            <p>
              Samakan struktur tabel dan index database dengan versi aplikasi yang sedang berjalan.
            </p>
          </div>
          {!dbSchemaLoading && dbSchemaStatus && (
            <span className={`settings-status-badge ${needsUpdate ? "is-warning" : "is-ok"}`}>
              {needsUpdate ? "Perlu Update" : "Sudah Mutakhir"}
            </span>
          )}
        </div>

        {dbSchemaLoading && <p className="settings-muted">Memeriksa versi skema database...</p>}

        {!dbSchemaLoading && dbSchemaError && (
          <div className="error-message" style={{ marginBottom: 14 }}>
            {dbSchemaError}
          </div>
        )}

        {dbSchemaSuccess && (
          <div className="success-message" style={{ marginBottom: 14 }}>
            {dbSchemaSuccess}
          </div>
        )}

        {!dbSchemaLoading && dbSchemaStatus && (
          <>
            <dl className="settings-kv-list" style={{ marginBottom: 16 }}>
              <div>
                <dt>Versi Aplikasi</dt>
                <dd>v{dbSchemaStatus.app_version}</dd>
              </div>
              <div>
                <dt>Versi Skema Database Saat Ini</dt>
                <dd>
                  {dbSchemaStatus.current_version === 0
                    ? "v0 (belum tercatat)"
                    : `v${dbSchemaStatus.current_version}`}
                </dd>
              </div>
              <div>
                <dt>Versi Skema Target Aplikasi</dt>
                <dd>v{dbSchemaStatus.target_version}</dd>
              </div>
            </dl>

            {needsUpdate ? (
              <div className="warning-message" style={{ marginBottom: 16 }}>
                <strong>Database belum diperbarui.</strong>
                <p style={{ margin: "6px 0 8px" }}>
                  Aplikasi membutuhkan skema versi v{dbSchemaStatus.target_version}, sedangkan
                  database masih berada pada{" "}
                  {dbSchemaStatus.current_version === 0
                    ? "v0 (belum tercatat)"
                    : `v${dbSchemaStatus.current_version}`}
                  . Pembaruan ini hanya menambahkan kolom/index baru dan tidak menghapus data.
                </p>
                {pending.length > 0 && (
                  <ul style={{ margin: "6px 0 0 18px", padding: 0 }}>
                    {pending.map((item) => (
                      <li key={item.version}>
                        <strong>v{item.version}:</strong> {item.description}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            ) : (
              <p className="settings-muted" style={{ marginBottom: 16 }}>
                Seluruh kolom dan index database sudah sesuai dengan versi aplikasi saat ini.
              </p>
            )}

            <div className="settings-actions" style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
              {needsUpdate && !confirmOpen && (
                <button
                  type="button"
                  className="primary-button"
                  disabled={dbSchemaUpdating}
                  onClick={() => setConfirmOpen(true)}
                >
                  Perbarui Skema Database
                </button>
              )}

              {needsUpdate && confirmOpen && (
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 10,
                    flexWrap: "wrap",
                    padding: "10px 12px",
                    borderRadius: 8,
                    border: "1px solid var(--line)",
                    background: "var(--paper)",
                  }}
                >
                  <span>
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
              )}

              <button
                type="button"
                className="secondary-button"
                disabled={dbSchemaLoading || dbSchemaUpdating}
                onClick={loadDbSchemaStatus}
              >
                Periksa Ulang
              </button>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
