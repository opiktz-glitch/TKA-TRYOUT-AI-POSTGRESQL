// =====================================================

// API BASE URL — AUTO-DETECT UNTUK AKSES LEWAT WIFI/LAN

//

// Kalau VITE_API_URL diisi manual di .env, itu yang dipakai

// (prioritas tertinggi, dipakai saat deploy ke domain asli).

//

// Kalau TIDAK diisi, base URL diturunkan dari alamat yang

// dipakai browser membuka halaman ini (window.location.hostname):

//   - Dibuka lewat http://localhost:5173      -> API di localhost:8000

//   - Dibuka lewat http://192.168.1.5:5173    -> API di 192.168.1.5:8000

//

// Ini penting untuk akses dari laptop LAIN di WiFi yang sama:

// kalau di-hardcode ke "localhost:8000", laptop lain akan mencoba

// menghubungi backend di LAPTOP MEREKA SENDIRI (yang tidak ada),

// bukan ke laptop admin. Dengan window.location.hostname, request

// otomatis diarahkan ke IP yang sama dengan yang dipakai membuka

// frontend-nya, jadi admin tidak perlu mengubah kode/.env setiap

// kali pindah jaringan WiFi.

function resolveApiBaseUrl() {



  // Semua path di file ini (lihat pemanggilan apiFetch, mis.

  // "/api/auth/login") SUDAH diawali "/" sendiri. Kalau

  // VITE_API_URL yang diisi manual (mis. di Environment

  // Variables Vercel) juga diakhiri "/", hasil gabungannya jadi

  // double slash ("https://host.com//api/auth/login"). Reverse

  // proxy hosting (Back4App/Render/dll) sering me-redirect

  // double-slash semacam itu ke single-slash — dan redirect

  // 301/302 itu bikin BROWSER MENGUBAH METHOD POST JADI GET

  // secara otomatis (perilaku standar fetch, bukan bug di sini),

  // yang akhirnya bikin login gagal dengan pesan aneh "405

  // Method Not Allowed" padahal kodenya sudah benar kirim POST.

  // .replace(/\/+$/, "") menghapus SEMUA garis miring di akhir

  // string, jadi baik "https://host.com/" maupun

  // "https://host.com" sama-sama aman dipakai.

  if (import.meta.env.VITE_API_URL) {

    return import.meta.env.VITE_API_URL.replace(/\/+$/, "");

  }



  const { protocol, hostname } = window.location;



  return `${protocol}//${hostname}:8000`;

}



const API_BASE_URL = resolveApiBaseUrl();





// =====================================================

// EXTRACT ERROR MESSAGE

//

// FastAPI/backend membalas error dalam beberapa bentuk:

// - HTTPException manual    -> { detail: "Pesan error" }

// - Validasi Pydantic (422) -> { detail: "Pesan A; Pesan B" }

//   Sejak backend/main.py punya validation_exception_handler

//   (translator error Pydantic ke Bahasa Indonesia), FastAPI

//   TIDAK LAGI mengirim detail berbentuk array untuk error

//   validasi — sudah digabung jadi satu string ("; " sebagai

//   pemisah bila lebih dari satu field bermasalah) dan sudah

//   diterjemahkan, jadi cabang string di bawah ini yang dipakai.

//

// Cabang Array.isArray tetap dipertahankan sebagai fallback

// jaga-jaga, kalau-kalau ada endpoint lain (di luar

// validation_exception_handler) yang suatu saat mengirim

// `detail` berbentuk array mentah ala FastAPI default —

// supaya tidak muncul pesan rusak seperti "[object Object]".

// =====================================================



function extractErrorMessage(data) {



  if (!data) {

    return "";

  }



  if (typeof data.detail === "string") {

    return data.detail;

  }

  if (data.detail && typeof data.detail === "object" && !Array.isArray(data.detail)) {

    if (typeof data.detail.message === "string") {

      return data.detail.message;

    }

  }



  if (Array.isArray(data.detail) && data.detail.length > 0) {

    return data.detail

      .map((item) => item?.msg || item?.message || JSON.stringify(item))

      .join(", ");

  }



  if (typeof data.message === "string") {

    return data.message;

  }



  return "";

}





// =====================================================

// APIFETCH — helper pusat untuk semua request

//

// - Otomatis menambahkan Authorization header dari token

//   di localStorage (kecuali diminta sebaliknya).

// - Otomatis parse JSON & lempar Error dengan pesan dari

//   backend (`detail`) kalau response tidak ok.

// - Kalau backend membalas 401 (token invalid/kedaluwarsa),

//   hapus token dan broadcast event "auth:unauthorized"

//   supaya AuthContext bisa logout user secara global,

//   di halaman mana pun dia sedang berada.

// =====================================================



async function apiFetch(

  path,

  {

    method = "GET",

    body,

    auth = true,

    ...rest

  } = {}

) {



  // Upload file (mis. impor soal dari dokumen) mengirim FormData,

  // BUKAN JSON — kalau Content-Type dipaksa "application/json" di

  // sini, browser tidak akan menambahkan boundary multipart yang

  // benar dan request akan gagal di sisi backend. Untuk FormData,

  // Content-Type SENGAJA tidak diisi sama sekali supaya browser

  // yang menentukan sendiri (termasuk boundary-nya).

  const isFormData =

    typeof FormData !== "undefined" && body instanceof FormData;



  const headers = {

    ...(rest.headers || {}),

  };



  if (body !== undefined && !isFormData) {

    headers["Content-Type"] = "application/json";

  }



  if (auth) {

    const token = localStorage.getItem("access_token");



    if (token) {

      headers["Authorization"] = `Bearer ${token}`;

    }

  }



  let response;

  try {

    response = await fetch(`${API_BASE_URL}${path}`, {

      method,

      headers,

      body:

        body === undefined

          ? undefined

          : (isFormData ? body : JSON.stringify(body)),

      ...rest,

    });

  } catch (err) {

    if (err.message && err.message.includes("Failed to fetch")) {

      throw new Error(

        "Koneksi terputus atau proses AI terlalu lama (timeout). " +

        "Ini biasanya terjadi jika pemrosesan memakan waktu lebih dari 10 detik. " +

        "Silakan coba lagi atau gunakan model AI yang lebih ringan."

      );

    }

    throw err;

  }



  // -----------------------------------------------------

  // SESI KEDALUWARSA / TOKEN TIDAK VALID

  // -----------------------------------------------------



  if (response.status === 401 && auth) {

    const errorData = await response.json().catch(() => ({}));

    const message = extractErrorMessage(errorData) || "Sesi Anda telah berakhir. Silakan login kembali.";



    localStorage.removeItem("access_token");



    window.dispatchEvent(

      new CustomEvent("auth:unauthorized", { detail: { message } })

    );



    throw new Error(message);

  }





  const data = await response.json().catch(() => ({}));



  if (!response.ok) {



    const errorMessage = extractErrorMessage(data);



    if (response.status === 429) {

      throw new Error(

        errorMessage || "Terlalu banyak percobaan. Coba lagi nanti."

      );

    }



    throw new Error(

      errorMessage || "Terjadi kesalahan pada server"

    );

  }



  return data;

}





