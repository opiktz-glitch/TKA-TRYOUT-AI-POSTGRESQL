



import { useAuth } from "../auth/AuthContext";
import { useAdminSettings } from "../hooks/useAdminSettings";

import ProfileTab from "../components/settings/ProfileTab";
import NetworkTab from "../components/settings/NetworkTab";
import AiModelTab from "../components/settings/AiModelTab";
import MyAiConfigCard from "../components/settings/MyAiConfigCard";
import SecurityTab from "../components/settings/SecurityTab";
import DbSchemaTab from "../components/settings/DbSchemaTab";
import PostgresBackupTab from "../components/settings/PostgresBackupTab";
import AuditLogTab from "../components/settings/AuditLogTab";

import "../components/settings/settings.css";








function AdminSettings() {
  const { user } = useAuth();
  const isSuperAdmin = Boolean(user?.is_super_admin);
  const settingsData = useAdminSettings();
    const {
    activeTab, visibleTabs, setActiveTab,
    networkInfo, networkLoading, networkError, backupEnabled, backupStatusError,
    dbSchemaStatus,
  } = settingsData;



  return (
    <>
      {/* HEADER */}

      <div className="page-header">
        <div>
          <h1>Pengaturan</h1>
          <p>Kelola profil, keamanan akun, dan konfigurasi sistem</p>
        </div>
      </div>

      {dbSchemaStatus?.needs_update && (
        <div className="warning-message" role="alert" style={{ marginBottom: 16, display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
          <span>
            <strong>Skema database belum diperbarui:</strong> database pada{" "}
            {dbSchemaStatus.current_version === 0 ? "v0" : `v${dbSchemaStatus.current_version}`},
            aplikasi membutuhkan v{dbSchemaStatus.target_version}.
          </span>
          {activeTab !== "database" && (
            <button type="button" className="primary-button" onClick={() => setActiveTab("database")}>
              Buka Pembaruan Database
            </button>
          )}
        </div>
      )}

      {backupStatusError && (
        <div className="error-message" style={{ marginBottom: 16 }}>
          {backupStatusError}
        </div>
      )}

      {/* TAB SWITCHER */}

      <div className="settings-tabs-sticky">
        <div className="settings-tabs" role="tablist">
          {visibleTabs.map((tab) => {
            const isActive = activeTab === tab.key;

            return (
              <button
                key={tab.key}
                type="button"
                role="tab"
                aria-selected={isActive}
                className={`settings-tab${isActive ? " is-active" : ""}`}
                onClick={() => setActiveTab(tab.key)}
              >
                {tab.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* ============================================= */}
      {/* TAB: PROFIL SAYA                                */}
      {/* ============================================= */}

      {activeTab === "profile" && <ProfileTab />}

      {/* ============================================= */}
      {/* TAB: AI — GENERIK, MENGIKUTI DAFTAR PROVIDER    */}
      {/* DARI BACKEND (backend/ai_providers.py). NAMBAH  */}
      {/* PROVIDER BARU DI BACKEND OTOMATIS MUNCUL DI SINI */}
      {/* TANPA UBAH KOMPONEN INI.                         */}
      {/* ============================================= */}

      {activeTab === "ai-model" &&
        (isSuperAdmin ? (
          <AiModelTab data={settingsData} />
        ) : (
          <div className="settings-grid">
            <MyAiConfigCard />
          </div>
        ))}


      {/* ============================================= */}
      {/* TAB: KEAMANAN — SECRET_KEY (JWT)               */}
      {/* ============================================= */}

      {activeTab === "security" && <SecurityTab data={settingsData} />}

      {activeTab === "database" && <DbSchemaTab data={settingsData} />}

      {activeTab === "backup" && backupEnabled && (
        <PostgresBackupTab onRestoreSuccess={settingsData.loadDbSchemaStatus} />
      )}

      {activeTab === "audit-log" && <AuditLogTab />}


      {/* ============================================= */}
      {/* TAB: JARINGAN — AKSES DARI LAPTOP LAIN (WIFI)  */}
      {/* ============================================= */}

      {activeTab === "network" && (
        <NetworkTab
          networkInfo={networkInfo}
          networkLoading={networkLoading}
          networkError={networkError}
        />
      )}
    </>
  );
}

export default AdminSettings;
