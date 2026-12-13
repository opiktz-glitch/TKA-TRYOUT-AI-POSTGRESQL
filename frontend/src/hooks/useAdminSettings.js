// Forced Vite Reload - 2026-09-25T14:34:00+07:00
import { useState, useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import {
  getSecretKeyStatus, getNetworkInfo, getUnifiedAIConfig, getPostgresBackupStatus, getDbSchemaStatus,
  updateSecretKey, rotateSecretKey, updateUnifiedAIConfig, updateDbSchema,
} from "../services/api";


const TABS = [
  { key: "profile", label: "Profil Saya" },
  { key: "ai-model", label: "AI" },
  { key: "security", label: "Keamanan" },
  { key: "database", label: "Pembaruan Database" },
  { key: "backup", label: "Backup Database" },
  { key: "audit-log", label: "Log Aktivitas" },
  { key: "network", label: "Jaringan" },
];

export function useAdminSettings() {

  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const { user, logout } = useAuth();
  const isSuperAdmin = Boolean(user?.is_super_admin);

  const tabParam = searchParams.get("tab");
  const initialTab = TABS.some((t) => t.key === tabParam) ? tabParam : "profile";
  const [activeTab, setActiveTabState] = useState(initialTab);

  function setActiveTab(tabKey) {
    setActiveTabState(tabKey);
    setSearchParams(tabKey === "profile" ? {} : { tab: tabKey });
  }

  // ======================================================
  // KONFIGURASI AI TUNGGAL (OpenAI-Compatible)
  // ======================================================

  const [aiConfig, setAiConfig] = useState(null);
  const [aiConfigDraft, setAiConfigDraft] = useState({
    preset: "OLLAMA",
    baseUrl: "",
    apiKey: "",
    clearApiKey: false,
    model: "",
    visionModel: "",
  });
  const [aiConfigLoading, setAiConfigLoading] = useState(isSuperAdmin);
  const [aiConfigSaving, setAiConfigSaving] = useState(false);
  const [aiConfigError, setAiConfigError] = useState("");
  const [aiConfigSuccess, setAiConfigSuccess] = useState("");


  // ======================================================
  // SECRET_KEY (Pengaturan > Keamanan)
  //
  // Mengganti/merotasi SECRET_KEY membuat SEMUA sesi login
  // (termasuk sesi admin yang melakukan aksi ini) langsung tidak
  // valid — begitu backend membalas sukses, kita langsung logout
  // sendiri & arahkan ke halaman login, alih-alih menunggu
  // request berikutnya gagal dengan 401.
  // ======================================================

  const [secretKeyStatus, setSecretKeyStatus] = useState(null);
  const [secretKeyLoading, setSecretKeyLoading] = useState(isSuperAdmin);
  const [secretKeyError, setSecretKeyError] = useState("");

  const [secretKeyDraft, setSecretKeyDraft] = useState("");
  const [savingSecretKey, setSavingSecretKey] = useState(false);
  const [rotatingSecretKey, setRotatingSecretKey] = useState(false);

  // "confirm" -> null | "save" | "rotate". Dipakai untuk
  // menampilkan dialog konfirmasi sebelum benar-benar
  // mengeksekusi, karena aksi ini me-logout SEMUA orang yang
  // sedang login (termasuk siswa yang mungkin sedang tryout).
  const [secretKeyConfirm, setSecretKeyConfirm] = useState(null);


  // ======================================================
  // JARINGAN (Pengaturan > Jaringan)
  //
  // Menampilkan IP address laptop ini di WiFi/LAN yang aktif,
  // supaya admin tinggal membagikan URL-nya ke laptop/HP lain
  // di jaringan yang sama, tanpa perlu buka Command Prompt.
  // ======================================================

  const [networkInfo, setNetworkInfo] = useState(null);
  const [networkLoading, setNetworkLoading] = useState(isSuperAdmin);
  const [networkError, setNetworkError] = useState("");

  const [backupEnabled, setBackupEnabled] = useState(false);
  const [backupStatusError, setBackupStatusError] = useState("");

  const [dbSchemaStatus, setDbSchemaStatus] = useState(null);
  const [dbSchemaLoading, setDbSchemaLoading] = useState(true);
  const [dbSchemaError, setDbSchemaError] = useState("");
  const [dbSchemaUpdating, setDbSchemaUpdating] = useState(false);
  const [dbSchemaSuccess, setDbSchemaSuccess] = useState("");

  useEffect(() => {
    if (!isSuperAdmin) return;
    loadUnifiedAIConfig();
    loadSecretKeyStatus();
    loadNetworkInfo();
    loadPostgresBackupStatus();
    loadDbSchemaStatus();
  }, [isSuperAdmin]);

  useEffect(() => {
    if (isSuperAdmin && activeTab === "network") {
      loadNetworkInfo();
    }
  }, [activeTab, isSuperAdmin]);

  async function runWithStatus(
    { setLoading, setError, setSuccess, logLabel, fallbackMessage },
    task
  ) {
    setLoading(true);
    setError("");
    if (setSuccess) {
      setSuccess("");
    }
    try {
      await task();
    } catch (err) {
      console.error(logLabel, err);
      setError(err.message || fallbackMessage);
    } finally {
      setLoading(false);
    }
  }

  function loadNetworkInfo() {
    return runWithStatus(
      {
        setLoading: setNetworkLoading,
        setError: setNetworkError,
        logLabel: "GET NETWORK INFO ERROR:",
        fallbackMessage: "Gagal memuat info jaringan",
      },
      async () => {
        const data = await getNetworkInfo();
        setNetworkInfo(data);
      }
    );
  }

  async function loadPostgresBackupStatus() {
    setBackupStatusError("");
    try {
      const data = await getPostgresBackupStatus();
      setBackupEnabled(data.enabled === true);
      setBackupStatusError(data.message || "");
    } catch (err) {
      console.error("GET POSTGRES BACKUP STATUS ERROR:", err);
      setBackupStatusError(
        err.message === "Not Found"
          ? "Backend belum menyediakan endpoint Backup PostgreSQL. Perbarui dan restart backend server; fitur backup file tidak tersedia di Vercel."
          : err.message || "Gagal memeriksa ketersediaan backup PostgreSQL."
      );
    }
  }

  // Tab "Jaringan" disembunyikan sepenuhnya kalau backend berjalan
  // dalam mode "production" (server cloud) — fitur share IP LAN
  // tidak relevan di situ. Selama networkInfo belum termuat, tab
  // tetap ditampilkan dulu (menghindari salah sembunyi sebelum
  // tahu mode-nya).
  //
  const visibleTabs = TABS.filter((tab) => {
    if (!isSuperAdmin && tab.key !== "profile" && tab.key !== "ai-model") {
      return false;
    }
    if (tab.key === "network") {
      return networkInfo?.mode !== "production";
    }
    if (tab.key === "backup") {
      return backupEnabled;
    }
    return true;
  });

  if (
    !isSuperAdmin &&
    activeTab !== "profile" &&
    activeTab !== "ai-model"
  ) {
    setActiveTab("profile");
  } else if (activeTab === "network" && networkInfo?.mode === "production") {
    setActiveTab("profile");
  } else if (activeTab === "backup" && !backupEnabled) {
    setActiveTab("profile");
  }



  function loadSecretKeyStatus() {
    return runWithStatus(
      {
        setLoading: setSecretKeyLoading,
        setError: setSecretKeyError,
        logLabel: "GET SECRET KEY STATUS ERROR:",
        fallbackMessage: "Gagal memuat status SECRET_KEY",
      },
      async () => {
        const data = await getSecretKeyStatus();
        setSecretKeyStatus(data);
      }
    );
  }


  // Dipanggil setelah "Simpan"/"Rotasi" berhasil — backend sudah
  // mengganti key, jadi token yang sedang dipakai browser ini
  // pasti sudah tidak valid untuk request berikutnya. Logout
  // sendiri di sini lebih ramah daripada membiarkan user mengklik
  // sesuatu lalu tiba-tiba "terlempar" oleh error 401.
  function forceLogoutAfterSecretKeyChange(message) {
    logout();
    navigate("/login", {
      replace: true,
      state: { message },
    });
  }


  async function handleSaveSecretKey() {
    setSecretKeyError("");

    const value = secretKeyDraft.trim();

    if (value.length < 32) {
      setSecretKeyError("SECRET_KEY minimal 32 karakter demi keamanan.");
      return;
    }

    try {
      setSavingSecretKey(true);

      const data = await updateSecretKey(value);

      forceLogoutAfterSecretKeyChange(
        data.message ||
          "SECRET_KEY berhasil disimpan. Silakan login kembali."
      );
    } catch (err) {
      console.error("UPDATE SECRET KEY ERROR:", err);
      setSecretKeyError(err.message || "Gagal menyimpan SECRET_KEY");
      setSavingSecretKey(false);
      setSecretKeyConfirm(null);
    }
  }


  async function handleRotateSecretKey() {
    setSecretKeyError("");

    try {
      setRotatingSecretKey(true);

      const data = await rotateSecretKey();

      forceLogoutAfterSecretKeyChange(
        data.message ||
          "SECRET_KEY berhasil dirotasi. Silakan login kembali."
      );
    } catch (err) {
      console.error("ROTATE SECRET KEY ERROR:", err);
      setSecretKeyError(err.message || "Gagal merotasi SECRET_KEY");
      setRotatingSecretKey(false);
      setSecretKeyConfirm(null);
    }
  }


  function syncAiConfigState(data) {
    setAiConfig(data);
    setAiConfigDraft({
      preset: data.preset || "CUSTOM",
      baseUrl: data.base_url || "",
      apiKey: "",
      clearApiKey: false,
      model: data.model || "",
      visionModel: data.vision_model || "",
    });
  }

  function loadUnifiedAIConfig() {
    return runWithStatus(
      {
        setLoading: setAiConfigLoading,
        setError: setAiConfigError,
        logLabel: "GET UNIFIED AI CONFIG ERROR:",
        fallbackMessage: "Gagal memuat konfigurasi AI.",
      },
      async () => {
        const data = await getUnifiedAIConfig();
        syncAiConfigState(data);
      }
    );
  }

  function handleSelectAIPreset(presetKey) {
    const presetItem = aiConfig?.presets?.find((item) => item.key === presetKey);
    setAiConfigError("");
    setAiConfigSuccess("");
    setAiConfigDraft((prev) => ({
      ...prev,
      preset: presetKey,
      baseUrl: presetItem ? presetItem.base_url : prev.baseUrl,
      model: presetItem?.default_model || prev.model,
      visionModel: presetItem?.default_vision_model ?? "",
      clearApiKey: false,
    }));
  }

  function handleSaveUnifiedAIConfig(event) {
    if (event?.preventDefault) {
      event.preventDefault();
    }
    return runWithStatus(
      {
        setLoading: setAiConfigSaving,
        setError: setAiConfigError,
        setSuccess: setAiConfigSuccess,
        logLabel: "SAVE UNIFIED AI CONFIG ERROR:",
        fallbackMessage: "Gagal menyimpan konfigurasi AI.",
      },
      async () => {
        const data = await updateUnifiedAIConfig({
          preset: aiConfigDraft.preset,
          baseUrl: aiConfigDraft.baseUrl,
          model: aiConfigDraft.model,
          visionModel: aiConfigDraft.visionModel,
          apiKey: aiConfigDraft.apiKey ? aiConfigDraft.apiKey : null,
          clearApiKey: aiConfigDraft.clearApiKey,
        });
        syncAiConfigState(data);
        setAiConfigSuccess(
          data.online
            ? `Konfigurasi AI disimpan dan terhubung (${data.label}).`
            : `Konfigurasi AI disimpan, namun koneksi belum aktif: ${data.detail || "periksa endpoint/key."}`
        );
      }
    );
  }

  function loadDbSchemaStatus() {
    return runWithStatus(
      {
        setLoading: setDbSchemaLoading,
        setError: setDbSchemaError,
        logLabel: "GET DB SCHEMA STATUS ERROR:",
        fallbackMessage: "Gagal memeriksa versi skema database.",
      },
      async () => {
        const data = await getDbSchemaStatus();
        setDbSchemaStatus(data);
      }
    );
  }

  function handleUpdateDbSchema() {
    return runWithStatus(
      {
        setLoading: setDbSchemaUpdating,
        setError: setDbSchemaError,
        setSuccess: setDbSchemaSuccess,
        logLabel: "UPDATE DB SCHEMA ERROR:",
        fallbackMessage: "Gagal memperbarui skema database.",
      },
      async () => {
        const result = await updateDbSchema();
        setDbSchemaSuccess(result.message || "Skema database berhasil diperbarui.");
        await loadDbSchemaStatus();
      }
    );
  }

  return {
    activeTab,
    aiConfig,
    aiConfigDraft,
    aiConfigError,
    aiConfigLoading,
    aiConfigSaving,
    aiConfigSuccess,
    backupStatusError,
    backupEnabled,
    dbSchemaError,
    dbSchemaLoading,
    dbSchemaStatus,
    dbSchemaSuccess,
    dbSchemaUpdating,
    forceLogoutAfterSecretKeyChange,
    handleRotateSecretKey,
    handleSaveSecretKey,
    handleSaveUnifiedAIConfig,
    handleSelectAIPreset,
    handleUpdateDbSchema,
    loadDbSchemaStatus,
    loadNetworkInfo,
    loadPostgresBackupStatus,
    loadSecretKeyStatus,
    loadUnifiedAIConfig,
    navigate,
    networkError,
    networkInfo,
    networkLoading,
    rotatingSecretKey,
    savingSecretKey,
    secretKeyConfirm,
    secretKeyDraft,
    secretKeyError,
    secretKeyLoading,
    secretKeyStatus,
    setActiveTab,
    setAiConfigDraft,
    setNetworkError,
    setNetworkInfo,
    setNetworkLoading,
    setRotatingSecretKey,
    setSavingSecretKey,
    setSecretKeyConfirm,
    setSecretKeyDraft,
    setSecretKeyError,
    setSecretKeyLoading,
    setSecretKeyStatus,
    visibleTabs,
  };
}