// =====================================================

// AUTH

// =====================================================



export async function login(username, password) {

  // auth:false — endpoint login tidak butuh token,

  // dan kegagalan login TIDAK boleh memicu event

  // auth:unauthorized (itu untuk sesi yang sudah berjalan).

  return apiFetch("/api/auth/login", {

    method: "POST",

    body: { username, password },

    auth: false,

  });

}



export async function registerPublic(payload) {

  return apiFetch("/api/auth/register", {

    method: "POST",

    body: payload,

    auth: false,

  });

}



export async function verifyEmail(token) {

  return apiFetch("/api/auth/verify-email", {

    method: "POST",

    body: { token },

    auth: false,

  });

}



export async function resendVerification(email) {

  return apiFetch("/api/auth/resend-verification", {

    method: "POST",

    body: { email },

    auth: false,

  });

}



export async function forgotPassword(email, turnstileToken = null) {

  return apiFetch("/api/auth/forgot-password", {

    method: "POST",

    body: { email, turnstile_token: turnstileToken },

    auth: false,

  });

}



export async function resetPassword(token, newPassword) {

  return apiFetch("/api/auth/reset-password", {

    method: "POST",

    body: { token, new_password: newPassword },

    auth: false,

  });

}



export async function getCurrentUser() {

  return apiFetch("/api/auth/me");

}



export async function logoutApi() {

  // Best-effort: membebaskan slot sesi di server supaya akun ini

  // bisa langsung dipakai login lagi di tempat lain. Kegagalan di

  // sini TIDAK boleh menghalangi logout lokal (hapus token) tetap

  // jalan — lihat pemanggilnya di AuthContext.jsx.

  return apiFetch("/api/auth/logout", {

    method: "POST",

  });

}



export async function changeMyPassword(currentPassword, newPassword) {

  return apiFetch("/api/auth/change-password", {

    method: "PUT",

    body: {

      current_password: currentPassword,

      new_password: newPassword,

    },

  });

}



export async function updateMyAccountProfile(fullName, email) {
  const body = { full_name: fullName };
  if (email !== undefined) {
    body.email = email;
  }
  return apiFetch("/api/auth/profile", {
    method: "PUT",
    body,
  });
}

export async function updateMyPrivacy(leaderboardOptOut) {
  return apiFetch("/api/auth/privacy", {
    method: "PATCH",
    body: { leaderboard_opt_out: Boolean(leaderboardOptOut) },
  });
}

export async function deleteMyAccount(password) {
  return apiFetch("/api/auth/delete-my-account", {
    method: "POST",
    body: { password },
  });
}

export async function getMyAiConfig() {
  return apiFetch("/api/settings/my-ai-config");
}

export async function updateMyAiConfig(payload) {
  return apiFetch("/api/settings/my-ai-config", {
    method: "PUT",
    body: payload,
  });
}

export async function deleteMyAiConfig() {
  return apiFetch("/api/settings/my-ai-config", {
    method: "DELETE",
  });
}





// =====================================================

// USERS

// =====================================================



export async function getUsers() {

  return apiFetch("/api/users");

}



export async function createUser(userData) {

  return apiFetch("/api/users", {

    method: "POST",

    body: userData,

  });

}



export async function updateUser(userId, userData) {

  return apiFetch(`/api/users/${userId}`, {

    method: "PUT",

    body: userData,

  });

}



export async function deleteUser(userId) {

  return apiFetch(`/api/users/${userId}`, {

    method: "DELETE",

  });

}



export async function resetUserPassword(userId, newPassword) {

  return apiFetch(`/api/users/${userId}/password`, {

    method: "PUT",

    body: { new_password: newPassword },

  });

}



export async function forceLogoutUser(userId) {

  return apiFetch(`/api/users/${userId}/force-logout`, {

    method: "POST",

  });

}





// =====================================================

// SUBJECTS (MATA PELAJARAN)

// =====================================================



export async function getSubjects() {

  return apiFetch("/api/subjects");

}



export async function createSubject(subjectData) {

  return apiFetch("/api/subjects", {

    method: "POST",

    body: subjectData,

  });

}



export async function updateSubject(subjectId, subjectData) {

  return apiFetch(`/api/subjects/${subjectId}`, {

    method: "PUT",

    body: subjectData,

  });

}



export async function deleteSubject(subjectId) {

  return apiFetch(`/api/subjects/${subjectId}`, {

    method: "DELETE",

  });

}





// =====================================================

// QUESTIONS (BANK SOAL)

// =====================================================



export async function getQuestions(params = {}) {

  const query = new URLSearchParams();



  if (params.page) query.append("page", params.page);

  if (params.limit) query.append("limit", params.limit);

  if (params.search) query.append("search", params.search);

  if (params.subjectFilter) query.append("subject_id", params.subjectFilter);
  if (params.questionTypeFilter) query.append("question_type", params.questionTypeFilter);
  if (params.faseFilter) query.append("fase", params.faseFilter);
  if (params.kelasFilter) query.append("kelas", params.kelasFilter);
  if (params.materiFilter) query.append("materi", params.materiFilter);

  if (params.difficultyFilter) query.append("difficulty", params.difficultyFilter);

  if (params.statusFilter === "ACTIVE") query.append("is_active", "true");

  if (params.statusFilter === "INACTIVE") query.append("is_active", "false");

  if (params.explanationFilter) query.append("explanation_status", params.explanationFilter);

  if (params.hasImageFilter) query.append("has_image", params.hasImageFilter === "WITH_IMAGE");

  if (params.sourceFilter) query.append("source", params.sourceFilter);

  if (params.onlyMine) query.append("only_mine", "true");



  const queryString = query.toString();

  const url = queryString ? `/api/questions?${queryString}` : "/api/questions";



  return apiFetch(url, { method: "GET" });

}



// Detail satu soal (teks lengkap + opsi jawaban).

export async function getQuestion(questionId) {

  return apiFetch(`/api/questions/${questionId}`);

}



export async function createQuestion(questionData) {

  return apiFetch("/api/questions", {

    method: "POST",

    body: questionData,

  });

}



