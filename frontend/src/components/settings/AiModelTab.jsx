import { useState } from "react";
import { IconCpu, IconEye, IconEyeOff, IconRefresh } from "../Icons";

const PRESET_MODEL_HINTS = {
  OLLAMA: "Contoh Ollama lokal: qwen2.5:7b, llama3.1:8b, atau gemma2:9b.",
  GEMINI: "Contoh Gemini: gemini-2.5-flash atau gemini-2.5-pro.",
  OPENAI: "Contoh OpenAI: gpt-4o-mini atau gpt-4.1-mini.",
  OPENROUTER: "Contoh OpenRouter: google/gemini-2.5-flash atau openai/gpt-4o-mini.",
  GROQ: "Contoh Groq: llama-3.3-70b-versatile atau qwen/qwen3-32b.",
  CUSTOM: "Isi nama model sesuai endpoint OpenAI-compatible yang digunakan.",
};

export default function AiModelTab({ data }) {
  const {
    aiConfig,
    aiConfigDraft,
    aiConfigError,
    aiConfigLoading,
    aiConfigSaving,
    aiConfigSuccess,
    handleSaveUnifiedAIConfig,
    handleSelectAIPreset,
    loadUnifiedAIConfig,
    setAiConfigDraft,
  } = data;

  const [showApiKey, setShowApiKey] = useState(false);

  const selectedPreset = aiConfig?.presets?.find(
    (item) => item.key === aiConfigDraft.preset
  );
  const requiresApiKey = Boolean(selectedPreset?.requires_api_key);
  const presets = aiConfig?.presets ?? [];

  const hasUnsavedChanges = Boolean(
    aiConfig &&
      (aiConfigDraft.preset !== (aiConfig.preset || "CUSTOM") ||
        aiConfigDraft.baseUrl.trim() !== (aiConfig.base_url || "").trim() ||
        aiConfigDraft.model.trim() !== (aiConfig.model || "").trim() ||
        aiConfigDraft.visionModel.trim() !== (aiConfig.vision_model || "").trim() ||
        Boolean(aiConfigDraft.apiKey) ||
        aiConfigDraft.clearApiKey)
  );

  const modelHint =
    PRESET_MODEL_HINTS[aiConfigDraft.preset] ||
    (selectedPreset?.default_model
      ? `Contoh untuk ${selectedPreset.label}: ${selectedPreset.default_model}.`
      : "Dipakai untuk generate soal, pembahasan, verifikasi jawaban, impor dokumen, dan auto-tag.");

  return (
    <div className="dashboard-card settings-card">
      <h2>
        <IconCpu size={18} /> Konfigurasi AI Aktif
      </h2>
      <p className="settings-desc">
        Satu konfigurasi AI digunakan untuk seluruh fitur (Generate Soal, Pembahasan,
        Verifikasi, Impor Dokumen, Auto-Tag, dan Impor Gambar). Pilih preset atau isi
        endpoint OpenAI-compatible sesuai server yang digunakan.
      </p>

      {aiConfigLoading && (
        <div className="settings-loading">Memeriksa konfigurasi dan koneksi AI...</div>
      )}

      {!aiConfigLoading && aiConfigError && (
        <div className="error-message" role="alert">
          {aiConfigError}
        </div>
      )}

      {aiConfigSuccess && (
        <div className="success-message" role="status">
          {aiConfigSuccess}
        </div>
      )}

      {!aiConfigLoading && aiConfig && (
        <>
          <div className="settings-ai-status">
            <div className="settings-ai-status-main">
              <div className="settings-ai-status-header">
                <span
                  className={`settings-provider-status ${
                    aiConfig.online ? "is-online" : "is-offline"
                  }`}
                >
                  {aiConfig.online ? "Terhubung" : "Belum Terhubung"}
                </span>
                <strong>{aiConfig.label}</strong>
                <code>{aiConfig.model || "-"}</code>
              </div>
              <div className="settings-muted">
                {aiConfig.detail || "Simpan konfigurasi untuk menguji koneksi AI."}
              </div>
            </div>
            <button
              type="button"
              className="secondary-button"
              disabled={aiConfigLoading || aiConfigSaving}
              onClick={loadUnifiedAIConfig}
              title="Uji ulang koneksi konfigurasi AI yang sedang tersimpan"
            >
              <IconRefresh size={16} /> Periksa Koneksi Tersimpan
            </button>
          </div>

          <form onSubmit={handleSaveUnifiedAIConfig}>
            <div className="form-group">
              <span id="ai-preset-label" className="settings-block-title">
                Preset Layanan AI
              </span>
              <div
                className="settings-ai-presets"
                role="group"
                aria-labelledby="ai-preset-label"
              >
                {presets.map((preset) => {
                  const active = aiConfigDraft.preset === preset.key;
                  return (
                    <button
                      key={preset.key}
                      type="button"
                      className={active ? "primary-button" : "secondary-button"}
                      aria-pressed={active}
                      onClick={() => handleSelectAIPreset(preset.key)}
                      disabled={aiConfigSaving}
                    >
                      {preset.label}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="settings-cols">
              <div className="form-group">
                <label htmlFor="ai-base-url">Endpoint / Base URL</label>
                <input
                  id="ai-base-url"
                  type="url"
                  value={aiConfigDraft.baseUrl}
                  onChange={(e) =>
                    setAiConfigDraft((prev) => ({ ...prev, baseUrl: e.target.value }))
                  }
                  placeholder="Contoh: http://localhost:11434/v1"
                  required
                />
                <small className="settings-muted">
                  Untuk Ollama lokal, alamat <code>http://localhost:11434</code> otomatis
                  diarahkan ke endpoint <code>/v1</code>.
                </small>
              </div>

              <div className="form-group">
                <label htmlFor="ai-api-key">
                  API Key {requiresApiKey ? "(Wajib)" : "(Opsional)"}
                </label>
                <div className="settings-ai-input-group">
                  <input
                    id="ai-api-key"
                    type={showApiKey ? "text" : "password"}
                    value={aiConfigDraft.apiKey}
                    onChange={(e) =>
                      setAiConfigDraft((prev) => ({
                        ...prev,
                        apiKey: e.target.value,
                        clearApiKey: false,
                      }))
                    }
                    placeholder={
                      aiConfig.api_key_configured
                        ? `Tersimpan (${aiConfig.masked_key || "••••"}) — kosongkan jika tidak diubah`
                        : requiresApiKey
                          ? "Masukkan API key layanan AI"
                          : "Kosongkan jika server lokal tidak memakai key"
                    }
                    autoComplete="new-password"
                  />
                  <button
                    type="button"
                    className="secondary-button settings-ai-icon-btn"
                    aria-label={showApiKey ? "Sembunyikan API key" : "Tampilkan API key"}
                    aria-pressed={showApiKey}
                    onClick={() => setShowApiKey((prev) => !prev)}
                  >
                    {showApiKey ? <IconEyeOff size={16} /> : <IconEye size={16} />}
                  </button>
                </div>
                {aiConfig.api_key_configured && !aiConfigDraft.clearApiKey && (
                  <button
                    type="button"
                    className="link-button settings-ai-clear-btn"
                    onClick={() =>
                      setAiConfigDraft((prev) => ({
                        ...prev,
                        apiKey: "",
                        clearApiKey: true,
                      }))
                    }
                  >
                    Hapus API key tersimpan
                  </button>
                )}
                {aiConfigDraft.clearApiKey && (
                  <small className="settings-muted">
                    API key tersimpan akan dihapus saat Anda klik Simpan.
                  </small>
                )}
              </div>
            </div>

            <div className="settings-cols">
              <div className="form-group">
                <label htmlFor="ai-model-name">Model Utama</label>
                <input
                  id="ai-model-name"
                  type="text"
                  value={aiConfigDraft.model}
                  onChange={(e) =>
                    setAiConfigDraft((prev) => ({ ...prev, model: e.target.value }))
                  }
                  placeholder={selectedPreset?.default_model || "Contoh: gemini-2.5-flash"}
                  required
                />
                <small className="settings-muted">
                  {modelHint} Dipakai untuk generate soal, pembahasan, verifikasi jawaban,
                  impor dokumen, dan auto-tag.
                </small>
              </div>

              <div className="form-group">
                <label htmlFor="ai-vision-model">Model Vision (Opsional)</label>
                <input
                  id="ai-vision-model"
                  type="text"
                  value={aiConfigDraft.visionModel}
                  onChange={(e) =>
                    setAiConfigDraft((prev) => ({
                      ...prev,
                      visionModel: e.target.value,
                    }))
                  }
                  placeholder="Kosongkan untuk memakai Model Utama"
                />
                <small className="settings-muted">
                  Khusus fitur Impor Soal dari Gambar (mis. <code>qwen3vl:8b</code> untuk
                  Ollama).
                </small>
              </div>
            </div>

            <div className="settings-ai-actions">
              {hasUnsavedChanges && (
                <span className="settings-ai-dirty">
                  Ada perubahan yang belum disimpan
                </span>
              )}
              <button
                type="submit"
                className="primary-button"
                disabled={aiConfigSaving}
              >
                {aiConfigSaving ? "Menyimpan & Menguji..." : "Simpan & Uji Koneksi"}
              </button>
            </div>
          </form>
        </>
      )}
    </div>
  );
}
