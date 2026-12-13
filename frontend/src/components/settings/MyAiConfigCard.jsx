import { useEffect, useState } from "react";
import toast from "react-hot-toast";
import { useAuth } from "../../auth/AuthContext";
import { IconCpu, IconEye, IconEyeOff } from "../Icons";
import { ROLES } from "../../constants/roles";
import {
  deleteMyAiConfig,
  getMyAiConfig,
  updateMyAiConfig,
} from "../../services/api";
import "./settings.css";

function MyAiConfigCard() {
  const { user } = useAuth();
  const isDemo = user?.role === ROLES.DEMO_VIEWER;

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [showApiKey, setShowApiKey] = useState(false);

  const [presets, setPresets] = useState([]);
  const [configured, setConfigured] = useState(false);
  const [online, setOnline] = useState(false);
  const [statusDetail, setStatusDetail] = useState("");
  const [maskedKey, setMaskedKey] = useState("");

  const [preset, setPreset] = useState("GEMINI");
  const [baseUrl, setBaseUrl] = useState("");
  const [model, setModel] = useState("");
  const [visionModel, setVisionModel] = useState("");
  const [apiKey, setApiKey] = useState("");

  useEffect(() => {
    let active = true;
    getMyAiConfig()
      .then((res) => {
        if (!active || !res) return;
        setPresets(Array.isArray(res.presets) ? res.presets : []);
        setConfigured(Boolean(res.configured));
        setOnline(Boolean(res.online));
        setStatusDetail(res.detail || "");
        setMaskedKey(res.masked_key || "");
        setPreset(res.preset || "GEMINI");
        setBaseUrl(res.base_url || "");
        setModel(res.model || "");
        setVisionModel(res.vision_model || "");
      })
      .catch((err) => {
        if (active) setStatusDetail(err.message || "Gagal memuat konfigurasi AI.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const selectedPreset = presets.find((p) => p.key === preset);

  const handlePresetChange = (nextPreset) => {
    setPreset(nextPreset);
    const meta = presets.find((p) => p.key === nextPreset);
    if (meta) {
      setBaseUrl(meta.base_url || "");
      setModel(meta.default_model || "");
      setVisionModel(meta.default_vision_model || "");
    }
  };

  const handleSave = async (e) => {
    e.preventDefault();
    if (!model.trim()) {
      toast.error("Nama model AI wajib diisi.");
      return;
    }
    setSaving(true);
    try {
      const res = await updateMyAiConfig({
        preset,
        base_url: baseUrl.trim(),
        model: model.trim(),
        vision_model: visionModel.trim(),
        api_key: apiKey.trim() || null,
        clear_api_key: false,
      });
      setConfigured(Boolean(res.configured));
      setOnline(Boolean(res.online));
      setStatusDetail(res.detail || "");
      setMaskedKey(res.masked_key || "");
      setApiKey("");
      toast.success(
        res.online
          ? "Konfigurasi AI pribadi tersimpan dan terhubung."
          : "Konfigurasi AI pribadi tersimpan (periksa status koneksi)."
      );
    } catch (err) {
      toast.error(err.message || "Gagal menyimpan konfigurasi AI pribadi.");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    setDeleting(true);
    try {
      await deleteMyAiConfig();
      const fresh = await getMyAiConfig();
      setConfigured(Boolean(fresh?.configured));
      setOnline(Boolean(fresh?.online));
      setStatusDetail(fresh?.detail || "");
      setMaskedKey("");
      setApiKey("");
      toast.success("Konfigurasi AI pribadi dihapus.");
    } catch (err) {
      toast.error(err.message || "Gagal menghapus konfigurasi AI pribadi.");
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="dashboard-card settings-card settings-span-all">
      <h2>
        <IconCpu size={18} /> Konfigurasi AI Saya (API Key Pribadi)
      </h2>
      <p className="settings-desc">
        Gunakan API Key AI pribadi Anda (mis. Gemini atau Groq) agar pembuatan dan
        impor soal AI memakai kuota milik Anda sendiri tanpa menumpang kuota platform.
      </p>

      {loading ? (
        <div className="settings-loading">Memuat konfigurasi AI...</div>
      ) : (
        <>
          <div className="settings-ai-status">
            <div className="settings-ai-status-main">
              <div className="settings-ai-status-header">
                <span
                  className={`settings-provider-status ${
                    online ? "is-online" : "is-offline"
                  }`}
                >
                  {online
                    ? "Terhubung"
                    : configured
                      ? "Belum Terhubung"
                      : "Belum Diatur"}
                </span>
                <strong>{selectedPreset?.label || preset}</strong>
                <code>{model || "-"}</code>
              </div>
              <div className="settings-muted">
                {statusDetail ||
                  "Simpan API Key pribadi untuk mengaktifkan AI milik Anda sendiri."}
              </div>
            </div>
          </div>

          <form onSubmit={handleSave}>
            {presets.length > 0 && (
              <div className="form-group">
                <span id="my-ai-preset-label" className="settings-block-title">
                  Preset Layanan AI
                </span>
                <div
                  className="settings-ai-presets"
                  role="group"
                  aria-labelledby="my-ai-preset-label"
                >
                  {presets.map((p) => {
                    const active = preset === p.key;
                    return (
                      <button
                        key={p.key}
                        type="button"
                        className={`settings-preset-btn${active ? " is-active" : ""}`}
                        aria-pressed={active}
                        disabled={saving || deleting || isDemo}
                        onClick={() => handlePresetChange(p.key)}
                      >
                        {p.label}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            <div className="settings-cols">
              <div className="form-group">
                <label htmlFor="my-ai-base-url">Endpoint / Base URL</label>
                <input
                  id="my-ai-base-url"
                  type="url"
                  value={baseUrl}
                  disabled={saving || deleting || isDemo}
                  onChange={(e) => setBaseUrl(e.target.value)}
                  placeholder="https://generativelanguage.googleapis.com/v1beta/openai"
                  required
                />
              </div>

              <div className="form-group">
                <label htmlFor="my-ai-api-key">
                  API Key Pribadi {maskedKey ? `(tersimpan: ${maskedKey})` : ""}
                </label>
                <div className="settings-ai-input-group">
                  <input
                    id="my-ai-api-key"
                    type={showApiKey ? "text" : "password"}
                    autoComplete="new-password"
                    value={apiKey}
                    disabled={saving || deleting || isDemo}
                    onChange={(e) => setApiKey(e.target.value)}
                    placeholder={
                      maskedKey
                        ? "Kosongkan jika tetap memakai API Key tersimpan"
                        : "Tempel API Key pribadi Anda"
                    }
                  />
                  <button
                    type="button"
                    className="secondary-button settings-ai-icon-btn"
                    aria-label={
                      showApiKey ? "Sembunyikan API key" : "Tampilkan API key"
                    }
                    aria-pressed={showApiKey}
                    onClick={() => setShowApiKey((prev) => !prev)}
                  >
                    {showApiKey ? (
                      <IconEyeOff size={16} />
                    ) : (
                      <IconEye size={16} />
                    )}
                  </button>
                </div>
              </div>
            </div>

            <div className="settings-cols">
              <div className="form-group">
                <label htmlFor="my-ai-model">Model Utama</label>
                <input
                  id="my-ai-model"
                  type="text"
                  value={model}
                  disabled={saving || deleting || isDemo}
                  onChange={(e) => setModel(e.target.value)}
                  placeholder="Contoh: gemini-2.5-flash"
                  required
                />
              </div>

              <div className="form-group">
                <label htmlFor="my-ai-vision-model">
                  Model Vision (Opsional)
                </label>
                <input
                  id="my-ai-vision-model"
                  type="text"
                  value={visionModel}
                  disabled={saving || deleting || isDemo}
                  onChange={(e) => setVisionModel(e.target.value)}
                  placeholder="Kosongkan untuk memakai Model Utama"
                />
              </div>
            </div>

            <div className="settings-ai-actions">
              {configured && (
                <button
                  type="button"
                  className="settings-danger-btn"
                  disabled={saving || deleting || isDemo}
                  onClick={handleDelete}
                >
                  {deleting ? "Menghapus..." : "Hapus AI Pribadi"}
                </button>
              )}
              <button
                type="submit"
                className="primary-button"
                disabled={saving || deleting || isDemo}
              >
                {saving ? "Menyimpan & Menguji..." : "Simpan & Uji Koneksi"}
              </button>
            </div>
          </form>
        </>
      )}
    </div>
  );
}

export default MyAiConfigCard;