export async function updateQuestion(questionId, questionData) {

  return apiFetch(`/api/questions/${questionId}`, {

    method: "PUT",

    body: questionData,

  });

}



export async function deleteQuestion(questionId) {

  return apiFetch(`/api/questions/${questionId}`, {

    method: "DELETE",

  });

}



// -----------------------------------------------------

// GAMBAR SOAL

//

// GET /api/questions/{id}/image butuh header Authorization (sama

// seperti endpoint lain) -- tag <img src="..."> polos TIDAK BISA

// mengirim header sendiri, jadi tidak bisa langsung dipasang sebagai

// src. Solusinya: fetch manual pakai token (BUKAN lewat apiFetch,

// karena apiFetch selalu coba response.json() -- responsnya di sini

// bytes gambar, bukan JSON), lalu ubah jadi blob URL lokal browser

// yang BARU BISA dipasang ke <img src>.

//

// Pemanggil WAJIB memanggil URL.revokeObjectURL(url) waktu selesai

// pakai (biasanya di cleanup useEffect) -- kalau tidak, blob URL

// menumpuk di memori browser tiap kali komponennya render ulang.

// -----------------------------------------------------



export async function fetchQuestionImageUrl(questionId) {

  const token = localStorage.getItem("access_token");



  const response = await fetch(

    `${API_BASE_URL}/api/questions/${questionId}/image`,

    {

      headers: token ? { Authorization: `Bearer ${token}` } : {},

    }

  );



  if (!response.ok) {

    throw new Error("Gagal memuat gambar soal");

  }



  const blob = await response.blob();

  return URL.createObjectURL(blob);

}



export async function uploadQuestionImage(questionId, file) {

  const formData = new FormData();

  formData.append("file", file);



  return apiFetch(`/api/questions/${questionId}/image`, {

    method: "POST",

    body: formData,

  });

}



export async function deleteQuestionImage(questionId) {

  return apiFetch(`/api/questions/${questionId}/image`, {

    method: "DELETE",

  });

}



// Generate draft soal pakai AI (Ollama lokal). Generation lokal

// bisa memakan waktu cukup lama, jadi dikasih timeout sendiri

// (150 detik) yang lebih longgar daripada request biasa, supaya

// guru dapat pesan yang jelas kalau macet alih-alih menunggu

// tanpa batas.

export async function previewAIPrompt(payload) {

  return await apiFetch("/api/questions/ai-generate/prompt", {

    method: "POST",

    body: payload,

  });

}



export async function generateAIQuestion(payload) {

  const controller = new AbortController();

  const timeoutId = setTimeout(() => controller.abort(), 150000);



  try {

    return await apiFetch("/api/questions/ai-generate", {

      method: "POST",

      body: payload,

      signal: controller.signal,

    });

  } catch (err) {

    if (err.name === "AbortError") {

      throw new Error(

        "AI terlalu lama merespons (lebih dari 150 detik). Coba lagi, atau gunakan model Ollama yang lebih ringan."

      );

    }

    throw err;

  } finally {

    clearTimeout(timeoutId);

  }

}





// Draf pembahasan dari AI untuk soal yang sedang diisi/diedit (tombol

// "Pembahasan dengan AI" di form soal). Tidak menyimpan apa pun. Keluaran

// AI-nya pendek, jadi batas waktunya lebih pendek daripada generateAIQuestion.

export async function generateAIExplanation(payload) {

  const controller = new AbortController();

  const timeoutId = setTimeout(() => controller.abort(), 130000);



  try {

    return await apiFetch("/api/questions/ai-explanation", {

      method: "POST",

      body: payload,

      signal: controller.signal,

    });

  } catch (err) {

    if (err.name === "AbortError") {

      throw new Error(

        "AI terlalu lama merespons (lebih dari 130 detik). Coba lagi, atau gunakan model Ollama yang lebih ringan."

      );

    }

    throw err;

  } finally {

    clearTimeout(timeoutId);

  }

}





// Verifikasi jawaban dengan AI (tombol TERPISAH & OPSIONAL,

// "Verifikasi Jawaban" -- bukan bagian dari "Pembahasan dengan AI").

// Beda dari generateAIExplanation: endpoint ini TIDAK memberi tahu AI

// jawaban mana yang benar, jadi hasilnya independen dari kunci yang

// sudah ditandai guru di form. Sengaja jadi tombol terpisah karena

// ini panggilan AI ekstra (waktu tunggu & biaya token tambahan) --

// guru yang menentukan kapan perlu menjalankannya.

export async function verifyAIAnswer(payload) {

  const controller = new AbortController();

  const timeoutId = setTimeout(() => controller.abort(), 130000);



  try {

    return await apiFetch("/api/questions/ai-verify-answer", {

      method: "POST",

      body: payload,

      signal: controller.signal,

    });

  } catch (err) {

    if (err.name === "AbortError") {

      throw new Error(

        "AI terlalu lama merespons (lebih dari 130 detik). Coba lagi, atau gunakan model Ollama yang lebih ringan."

      );

    }

    throw err;

  } finally {

    clearTimeout(timeoutId);

  }

}





// =====================================================

// IMPOR SOAL DARI DOKUMEN (PDF/DOCX/TXT) — 2 LANGKAH

//

// BEDA dari generateAIQuestion di atas: fitur ini TIDAK membuat

// soal baru, hanya membaca ulang soal yang SUDAH ADA di file yang

// diupload guru. Dipecah jadi 2 fungsi (bukan 1 seperti

// sebelumnya) SUPAYA kalau AI gagal/lambat di tengah dokumen

// panjang, potongan yang SUDAH selesai diproses tidak ikut hilang

// — pemanggil (QuestionManagement.jsx) memanggil

// prepareDocumentExtraction() SEKALI, lalu processDocumentChunk()

// berulang per potongan, menambahkan hasilnya ke layar satu per

// satu begitu tiap potongan selesai.

// =====================================================



// LANGKAH 1: upload file, dapat balik daftar potongan teks. Cepat

// (tidak memanggil AI), jadi timeout-nya dibuat wajar saja (2 menit

// — cukup longgar untuk dokumen besar yang perlu waktu di-parsing

// pypdf/python-docx).

export async function prepareDocumentExtraction(subjectId, file) {

  const formData = new FormData();

  formData.append("file", file);



  const controller = new AbortController();

  const timeoutId = setTimeout(() => controller.abort(), 120000);



  try {

    return await apiFetch(

      `/api/questions/ai-extract-document/prepare?subject_id=${encodeURIComponent(subjectId)}`,

      {

        method: "POST",

        body: formData,

        signal: controller.signal,

      }

    );

  } catch (err) {

    if (err.name === "AbortError") {

      throw new Error(

        "Terlalu lama membaca dokumen. Coba file yang lebih kecil."

      );

    }

    throw err;

  } finally {

    clearTimeout(timeoutId);

  }

}



// LANGKAH 2: proses SATU potongan teks (dari hasil langkah 1) lewat

// AI. Dipanggil berulang oleh pemanggil, satu per satu, BUKAN

// Promise.all — supaya progress bisa ditampilkan per potongan dan

// tidak membanjiri provider AI dengan banyak request bersamaan.

// Timeout di sini cukup untuk SATU potongan saja (jauh lebih kecil

// dari sebelumnya yang harus menampung SEMUA potongan sekaligus).

export async function processDocumentChunk(subjectId, chunkText, expectedCount, questionType = "MULTIPLE_CHOICE") {

  const controller = new AbortController();

  const timeoutId = setTimeout(() => controller.abort(), 280000);



  try {

    return await apiFetch(

      "/api/questions/ai-extract-document/process-chunk",

      {

        method: "POST",

        body: {

          subject_id: subjectId,

          chunk_text: chunkText,

          expected_count: expectedCount,

          question_type: questionType,

        },

        signal: controller.signal,

      }

    );

  } catch (err) {

    if (err.name === "AbortError") {

      throw new Error(

        "AI terlalu lama memproses potongan ini (lebih dari ~4.5 menit)."

      );

    }

    throw err;

  } finally {

    clearTimeout(timeoutId);

  }

}





// =====================================================

// MULTI-PROVIDER AI — GENERIK (Ollama, Gemini, dst)

//

// Semua fungsi di bawah ini SENGAJA tidak menyebut nama provider

// tertentu di endpoint-nya (kecuali sebagai parameter) — backend

// membaca daftar provider dari registry (backend/ai_providers.py),

// jadi kalau admin/dev menambah provider AI baru di backend, UI

// Pengaturan otomatis bisa mengaturnya lewat fungsi generik yang

// sama ini, tanpa perlu fungsi baru di sini.

//

// getAIStatus() dipakai untuk cek cepat SEBELUM membuka modal

// "Tambah Soal AI" — kalau tidak ada satupun provider yang online,

// error langsung ditampilkan saat tombol diklik, tanpa perlu isi

// form dulu.

// =====================================================



// -> { active_provider: "OLLAMA", providers: [ { provider, label,

//      requires_api_key, configured, online, model, detail,

//      masked_key }, ... ] }

export async function getAIProviders() {

  return apiFetch("/api/settings/ai-providers");

}



export async function updateActiveProvider(provider) {

  return apiFetch("/api/settings/ai-provider", {

    method: "PUT",

    body: { provider },

  });

}



// Simpan/ganti API key & model milik SATU provider (bekerja untuk

// provider mana pun, bukan cuma Gemini — cukup kirim providerKey

// yang sesuai, mis. "GEMINI", "OLLAMA", atau provider baru lainnya).

export async function updateProviderConfig(

  providerKey,

  { apiKey, model, visionModel, baseUrl } = {},

) {

  const body = {};



  // undefined -> field tidak dikirim sama sekali -> backend tidak

  // mengubah nilai lama. Ini disengaja supaya admin bisa menyimpan

  // model baru tanpa mengetik ulang API key, dan sebaliknya.

  if (apiKey !== undefined) {

    body.api_key = apiKey;

  }



  if (model !== undefined) {

    body.model = model;

  }



  // Model KHUSUS untuk fitur "Impor Soal dari Gambar" -- lihat

  // catatan di ai_vision.py. Cuma relevan untuk Ollama saat ini.

  if (visionModel !== undefined) {

    body.vision_model = visionModel;

  }



  // baseUrl: "" dikirim eksplisit -> backend reset ke alamat default

  // (mesin sendiri). undefined -> tidak dikirim -> tidak diubah.

  if (baseUrl !== undefined) {

    body.base_url = baseUrl;

  }



  return apiFetch(`/api/settings/providers/${providerKey}/config`, {

    method: "PUT",

    body,

  });

}



export async function clearProviderConfig(providerKey) {

  return apiFetch(`/api/settings/providers/${providerKey}/config`, {

    method: "DELETE",

  });

}



// Cek cepat status provider AI yang SEDANG AKTIF. Dipanggil

// frontend sebelum membuka modal generate soal AI.

export async function getAIStatus() {

  return apiFetch("/api/settings/ai-status");

}

export async function getUnifiedAIConfig() {
  return apiFetch("/api/settings/ai-config");
}

export async function updateUnifiedAIConfig({
  preset,
  baseUrl,
  model,
  visionModel = "",
  apiKey = null,
  clearApiKey = false,
}) {
  return apiFetch("/api/settings/ai-config", {
    method: "PUT",
    body: {
      preset,
      base_url: baseUrl,
      model,
      vision_model: visionModel,
      api_key: apiKey,
      clear_api_key: clearApiKey,
    },
  });
}





// =====================================================

// TRYOUT

// =====================================================



export async function getTryouts() {

  return apiFetch("/api/tryouts");

}



export async function getTryout(tryoutId) {

  return apiFetch(`/api/tryouts/${tryoutId}`);

}



export async function getTryoutReview(tryoutId) {

  return apiFetch(`/api/tryouts/${tryoutId}/review`);

}



// Bank soal untuk form Tambah/Edit Tryout — dipaginasi & dicari di server.

//

// options:

//   difficulty : "" | "EASY" | "MEDIUM" | "HARD"

//   scope      : "all" (semua soal) | "mine" (hanya soal buatan sendiri)

//   search     : teks yang dicari di isi soal, atau ID soal ("1048" / "#1048")

//   page, pageSize

//

// Response: { items, total, page, page_size, total_pages, difficulty_counts }

// Item TIDAK membawa opsi jawaban — ambil lewat getQuestion(id) kalau perlu.

export async function getAvailableQuestions(subjectId, options = {}) {

  const {

    difficulty = "",

    fase = "",

    kelas = "",

    materi = "",

    scope = "all",

    search = "",

    page = 1,

    pageSize = 25,

  } = options;



  const params = new URLSearchParams({

    subject_id: String(subjectId),

    scope,

    page: String(page),

    page_size: String(pageSize),

  });



  if (difficulty) {

    params.set("difficulty", difficulty);

  }

  if (fase) {
    params.set("fase", fase);
  }

  if (kelas) {
    params.set("kelas", kelas);
  }

  if (materi && materi.trim()) {
    params.set("materi", materi.trim());
  }



  if (search && search.trim()) {

    params.set("search", search.trim());

  }



  return apiFetch(`/api/tryouts/available/questions?${params.toString()}`);

}



// Ambil soal acak dari bank soal per tingkat kesulitan.

// Soal yang ID-nya ada di excludeIds tidak ikut diambil.

export async function getRandomAvailableQuestions({
  subjectId,
  scope = "all",
  search = "",
  kelas = "",
  materi = "",
  difficulty = "",
  difficultyPreset = "",
  excludeIds = [],
  pg = 0,
  pgk = 0,
  bs = 0,
}) {
  return apiFetch("/api/tryouts/available/questions/random", {
    method: "POST",
    body: {
      subject_id: Number(subjectId),
      scope,
      search: search && search.trim() ? search.trim() : null,
      kelas: kelas || null,
      materi: materi && materi.trim() ? materi.trim() : null,
      difficulty: difficulty || null,
      difficulty_preset: difficultyPreset || null,
      exclude_ids: excludeIds,
      pg: Number(pg) || 0,
      pgk: Number(pgk) || 0,
      bs: Number(bs) || 0,
    },
  });
}



export async function createTryout(tryoutData) {

  return apiFetch("/api/tryouts", {

    method: "POST",

    body: tryoutData,

  });

}



export async function updateTryout(tryoutId, tryoutData) {

  return apiFetch(`/api/tryouts/${tryoutId}`, {

    method: "PUT",

    body: tryoutData,

  });

}



export async function deleteTryout(tryoutId) {

  return apiFetch(`/api/tryouts/${tryoutId}`, {

    method: "DELETE",

  });

}



export async function getItemAnalysis(tryoutId) {

  return apiFetch(`/api/tryouts/${tryoutId}/item-analysis`);

}





// =========================================================

// DATA SISWA (t_student) — ADMIN

// =========================================================



export async function getStudentProfiles() {

  return apiFetch("/api/students");

}



export async function getAvailableStudentUsers() {

  return apiFetch("/api/students/available-users");

}



export async function createStudentProfile(studentData) {

  return apiFetch("/api/students", {

    method: "POST",

    body: studentData,

  });

}



export async function updateStudentProfile(studentId, studentData) {

  return apiFetch(`/api/students/${studentId}`, {

    method: "PUT",

    body: studentData,

  });

}



export async function deleteStudentProfile(studentId) {

  return apiFetch(`/api/students/${studentId}`, {

    method: "DELETE",

  });

}





// =========================================================

// DATA GURU (t_teacher) — ADMIN

// =========================================================



export async function getTeacherProfiles() {

  return apiFetch("/api/teachers");

}



export async function getAvailableTeacherUsers() {

  return apiFetch("/api/teachers/available-users");

}



export async function createTeacherProfile(teacherData) {

  return apiFetch("/api/teachers", {

    method: "POST",

    body: teacherData,

  });

}



export async function updateTeacherProfile(teacherId, teacherData) {

  return apiFetch(`/api/teachers/${teacherId}`, {

    method: "PUT",

    body: teacherData,

  });

}



export async function deleteTeacherProfile(teacherId) {

  return apiFetch(`/api/teachers/${teacherId}`, {

    method: "DELETE",

  });

}





// =========================================================

// STUDENT - TRYOUT

// =========================================================



export async function getStudentTryouts() {

  return apiFetch("/api/student/tryouts");

}





// =========================================================

// STUDENT - DETAIL TRYOUT

// =========================================================



export async function getStudentTryout(tryoutId) {

  return apiFetch(`/api/student/tryouts/${tryoutId}`);

}





// =========================================================

// STUDENT - START TRYOUT

// =========================================================



export async function startStudentTryout(tryoutId, accessCode = null) {
  const options = { method: "POST" };
  if (accessCode != null && String(accessCode).trim() !== "") {
    options.body = { access_code: String(accessCode).trim() };
  }
  return apiFetch(`/api/student/tryouts/${tryoutId}/start`, options);
}





// =========================================================

// TEACHER - NILAI (REKAP SKOR TRYOUT SAYA)

// =========================================================



export async function getTeacherScores(tryoutId) {

  const query = tryoutId ? `?tryout_id=${tryoutId}` : "";

  return apiFetch(`/api/teacher/scores${query}`);

}





// =========================================================

// TEACHER - LAPORAN (ANALITIK PER TRYOUT)

// =========================================================



export async function getTeacherReport(tryoutId) {

  return apiFetch(`/api/teacher/reports/${tryoutId}`);

}





// =========================================================

// ADMIN - NILAI (REKAP SKOR SELURUH TRYOUT)

// =========================================================



export async function getAdminScores({ tryoutId, subjectId, teacherId } = {}) {

  const params = new URLSearchParams();



  if (tryoutId) params.set("tryout_id", tryoutId);

  if (subjectId) params.set("subject_id", subjectId);

  if (teacherId) params.set("teacher_id", teacherId);



  const query = params.toString() ? `?${params.toString()}` : "";



  return apiFetch(`/api/teacher/scores${query}`);

}



export async function getScoreCreators() {

  return apiFetch("/api/teacher/creators");

}



// Hapus satu attempt/nilai (khusus Admin) -- lihat routers/attempts.py.

export async function deleteAttempt(attemptId) {

  return apiFetch(`/api/attempts/${attemptId}`, {

    method: "DELETE",

  });

}





// =========================================================

// ADMIN - LAPORAN (ANALITIK SISTEM)

// =========================================================



export async function getAdminReportOverview(filters = {}) {
  const params = new URLSearchParams();
  if (filters.startDate) {
    params.set("start_date", filters.startDate);
  }
  if (filters.endDate) {
    params.set("end_date", filters.endDate);
  }
  if (filters.subjectId) {
    params.set("subject_id", filters.subjectId);
  }
  if (filters.kelas) {
    params.set("kelas", filters.kelas);
  }
  const query = params.toString();
  return apiFetch(
    query
      ? `/api/admin/reports/overview?${query}`
      : "/api/admin/reports/overview"
  );
}





// =========================================================

// STUDENT - TRYOUT SAYA (ATTEMPT YANG SEDANG BERJALAN)

// =========================================================



export async function getOngoingAttempts() {

  return apiFetch("/api/student/attempts/ongoing");

}





// =========================================================

// STUDENT - PROFIL SAYA

// =========================================================



export async function getMyProfile() {

  return apiFetch("/api/student/profile");

}



export async function updateMyProfile(profileData) {

  return apiFetch("/api/student/profile", {

    method: "PUT",

    body: profileData,

  });

}





// =========================================================

// TEACHER - PROFIL SAYA

// =========================================================



export async function getMyTeacherProfile() {

  return apiFetch("/api/teacher/profile");

}



export async function updateMyTeacherProfile(profileData) {

  return apiFetch("/api/teacher/profile", {

    method: "PUT",

    body: profileData,

  });

}





// =========================================================

// STUDENT - RIWAYAT / HASIL TRYOUT

// =========================================================



export async function getAttemptHistory() {

  return apiFetch("/api/student/attempts/history");

}



export async function getStudentWeaknessAnalysis() {

  return apiFetch("/api/student/weakness-analysis");

}



export async function getStudentTopicWeaknessAnalysis() {
  return apiFetch("/api/student/topic-weakness-analysis");
}

export async function getAttemptResultDetail(attemptId) {

  return apiFetch(`/api/student/attempts/${attemptId}/result`);

}





// =========================================================

// STUDENT - GET ATTEMPT

// =========================================================



export async function getStudentAttempt(attemptId) {

  return apiFetch(`/api/student/attempts/${attemptId}`);

}





// =========================================================

// STUDENT - SAVE ANSWER

// =========================================================



export async function saveStudentAnswer(

  attemptId,

  questionId,

  selectedOption

) {

  return apiFetch(`/api/student/attempts/${attemptId}/answers`, {

    method: "POST",

    body: {

      question_id: questionId,

      selected_option: selectedOption,

    },

  });

}





// =========================================================

// STUDENT - SUBMIT TRYOUT

// =========================================================



export async function submitStudentAttempt(attemptId, payload = {}) {

  return apiFetch(`/api/student/attempts/${attemptId}/submit`, {

    method: "POST",
    body: payload,

  });

}





// =========================================================

// SYSTEM STATUS — dipakai kartu "Informasi Sistem" di

// Dashboard (API, Database, Auth, AI/Ollama).

// =========================================================



export async function getSystemStatus() {

  return apiFetch("/api/system/status");

}





// =========================================================

// RINGKASAN DASHBOARD (per role) — dipakai Dashboard.jsx

// sebagai pengganti banyak request full-list yang dulu dipakai

// cuma untuk menghitung total di JavaScript.

// =========================================================



export async function getAdminDashboardSummary() {

  return apiFetch("/api/admin/dashboard-summary");

}



// Angka "live" dashboard admin (Sedang Mengerjakan, Selesai Hari Ini).

// Ringan & dipanggil berkala (polling) oleh Dashboard.jsx -- sengaja

// dipisah dari getAdminDashboardSummary supaya ringkasan yang lebih

// berat tidak ikut diambil ulang tiap beberapa detik.

export async function getAdminLiveSummary() {

  return apiFetch("/api/admin/live-summary");

}



export async function getTeacherDashboardSummary() {

  return apiFetch("/api/teacher/dashboard-summary");

}



export async function getStudentDashboardSummary() {

  return apiFetch("/api/student/dashboard-summary");

}





// =========================================================

// PENGATURAN > JARINGAN — IP untuk akses dari laptop lain

// lewat WiFi/LAN yang sama.

// =========================================================



export async function getNetworkInfo() {

  return apiFetch("/api/system/network-info");

}





// =========================================================

// PENGATURAN > KEAMANAN — SECRET_KEY (JWT)

//

// SECRET_KEY dipakai untuk menandatangani token login SEMUA

// user. Menyimpan/merotasinya membuat SEMUA sesi login yang

// sedang aktif (termasuk admin yang melakukan aksi ini) langsung

// tidak valid — halaman AdminSettings.jsx bertanggung jawab

// logout otomatis begitu menerima force_logout: true di response.

// =========================================================



export async function getSecretKeyStatus() {

  return apiFetch("/api/settings/secret-key");

}



export async function updateSecretKey(newSecretKey) {

  return apiFetch("/api/settings/secret-key", {

    method: "PUT",

    body: { new_secret_key: newSecretKey },

  });

}



export async function rotateSecretKey() {

  return apiFetch("/api/settings/secret-key/rotate", {

    method: "POST",

  });

}


export async function getPostgresBackupStatus() {
  return apiFetch("/api/settings/postgres-backups/status");
}

export async function getPostgresBackups() {
  return apiFetch("/api/settings/postgres-backups");
}

export async function getPostgresBackupSettings() {
  return apiFetch("/api/settings/postgres-backups/config");
}

export async function updatePostgresBackupSettings(settings) {
  return apiFetch("/api/settings/postgres-backups/config", {
    method: "PUT",
    body: settings,
  });
}

async function downloadPostgresBackup(path, method = "GET", fallbackFilename = "tka-backup.dump") {
  const token = localStorage.getItem("access_token");
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });

  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    const message = extractErrorMessage(data) || "Gagal mengunduh backup PostgreSQL";
    if (response.status === 401) {
      localStorage.removeItem("access_token");
      window.dispatchEvent(
        new CustomEvent("auth:unauthorized", { detail: { message } })
      );
    }
    throw new Error(message);
  }

  const blob = await response.blob();
  const disposition = response.headers.get("content-disposition") || "";
  const encodedFilename = disposition.match(/filename\*=UTF-8''([^;]+)/i)?.[1];
  const plainFilename = disposition.match(/filename="?([^";]+)"?/i)?.[1];
  const filename = encodedFilename
    ? decodeURIComponent(encodedFilename)
    : (plainFilename || fallbackFilename);
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

export async function createPostgresBackup() {
  const backup = await apiFetch("/api/settings/postgres-backups", {
    method: "POST",
  });
  await downloadExistingPostgresBackup(backup.filename);
  return backup;
}

export async function downloadExistingPostgresBackup(filename) {
  return downloadPostgresBackup(
    `/api/settings/postgres-backups/${encodeURIComponent(filename)}`,
    "GET",
    filename
  );
}

export async function deletePostgresBackup(filename) {
  return apiFetch(
    `/api/settings/postgres-backups/${encodeURIComponent(filename)}`,
    { method: "DELETE" }
  );
}

export async function restorePostgresBackup(file) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("confirm", "true");
  return apiFetch("/api/settings/postgres-backups/restore", {
    method: "POST",
    body: formData,
  });
}

// ==========================================
// NOTIFIKASI
// ==========================================


export async function getNotifications() {

  return await apiFetch("/api/notifications");

}



export async function markNotificationRead(notificationId) {

  return await apiFetch(`/api/notifications/${notificationId}/read`, {

    method: "POST",

  });

}



export async function markAllNotificationsRead() {

  return await apiFetch("/api/notifications/read-all", {

    method: "POST",

  });

}



// ==========================================

// LEADERBOARD

// ==========================================



export async function getTryoutLeaderboard(tryoutId) {

  return await apiFetch(`/api/tryouts/${tryoutId}/leaderboard`);

}

export async function getTryoutLiveMonitor(tryoutId) {
  return apiFetch(`/api/tryouts/${tryoutId}/live-monitor`);
}

export async function getStudentBookmarks() {
  return apiFetch("/api/student/bookmarks");
}

export async function toggleStudentBookmark(questionId) {
  return apiFetch(`/api/student/bookmarks/${questionId}`, {
    method: "POST",
  });
}

export async function getReviewPracticeSummary() {
  return apiFetch("/api/student/review-practice/summary");
}

export async function getReviewPracticeQuestions(mode = "wrong", subjectId = null, limit = 20) {
  const params = new URLSearchParams({ mode, limit: String(limit) });
  if (subjectId) params.set("subject_id", String(subjectId));
  return apiFetch(`/api/student/review-practice/questions?${params.toString()}`);
}

export async function checkReviewPracticeAnswer(questionId, selectedOption) {
  return apiFetch("/api/student/review-practice/check", {
    method: "POST",
    body: {
      question_id: questionId,
      selected_option: selectedOption,
    },
  });
}

export async function getAdminAuditLogs({ page = 1, limit = 20, action = "", search = "" } = {}) {
  const params = new URLSearchParams({ page: String(page), limit: String(limit) });
  if (action) params.set("action", action);
  if (search) params.set("search", search);
  return apiFetch(`/api/admin/audit-logs?${params.toString()}`);
}



export async function getDuplicates() { return await apiFetch('/api/questions/find-duplicates'); }

export async function bulkDeleteQuestions(question_ids) { return await apiFetch('/api/questions/bulk-delete', { method: 'POST', body: { question_ids } }); }


export async function getPractices() {
  return apiFetch("/api/practices");
}

export async function getPracticeReview(practiceId) {
  return apiFetch(`/api/practices/${practiceId}/review`);
}

export async function getPracticeAttemptHistory(practiceId, { offset = 0, limit = 50 } = {}) {
  const query = new URLSearchParams({ offset: String(offset), limit: String(limit) });
  return apiFetch(`/api/practices/${practiceId}/attempts?${query}`);
}

export async function getPracticeQuestionOptions(params) {
  const query = new URLSearchParams({
    subject_id: params.subjectId,
    page: params.page,
    limit: params.limit,
  });
  if (params.search) query.set("search", params.search);
  return apiFetch(`/api/practices/question-bank?${query}`);
}

export async function createPractice(data) {
  return apiFetch("/api/practices", { method: "POST", body: data });
}

export async function updatePractice(practiceId, data) {
  return apiFetch(`/api/practices/${practiceId}`, { method: "PUT", body: data });
}

export async function archivePractice(practiceId) {
  return apiFetch(`/api/practices/${practiceId}/archive`, { method: "POST" });
}

export async function deletePractice(practiceId) {
  return apiFetch(`/api/practices/${practiceId}`, { method: "DELETE" });
}

export async function getStudentPractices() {
  return apiFetch("/api/student/practices");
}

export async function startPracticeAttempt(practiceId) {
  return apiFetch(`/api/student/practices/${practiceId}/attempts`, {
    method: "POST",
  });
}

export async function getPracticeAttempt(attemptId) {
  return apiFetch(`/api/student/practice-attempts/${attemptId}`);
}

export async function answerPracticeQuestion(attemptId, data) {
  return apiFetch(`/api/student/practice-attempts/${attemptId}/answers`, {
    method: "POST",
    body: data,
  });
}

export async function savePracticeAnswerDraft(attemptId, data) {
  return apiFetch(`/api/student/practice-attempts/${attemptId}/answers/draft`, {
    method: "POST",
    body: data,
  });
}

export async function finishPracticeAttempt(attemptId) {
  return apiFetch(`/api/student/practice-attempts/${attemptId}/finish`, {
    method: "POST",
  });
}

// =========================================================
// DATABASE SCHEMA VERSION & UPDATE (Admin)
// =========================================================

export async function getDbSchemaStatus() {
  return apiFetch("/api/settings/db-schema");
}

export async function updateDbSchema() {
  return apiFetch("/api/settings/db-schema/update", {
    method: "POST",
  });
}

// =========================================================
// AUTO-TAG METADATA KURIKULUM SOAL (AI)
// =========================================================

export async function autoTagQuestion(questionId) {
  return apiFetch(`/api/questions/${questionId}/auto-tag`, {
    method: "POST",
  });
}

export async function autoTagQuestionsBatch({ limit = 15, onlyMine = false, subjectId = null } = {}) {
  return apiFetch("/api/questions/auto-tag-batch", {
    method: "POST",
    body: {
      limit,
      only_mine: onlyMine,
      subject_id: subjectId ? Number(subjectId) : null,
    },
  });
}

export async function getDifficultyCalibrationSuggestions({
  minAnswers = 20,
  subjectId = null,
} = {}) {
  const params = new URLSearchParams();
  params.set("min_answers", String(minAnswers));
  if (subjectId) {
    params.set("subject_id", String(subjectId));
  }
  return apiFetch(`/api/questions/difficulty-calibration?${params.toString()}`);
}

export async function applyDifficultyCalibration(items) {
  return apiFetch("/api/questions/difficulty-calibration/apply", {
    method: "POST",
    body: { items },
  });
}

export async function reclassifyDifficultyBatch({
  limit = 15,
  afterId = 0,
  subjectId = null,
  currentDifficulty = null,
  skipCalibratedMinAnswers = 20,
} = {}) {
  return apiFetch("/api/questions/reclassify-difficulty-batch", {
    method: "POST",
    body: {
      limit,
      after_id: afterId,
      subject_id: subjectId ? Number(subjectId) : null,
      current_difficulty: currentDifficulty || null,
      skip_calibrated_min_answers: skipCalibratedMinAnswers,
    },
  });
}

export async function getQuestionCoverageSummary({
  subjectId,
  onlyMine = false,
} = {}) {
  const params = new URLSearchParams({
    subject_id: String(subjectId),
  });
  if (onlyMine) {
    params.set("only_mine", "true");
  }
  return apiFetch(`/api/questions/coverage-summary?${params.toString()}`);
}

// =====================================================
// TAHAP 4: ORGANISASI, PENGAJUAN, GABUNG, UNDANGAN, ANGGOTA
// =====================================================

export async function getOrganizations() {
  return apiFetch("/api/organizations");
}

export async function createOrganization(data) {
  return apiFetch("/api/organizations", { method: "POST", body: data });
}

export async function updateOrganization(orgId, data) {
  return apiFetch(`/api/organizations/${orgId}`, { method: "PATCH", body: data });
}

export async function rotateOrganizationCode(orgId) {
  return apiFetch(`/api/organizations/${orgId}/rotate-code`, { method: "POST" });
}

export async function getMyOrganization() {
  return apiFetch("/api/organizations/mine");
}

export async function updateMyOrganization(data) {
  return apiFetch("/api/organizations/mine", { method: "PATCH", body: data });
}

export async function rotateMyOrganizationCode() {
  return apiFetch("/api/organizations/mine/rotate-code", { method: "POST" });
}

export async function submitOrgApplication(data) {
  return apiFetch("/api/org-applications", { method: "POST", body: data });
}

export async function getMyOrgApplications() {
  return apiFetch("/api/org-applications/mine");
}

export async function cancelOrgApplication(appId) {
  return apiFetch(`/api/org-applications/${appId}/cancel`, { method: "POST" });
}

export async function getModerationOrgApplications(status = "PENDING") {
  const params = new URLSearchParams({ status });
  return apiFetch(`/api/moderation/org-applications?${params.toString()}`);
}

export async function approveOrgApplication(appId) {
  return apiFetch(`/api/moderation/org-applications/${appId}/approve`, { method: "POST" });
}

export async function rejectOrgApplication(appId, reason) {
  return apiFetch(`/api/moderation/org-applications/${appId}/reject`, {
    method: "POST",
    body: { reason },
  });
}

export async function joinOrganizationByCode(joinCode, note = null) {
  return apiFetch("/api/student/join-organization", {
    method: "POST",
    body: { join_code: joinCode, note },
  });
}

export async function leaveOrganization() {
  return apiFetch("/api/student/leave-organization", { method: "POST" });
}

export async function getOrgJoinRequests(status = "PENDING") {
  const params = new URLSearchParams({ status });
  return apiFetch(`/api/org/join-requests?${params.toString()}`);
}

export async function approveJoinRequest(reqId) {
  return apiFetch(`/api/org/join-requests/${reqId}/approve`, { method: "POST" });
}

export async function rejectJoinRequest(reqId) {
  return apiFetch(`/api/org/join-requests/${reqId}/reject`, { method: "POST" });
}

export async function getOrgInvites() {
  return apiFetch("/api/org/invites");
}

export async function createOrgInvite(data) {
  return apiFetch("/api/org/invites", { method: "POST", body: data });
}

export async function revokeOrgInvite(inviteId) {
  return apiFetch(`/api/org/invites/${inviteId}`, { method: "DELETE" });
}

export async function acceptOrgInvite(token) {
  return apiFetch("/api/invites/accept", { method: "POST", body: { token } });
}

export async function getOrgMembers() {
  return apiFetch("/api/org/members");
}

export async function updateOrgMember(memberId, data) {
  return apiFetch(`/api/org/members/${memberId}`, { method: "PATCH", body: data });
}

export async function resetOrgMemberPassword(memberId, newPassword) {
  return apiFetch(`/api/org/members/${memberId}/reset-password`, {
    method: "POST",
    body: { new_password: newPassword },
  });
}

// =====================================================
// TAHAP 5: KELAS & PENUGASAN TRYOUT
// =====================================================

export async function getClasses() {
  return apiFetch("/api/classes");
}

export async function createClass(data) {
  return apiFetch("/api/classes", { method: "POST", body: data });
}

export async function updateClass(classId, data) {
  return apiFetch(`/api/classes/${classId}`, { method: "PATCH", body: data });
}

export async function deleteClass(classId) {
  return apiFetch(`/api/classes/${classId}`, { method: "DELETE" });
}

export async function getClassMembers(classId) {
  return apiFetch(`/api/classes/${classId}/members`);
}

export async function addClassMembers(classId, userIds) {
  return apiFetch(`/api/classes/${classId}/members`, {
    method: "POST",
    body: { user_ids: userIds },
  });
}

export async function removeClassMember(classId, userId) {
  return apiFetch(`/api/classes/${classId}/members/${userId}`, {
    method: "DELETE",
  });
}

export async function assignClassTeachers(classId, userIds) {
  return apiFetch(`/api/classes/${classId}/teachers`, {
    method: "POST",
    body: { user_ids: userIds },
  });
}

export async function removeClassTeacher(classId, userId) {
  return apiFetch(`/api/classes/${classId}/teachers/${userId}`, {
    method: "DELETE",
  });
}

export async function getTryoutAssignments(tryoutId) {
  return apiFetch(`/api/tryouts/${tryoutId}/assignments`);
}

export async function assignTryoutToClass(tryoutId, data) {
  return apiFetch(`/api/tryouts/${tryoutId}/assign`, {
    method: "POST",
    body: data,
  });
}

export async function deleteTryoutAssignment(tryoutId, assignmentId) {
  return apiFetch(`/api/tryouts/${tryoutId}/assignments/${assignmentId}`, {
    method: "DELETE",
  });
}

export async function getClassReport(classId) {
  return apiFetch(`/api/classes/${classId}/report`);
}

// =====================================================
// TAHAP 6: BERBAGI KONTEN PUBLIC, MODERASI, CLONE, KATALOG
// =====================================================

export async function getPublicCatalog({
  contentType = "all",
  subjectId = null,
  search = "",
} = {}) {
  const params = new URLSearchParams({ content_type: contentType });
  if (subjectId) params.set("subject_id", String(subjectId));
  if (search && search.trim()) params.set("search", search.trim());
  return apiFetch(`/api/catalog?${params.toString()}`, { auth: false });
}

export async function submitContentPublic(contentType, contentId, note = null) {
  return apiFetch(`/api/content/${contentType}/${contentId}/submit-public`, {
    method: "POST",
    body: { note },
  });
}

export async function getClonedCatalogSources() {
  return apiFetch("/api/catalog/cloned-sources");
}

export async function previewPublicCatalogItem(contentType, contentId) {
  return apiFetch(`/api/catalog/${contentType}/${contentId}/preview`);
}

export async function clonePublicContent(contentType, contentId, payload = null) {
  const options = { method: "POST" };
  if (payload) {
    options.body = payload;
  }
  return apiFetch(`/api/content/${contentType}/${contentId}/clone`, options);
}

export async function getPublicModerationRequests(status = "PENDING") {
  const params = new URLSearchParams({ status });
  return apiFetch(`/api/moderation/public-requests?${params.toString()}`);
}

export async function approvePublicRequest(reqId) {
  return apiFetch(`/api/moderation/public-requests/${reqId}/approve`, {
    method: "POST",
  });
}

export async function rejectPublicRequest(reqId, reason) {
  return apiFetch(`/api/moderation/public-requests/${reqId}/reject`, {
    method: "POST",
    body: { reason },
  });
}
