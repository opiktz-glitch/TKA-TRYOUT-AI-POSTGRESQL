import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

import { createQuestion, uploadQuestionImage } from "../services/api";
import { extractQuestionsFromImage, PER_IMAGE_ERROR_STATUSES } from "../services/imageImportApi";
import { OPTION_CODES } from "../data/questionConstants";
import OptionsEditor from "./OptionsEditor";
import ImageCropDialog from "./ImageCropDialog";
import { blobToFile, cropToBlob } from "../services/imageCrop";

// ======================================================
// IMPORT SOAL DARI GAMBAR (PNG / JPG / WebP / screenshot)
//
// BERDIRI SENDIRI -- terpisah dari ImportDocumentModal. Alurnya
// mirip (upload -> proses -> review -> simpan), tapi kodenya
// sengaja tidak dicampur supaya fitur ini bisa dibuang/dimatikan
// tanpa menyentuh impor dokumen. Yang dipakai bersama hanya
// komponen kecil: OptionsEditor, OPTION_CODES, createQuestion.
//
// Tahap 1: gambar -> TEKS soal & opsi.
// Tahap 2: gambar/diagram DI DALAM soal. AI menandai kotaknya
// (image_box), browser memotongnya dari file asli, guru bisa
// mengoreksi lewat ImageCropDialog, lalu potongan diunggah lewat
// endpoint lampiran soal yang SUDAH ADA (uploadQuestionImage) begitu
// soalnya tersimpan. Kalau unggah gambar gagal, soalnya TETAP
// tersimpan dan unggah gambarnya bisa diulang (tanpa membuat soal ganda).
//
// Props:
//   subjects   -> daftar mata pelajaran (hanya yang aktif ditampilkan)
//   onClose    -> dipanggil saat modal boleh ditutup
//   onImported -> onImported(jumlah) setelah ada soal yang tersimpan
// ======================================================

const MAX_IMAGES = 10;
const MAX_FILE_BYTES = 8 * 1024 * 1024; // sama dengan batas di backend
const ALLOWED_TYPES = ["image/png", "image/jpeg", "image/webp", "application/pdf"];

// Pesan yang berganti-ganti tiap beberapa detik SEKEDAR untuk memberi
// kesan "masih berjalan" selama menunggu SATU gambar dibaca AI --
// sama seperti IMPORT_PROCESSING_MESSAGES di ImportDocumentModal,
// tapi kata-katanya disesuaikan untuk gambar. Tidak mencerminkan
// tahapan sungguhan di backend (responsnya baru datang sekali jadi,
// bukan streaming).
const IMAGE_PROCESSING_MESSAGES = [
  "Membaca gambar dengan AI...",
  "Mengenali soal & pilihan jawaban...",
  "Menandai gambar/diagram di dalam soal...",
  "Hampir selesai untuk gambar ini...",
];

// Batas atas & "kecepatan" progres semu untuk SATU gambar yang
// sedang diproses -- sama persis konsepnya dengan
// CHUNK_SUB_PROGRESS_CAP/TAU di ImportDocumentModal. MURNI kosmetik,
// supaya progress bar & angka %-nya ikut bergerak maju terus
// (melambat, tapi TIDAK PERNAH mundur) selagi menunggu gambar itu
// kelar, alih-alih diam di posisi gambar sebelumnya.
const IMAGE_SUB_PROGRESS_CAP = 0.92;
const IMAGE_SUB_PROGRESS_TAU_SECONDS = 8;

function computeImageSubProgress(imageElapsedSeconds) {
  return IMAGE_SUB_PROGRESS_CAP * (1 - Math.exp(-imageElapsedSeconds / IMAGE_SUB_PROGRESS_TAU_SECONDS));
}

function formatImportElapsed(totalSeconds) {
  if (totalSeconds < 60) {
    return `${totalSeconds} detik`;
  }

  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;

  return `${minutes} menit ${seconds} detik`;
}

function formatSize(bytes) {
  if (bytes >= 1024 * 1024) {
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

function ImportImageModal({ subjects, onClose, onImported }) {
  // "upload" -> pilih mapel & gambar
  // "processing" -> gambar dibaca AI satu per satu
  // "review" -> draft soal, diperiksa/diedit sebelum disimpan
  const [step, setStep] = useState("upload");

  const [subjectId, setSubjectId] = useState("");
  const [questionType, setQuestionType] = useState("MULTIPLE_CHOICE");

  // { id, file, previewUrl, status: "pending"|"processing"|"done"|
  //   "error"|"cancelled", count, message }
  const [images, setImages] = useState([]);

  const [error, setError] = useState("");

  const [items, setItems] = useState([]);

  const [saving, setSaving] = useState(false);

  const [dragOver, setDragOver] = useState(false);

  // key soal yang potongan gambarnya sedang diatur di ImageCropDialog
  const [cropKey, setCropKey] = useState(null);

  // MURNI kosmetik (lihat IMAGE_PROCESSING_MESSAGES di atas): waktu
  // berjalan (detik) & pesan yang berputar selama step === "processing",
  // supaya guru punya tanda visual jelas bahwa proses masih berjalan,
  // bukan macet -- sama seperti di ImportDocumentModal.
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [messageIndex, setMessageIndex] = useState(0);

  // Detik berjalan KHUSUS untuk gambar yang sedang diproses saat ini --
  // beda dari elapsedSeconds (total sejak proses mulai). Dipakai
  // computeImageSubProgress() supaya progres semu dalam satu gambar
  // mulai dari 0 lagi tiap kali gambar berganti.
  const [imageElapsedSeconds, setImageElapsedSeconds] = useState(0);

  const cancelRef = useRef(false);

  // AbortController milik request yang SEDANG jalan, supaya tombol
  // "Batalkan" menghentikan request itu juga, bukan cuma menunggu
  // gambar yang sedang dibaca selesai (bisa puluhan detik).
  const abortRef = useRef(null);

  const nextImageIdRef = useRef(0);
  const nextItemKeyRef = useRef(0);
  const pasteCounterRef = useRef(0);

  const mountedRef = useRef(true);

  // key soal yang sudah dihapus guru -- supaya pemotongan gambar yang
  // masih berjalan di belakang layar tidak membuat preview "yatim".
  const removedKeysRef = useRef(new Set());

  const fileInputRef = useRef(null);

  // Salinan terbaru `images` untuk cleanup saat unmount, dan untuk
  // handler paste (yang didaftarkan sekali, jadi closure-nya basi).
  const imagesRef = useRef(images);
  imagesRef.current = images;

  const itemsRef = useRef(items);
  itemsRef.current = items;

  const addFilesRef = useRef(null);

  // Dipakai timer di bawah (untuk reset per-gambar) maupun layar
  // "processing" & "review" nanti -- dihitung di sini (bukan di
  // bagian TAMPILAN paling bawah) supaya bisa dipakai sebagai
  // dependency useEffect sebelum dideklarasikan lagi di bawah.
  const finishedImages = images.filter((image) =>
    ["done", "error", "cancelled"].includes(image.status),
  ).length;

  useEffect(() => {
    if (step !== "processing") {
      return undefined;
    }

    const timer = setInterval(() => {
      setElapsedSeconds((seconds) => seconds + 1);
      setImageElapsedSeconds((seconds) => seconds + 1);
    }, 1000);

    return () => clearInterval(timer);
  }, [step]);

  useEffect(() => {
    if (step !== "processing") {
      return undefined;
    }

    const timer = setInterval(() => {
      setMessageIndex((index) => (index + 1) % IMAGE_PROCESSING_MESSAGES.length);
    }, 2400);

    return () => clearInterval(timer);
  }, [step]);

  // Setiap kali gambar BERGANTI (finishedImages berubah), mulai lagi
  // dari pesan pertama -- supaya pesan "Hampir selesai..." dari gambar
  // sebelumnya tidak nyangkut ke awal gambar berikutnya.
  useEffect(() => {
    setTimeout(() => {
      setMessageIndex(0);
      setImageElapsedSeconds(0);
    }, 0);
  }, [finishedImages]);

  const pendingCount = items.filter((item) => item.selected && item.saveStatus !== "saved").length;

  // Soal sudah tersimpan tapi gambarnya belum berhasil terunggah.
  const imageFailCount = items.filter((item) => item.imageStatus === "error").length;

  // Bebaskan URL preview (thumbnail sumber + potongan gambar soal)
  // saat modal ditutup.
  useEffect(() => {
    mountedRef.current = true;

    return () => {
      mountedRef.current = false;

      imagesRef.current.forEach((image) => URL.revokeObjectURL(image.previewUrl));

      itemsRef.current.forEach((item) => {
        if (item.image?.previewUrl) {
          URL.revokeObjectURL(item.image.previewUrl);
        }
      });
    };
  }, []);

  // ======================================================
  // TAMBAH GAMBAR: pilih file, seret-lepas, atau tempel (Ctrl+V)
  // ======================================================

  async function addFiles(fileList) {
    const incoming = Array.from(fileList || []);

    if (incoming.length === 0) {
      return;
    }

    const problems = [];
    const processedFiles = [];
    let slots = MAX_IMAGES - imagesRef.current.length;

    for (const file of incoming) {
      if (slots <= 0) {
        problems.push(`"${file.name}" ditolak karena melebihi batas sisa ${slots} slot`);
        continue; // or break
      }

      if (file.type === "application/pdf") {
        try {
          // Dynamic import untuk menghemat bundle size saat tidak memproses PDF
          const pdfjsLib = await import("pdfjs-dist");
          // Gunakan worker dari minified build
          const pdfjsWorker = await import("pdfjs-dist/build/pdf.worker.mjs?url");
          pdfjsLib.GlobalWorkerOptions.workerSrc = pdfjsWorker.default;

          const arrayBuffer = await file.arrayBuffer();
          const loadingTask = pdfjsLib.getDocument({ data: arrayBuffer });
          const pdf = await loadingTask.promise;

          let numPagesToProcess = pdf.numPages;
          if (numPagesToProcess > slots) {
            problems.push(`PDF "${file.name}" punya ${numPagesToProcess} halaman tapi hanya sisa ${slots} slot. Sebagian halaman diabaikan.`);
            numPagesToProcess = slots;
          }

          for (let pageNum = 1; pageNum <= numPagesToProcess; pageNum++) {
            const page = await pdf.getPage(pageNum);
            // Skala 2.0 agar tulisan kecil dan rumus tetap tajam saat difoto
            const viewport = page.getViewport({ scale: 2.0 });
            
            const canvas = document.createElement("canvas");
            const context = canvas.getContext("2d");
            canvas.height = viewport.height;
            canvas.width = viewport.width;

            await page.render({ canvasContext: context, viewport: viewport }).promise;

            const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
            const pngFile = new File([blob], `${file.name.replace('.pdf', '')}_Halaman_${pageNum}.png`, { type: "image/png" });
            
            processedFiles.push(pngFile);
            slots -= 1;
          }
        } catch (err) {
          console.error("Gagal merender PDF:", err);
          problems.push(`Gagal membaca PDF "${file.name}"`);
        }
      } else if (ALLOWED_TYPES.includes(file.type)) {
        if (file.size > MAX_FILE_BYTES) {
          problems.push(`"${file.name}" lebih dari ${MAX_FILE_BYTES / (1024 * 1024)} MB`);
          continue;
        }
        processedFiles.push(file);
        slots -= 1;
      } else {
        problems.push(`"${file.name}" bukan PNG/JPG/WebP/PDF`);
      }
    }

    const accepted = processedFiles.map((f) => ({
        id: nextImageIdRef.current++,
        file: f,
        previewUrl: URL.createObjectURL(f),
        status: "pending",
        count: 0,
        message: "",
    }));

    if (accepted.length > 0) {
      imagesRef.current = [...imagesRef.current, ...accepted];
      setImages((prev) => [...prev, ...accepted]);
    }

    setError(problems.length > 0 ? `Catatan: ${problems.join("; ")}.` : "");
  }

  addFilesRef.current = addFiles;

  // Tempel screenshot langsung dari clipboard (Win+Shift+S lalu
  // Ctrl+V) -- tanpa harus menyimpan file dulu. Hanya aktif di
  // langkah upload.
  useEffect(() => {
    if (step !== "upload") {
      return undefined;
    }

    function handlePaste(event) {
      const files = Array.from(event.clipboardData?.files || []).filter((file) =>
        file.type.startsWith("image/"),
      );

      if (files.length === 0) {
        return;
      }

      event.preventDefault();

      // Screenshot dari clipboard selalu bernama "image.png";
      // dikasih nama unik supaya bisa dibedakan di daftar & review.
      const renamed = files.map((file) => {
        pasteCounterRef.current += 1;

        const extension = file.type.split("/")[1] || "png";

        return new File([file], `Screenshot ${pasteCounterRef.current}.${extension}`, {
          type: file.type,
        });
      });

      addFilesRef.current(renamed);
    }

    window.addEventListener("paste", handlePaste);

    return () => window.removeEventListener("paste", handlePaste);
  }, [step]);

  function handleRemoveImage(id) {
    const target = images.find((image) => image.id === id);

    if (target) {
      URL.revokeObjectURL(target.previewUrl);
    }

    setImages((prev) => prev.filter((image) => image.id !== id));
  }

  function clearImages() {
    imagesRef.current.forEach((image) => URL.revokeObjectURL(image.previewUrl));

    setImages([]);
  }

  function updateImage(id, patch) {
    setImages((prev) => prev.map((image) => (image.id === id ? { ...image, ...patch } : image)));
  }

  function handleDrop(event) {
    event.preventDefault();

    setDragOver(false);

    addFiles(event.dataTransfer?.files);
  }

  // ======================================================
  // TUTUP MODAL
  // ======================================================

  function confirmDiscardUnsaved(actionText) {
    if (step !== "review" || (pendingCount === 0 && imageFailCount === 0)) {
      return true;
    }

    const parts = [];

    if (pendingCount > 0) {
      parts.push(`${pendingCount} soal hasil baca gambar belum disimpan`);
    }

    if (imageFailCount > 0) {
      parts.push(`${imageFailCount} gambar soal belum berhasil terunggah`);
    }

    return window.confirm(`${parts.join(" dan ")} dan akan hilang. ${actionText}`);
  }

  function closeModal() {
    if (saving || step === "processing") {
      return;
    }

    if (!confirmDiscardUnsaved("Tutup tanpa menyimpan?")) {
      return;
    }

    onClose();
  }

  // ======================================================
  // PROSES: satu gambar per request, hasil LANGSUNG ditambahkan
  // ke daftar review begitu tiap gambar selesai -- kalau gambar
  // ke-4 dari 6 gagal, hasil gambar 1-3 tidak ikut hilang.
  // ======================================================

  async function handleExtract(event) {
    event.preventDefault();

    setError("");

    if (!subjectId) {
      setError("Mata pelajaran wajib dipilih");

      return;
    }

    if (images.length === 0) {
      setError("Tambahkan minimal satu gambar soal terlebih dahulu");

      return;
    }

    const queue = images.slice();

    cancelRef.current = false;

    setItems([]);

    setImages((prev) =>
      prev.map((image) => ({ ...image, status: "pending", count: 0, message: "" })),
    );

    setElapsedSeconds(0);
    setMessageIndex(0);
    setImageElapsedSeconds(0);
    setStep("processing");

    for (let i = 0; i < queue.length; i++) {
      if (cancelRef.current) {
        break;
      }

      const image = queue[i];

      updateImage(image.id, { status: "processing" });

      const controller = new AbortController();

      abortRef.current = controller;

      try {
        const result = await extractQuestionsFromImage(
          Number(subjectId),
          questionType,
          image.file,
          controller.signal,
        );

        const newItems = result.questions.map((question) => ({
          key: nextItemKeyRef.current++,

          sourceLabel: image.file.name,

          question_text: question.question_text,

          difficulty: question.difficulty || "MEDIUM",

          explanation: question.explanation || "",

          points: question.points ?? 1,

          question_type: questionType,

          true_label: question.true_label || "Benar",
          false_label: question.false_label || "Salah",

          options: questionType === "TRUE_FALSE" 
            ? question.options.map(o => ({
                option_code: o.option_code,
                option_text: o.option_text || "",
                is_correct: o.is_correct || false,
              }))
            : OPTION_CODES.map((code) => {
                const found = question.options.find((option) => option.option_code === code);
                return {
                  option_code: code,
                  option_text: found?.option_text || "",
                  is_correct: found?.is_correct || false,
                };
              }),

          warning: question.warning || null,

          selected: true,

          saveStatus: null,
          saveError: "",

          // ---- tahap 2: gambar soal ----
          // File sumber disimpan supaya potongannya bisa dibuat/diatur ulang.
          sourceFile: image.file,

          // { box, blob, previewUrl, enabled } setelah dipotong
          image: null,

          // true selama potongan otomatis dari kotak AI sedang dibuat
          imageBusy: Boolean(question.image_box),

          // null | "uploading" | "uploaded" | "error"  (setelah soal tersimpan)
          imageStatus: null,
          imageError: "",

          // id soal di database setelah tersimpan -- dipakai untuk mengulang unggah gambar
          savedId: null,
        }));

        setItems((prev) => [...prev, ...newItems]);

        // Potong gambar untuk soal yang kotaknya dikenali AI. Tidak
        // ditunggu (fire-and-forget) -- proses baca gambar berikutnya
        // tidak perlu menunggu canvas.
        result.questions.forEach((question, index) => {
          if (question.image_box) {
            attachCrop(newItems[index].key, image.file, question.image_box);
          }
        });

        updateImage(image.id, {
          status: "done",
          count: newItems.length,
          message: result.note || "",
        });
      } catch (err) {
        if (err.cancelled) {
          updateImage(image.id, { status: "cancelled" });

          break;
        }

        console.error("EXTRACT IMAGE ERROR:", err);

        updateImage(image.id, {
          status: "error",
          message: err.message || "Gagal membaca gambar ini",
        });

        // Gambar rusak/terlalu besar/kecil: lanjut ke gambar berikutnya.
        if (PER_IMAGE_ERROR_STATUSES.includes(err.status)) {
          continue;
        }

        // Selain itu (AI mati, API key salah, kuota habis, timeout)
        // hampir pasti terulang di gambar lain -- berhenti di sini.
        // Hasil gambar sebelumnya tetap ada di daftar review.
        setError(
          `Proses dihentikan di gambar ke-${i + 1} dari ${queue.length} — lihat detail ` +
            "errornya di atas. Soal yang sudah berhasil dibaca sebelumnya tetap aman, ada di bawah.",
        );

        break;
      }
    }

    abortRef.current = null;

    setStep("review");
  }

  function handleCancelProcessing() {
    cancelRef.current = true;

    abortRef.current?.abort();
  }

  function handleBackToUpload() {
    if (saving) {
      return;
    }

    if (!confirmDiscardUnsaved("Ganti gambar tanpa menyimpan?")) {
      return;
    }

    clearImages();

    itemsRef.current.forEach((item) => {
      if (item.image?.previewUrl) {
        URL.revokeObjectURL(item.image.previewUrl);
      }
    });

    setItems([]);

    setCropKey(null);

    setError("");

    setStep("upload");
  }

  // ======================================================
  // EDIT DI LAYAR REVIEW (sebelum disimpan)
  // ======================================================

  function updateItem(key, patch) {
    setItems((prev) => prev.map((item) => (item.key === key ? { ...item, ...patch } : item)));
  }

  function updateOption(key, optionIndex, patch) {
    setItems((prev) =>
      prev.map((item) =>
        item.key !== key
          ? item
          : {
              ...item,
              options: item.options.map((option, index) =>
                index === optionIndex ? { ...option, ...patch } : option,
              ),
            },
      ),
    );
  }

  function setCorrectOption(key, optionIndex) {
    setItems((prev) =>
      prev.map((item) => {
        if (item.key !== key) return item;
        const isMultipleAnswer = item.question_type === "TRUE_FALSE" || item.question_type === "MULTIPLE_RESPONSE";
        return {
          ...item,
          options: item.options.map((option, index) => ({
            ...option,
            is_correct: isMultipleAnswer 
              ? (index === optionIndex ? !option.is_correct : option.is_correct)
              : (index === optionIndex),
          })),
        };
      })
    );
  }

  function removeItem(key) {
    const target = itemsRef.current.find((item) => item.key === key);

    if (target?.image?.previewUrl) {
      URL.revokeObjectURL(target.image.previewUrl);
    }

    removedKeysRef.current.add(key);

    setItems((prev) => prev.filter((item) => item.key !== key));
  }

  // ======================================================
  // GAMBAR SOAL (tahap 2)
  // ======================================================

  // Potong `sourceFile` menurut `box` lalu pasang sebagai lampiran
  // soal `key`. Dipakai untuk kotak dari AI maupun kotak hasil atur
  // manual di ImageCropDialog.
  async function attachCrop(key, sourceFile, box) {
    updateItem(key, { imageBusy: true, imageError: "" });

    try {
      const blob = await cropToBlob(sourceFile, box);

      if (!mountedRef.current || removedKeysRef.current.has(key)) {
        return;
      }

      const previewUrl = URL.createObjectURL(blob);

      const previous = itemsRef.current.find((item) => item.key === key)?.image;

      if (previous?.previewUrl) {
        URL.revokeObjectURL(previous.previewUrl);
      }

      updateItem(key, {
        image: { box, blob, previewUrl, enabled: true },
        imageBusy: false,
        imageStatus: null,
        imageError: "",
      });
    } catch (err) {
      console.error("CROP IMAGE ERROR:", err);

      if (mountedRef.current && !removedKeysRef.current.has(key)) {
        updateItem(key, {
          imageBusy: false,
          imageError: err.message || "Gagal memotong gambar dari sumber.",
        });
      }
    }
  }

  function removeAttachment(key) {
    const target = itemsRef.current.find((item) => item.key === key);

    if (target?.image?.previewUrl) {
      URL.revokeObjectURL(target.image.previewUrl);
    }

    updateItem(key, { image: null, imageBusy: false, imageError: "" });
  }

  // Unggah potongan ke soal yang SUDAH tersimpan. Kegagalan di sini
  // sengaja TIDAK mengubah status simpan soalnya (soal sudah ada di
  // database) -- cukup ditandai supaya unggah gambarnya bisa diulang.
  async function uploadItemImage(key, questionId, blob) {
    updateItem(key, { imageStatus: "uploading", imageError: "" });

    try {
      await uploadQuestionImage(questionId, blobToFile(blob));

      updateItem(key, { imageStatus: "uploaded" });

      return true;
    } catch (err) {
      console.error("UPLOAD QUESTION IMAGE ERROR:", err);

      updateItem(key, {
        imageStatus: "error",
        imageError: err.message || "Gagal mengunggah gambar soal",
      });

      return false;
    }
  }

  // Masih ada soal yang butuh perhatian guru (gagal disimpan, atau
  // sudah tersimpan tapi gambarnya gagal terunggah)? `exceptKeys` =
  // soal yang baru saja diproses, yang hasilnya sudah dihitung sendiri.
  function hasUnresolvedItems(exceptKeys = []) {
    return itemsRef.current.some(
      (item) =>
        !exceptKeys.includes(item.key) &&
        (item.saveStatus === "error" || item.imageStatus === "error"),
    );
  }

  async function handleRetryImageUpload(key) {
    const item = itemsRef.current.find((current) => current.key === key);

    if (!item || !item.savedId || !item.image?.blob) {
      return;
    }

    const uploaded = await uploadItemImage(key, item.savedId, item.image.blob);

    // Unggah ulang berhasil dan tidak ada masalah lain tersisa ->
    // tidak ada lagi alasan untuk membiarkan modal terbuka.
    if (uploaded && mountedRef.current && !hasUnresolvedItems([key])) {
      onClose();
    }
  }

  // ======================================================
  // SIMPAN: soal yang dicentang disimpan satu per satu lewat
  // POST /api/questions biasa (validasi sama persis dengan tambah
  // soal manual). Yang ditolak backend TETAP ada di layar dengan
  // pesan errornya supaya tinggal diperbaiki lalu disimpan ulang.
  // ======================================================

  async function handleSaveSelected() {
    const selected = items.filter((item) => item.selected);

    if (selected.length === 0) {
      setError("Pilih minimal satu soal untuk disimpan");

      return;
    }

    setError("");

    setSaving(true);

    const selectedKeys = selected.map((item) => item.key);

    setItems((prev) =>
      prev.map((item) =>
        selectedKeys.includes(item.key) ? { ...item, saveStatus: "saving", saveError: "" } : item,
      ),
    );

    let successCount = 0;

    let hadFailure = false;

    for (const item of selected) {
      try {
        const created = await createQuestion({
          subject_id: Number(subjectId),
          question_text: item.question_text,
          question_type: item.question_type || questionType,
          true_label: item.true_label,
          false_label: item.false_label,
          difficulty: item.difficulty,
          explanation: item.explanation || null,
          materi: item.materi || null,
          sub_materi: item.sub_materi || null,
          fase: item.fase || null,
          kelas: item.kelas || null,
          points: item.points,
          is_active: true,
          source: "IMPORT_IMAGE",
          options: item.options,
        });

        successCount += 1;

        updateItem(item.key, {
          saveStatus: "saved",
          selected: false,
          savedId: created?.id ?? null,
        });

        // Lampiran diunggah SETELAH soalnya ada (butuh id-nya).
        if (item.image?.enabled && item.image.blob && created?.id) {
          const uploaded = await uploadItemImage(item.key, created.id, item.image.blob);

          if (!uploaded) {
            hadFailure = true;
          }
        }
      } catch (err) {
        console.error("SAVE IMAGE-IMPORTED QUESTION ERROR:", err);

        hadFailure = true;

        updateItem(item.key, {
          saveStatus: "error",
          saveError: err.message || "Gagal menyimpan soal ini",
        });
      }
    }

    setSaving(false);

    if (successCount > 0) {
      onImported(successCount);
    }

    // Semua soal terpilih tersimpan (dan semua gambarnya terunggah) ->
    // modal ditutup otomatis; pesan "N soal berhasil diimpor" sudah
    // tampil di halaman Bank Soal lewat onImported. Kalau ada yang
    // gagal, modal SENGAJA tetap terbuka supaya bisa diperbaiki /
    // diulang -- soal yang gagal tidak boleh hilang diam-diam.
    if (successCount > 0 && !hadFailure && !hasUnresolvedItems(selectedKeys)) {
      onClose();
    }
  }

  // ======================================================
  // TAMPILAN
  // ======================================================

  const imageIssues = images.filter(
    (image) => image.status === "error" || (image.status === "done" && image.message),
  );

  function renderImageStatus(image) {
    if (image.status === "processing") {
      return "🔄 Sedang dibaca AI...";
    }

    if (image.status === "done") {
      return `✅ ${image.count} soal ditemukan`;
    }

    if (image.status === "error") {
      return `❌ ${image.message}`;
    }

    if (image.status === "cancelled") {
      return "⏹ Dibatalkan";
    }

    return "⏳ Menunggu";
  }

  function renderImageSection(item) {
    const locked = saving || item.saveStatus === "saved";

    return (
      <div className="form-group">
        <div style={{ fontWeight: 600, marginBottom: "8px" }}>Gambar Soal</div>

        {item.imageBusy && <small style={{ color: "#6b7280" }}>⏳ Memotong gambar...</small>}

        {!item.imageBusy && item.image && (
          <div style={{ display: "flex", gap: "12px", alignItems: "flex-start", flexWrap: "wrap" }}>
            <img
              src={item.image.previewUrl}
              alt="Potongan gambar soal"
              style={{
                maxWidth: "240px",
                maxHeight: "170px",
                border: "1px solid #e5e7eb",
                borderRadius: "6px",
                background: "white",
                opacity: item.image.enabled ? 1 : 0.35,
              }}
            />

            <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
              <label
                style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 400 }}
              >
                <input
                  type="checkbox"
                  checked={item.image.enabled}
                  disabled={locked}
                  onChange={() =>
                    updateItem(item.key, { image: { ...item.image, enabled: !item.image.enabled } })
                  }
                />
                Lampirkan gambar ini saat disimpan
              </label>

              {!locked && (
                <div style={{ display: "flex", gap: "8px" }}>
                  <button
                    type="button"
                    className="secondary-button"
                    style={{ padding: "4px 10px" }}
                    onClick={() => setCropKey(item.key)}
                  >
                    ✂️ Atur Potongan
                  </button>

                  <button
                    type="button"
                    className="secondary-button"
                    style={{ padding: "4px 10px" }}
                    onClick={() => removeAttachment(item.key)}
                  >
                    Hapus Gambar
                  </button>
                </div>
              )}
            </div>
          </div>
        )}

        {!item.imageBusy && !item.image && !locked && (
          <button
            type="button"
            className="secondary-button"
            style={{ padding: "6px 12px" }}
            onClick={() => setCropKey(item.key)}
          >
            🖼️ Lampirkan gambar dari sumber
          </button>
        )}

        {item.imageStatus === "uploading" && (
          <div style={{ color: "#6b7280", marginTop: "6px" }}>⏳ Mengunggah gambar...</div>
        )}

        {item.imageStatus === "uploaded" && (
          <div style={{ color: "#16a34a", marginTop: "6px" }}>✅ Gambar soal terlampir</div>
        )}

        {item.imageStatus === "error" && (
          <div className="form-error-message" style={{ marginTop: "8px" }}>
            Soal sudah tersimpan, tetapi gambarnya gagal diunggah: {item.imageError}{" "}
            <button
              type="button"
              className="secondary-button"
              style={{ padding: "2px 10px", marginLeft: "6px" }}
              disabled={saving}
              onClick={() => handleRetryImageUpload(item.key)}
            >
              Coba unggah lagi
            </button>
          </div>
        )}

        {item.imageStatus !== "error" && item.imageError && (
          <div className="form-error-message" style={{ marginTop: "8px" }}>
            {item.imageError}
          </div>
        )}
      </div>
    );
  }

  const cropItem = cropKey === null ? null : items.find((item) => item.key === cropKey);

  return createPortal(
    <div className="modal-overlay">
      <div className="modal" style={{ maxWidth: 720, textAlign: "left" }}>
        <div className="modal-header">
          <div>
            <h2>🖼️ Import Soal dari Gambar</h2>

            <p>
              {step === "review"
                ? "Periksa & lengkapi tiap soal hasil baca gambar sebelum disimpan. Soal tidak akan tersimpan kalau belum dicentang."
                : "Upload screenshot/foto soal pilihan ganda yang SUDAH ADA. AI hanya membaca ulang & menyalin — bukan membuat soal baru. Gambar/diagram di dalam soal juga ditandai AI dan dipotong otomatis (bisa Anda atur di layar review)."}
            </p>
          </div>

          <button
            type="button"
            className="modal-close"
            aria-label="Tutup dialog"
            onClick={closeModal}
            disabled={saving || step === "processing"}
          >
            ×
          </button>
        </div>

        {step === "upload" && (
          <form onSubmit={handleExtract}>
            <div className="form-group">
              <label htmlFor="image-import-subject">Mata Pelajaran *</label>

              <select id="image-import-subject" value={subjectId} onChange={(e) => setSubjectId(e.target.value)} required>
                <option value="">-- Pilih Mata Pelajaran --</option>

                {subjects
                  .filter((subject) => subject.is_active)
                  .map((subject) => (
                    <option key={subject.id} value={subject.id}>
                      {subject.code} - {subject.name}
                    </option>
                  ))}
              </select>
            </div>

            <div className="form-group">
              <label htmlFor="image-import-question-type">Jenis Soal *</label>
              <select id="image-import-question-type" value={questionType} onChange={(e) => setQuestionType(e.target.value)} required>
                <option value="MULTIPLE_CHOICE">Pilihan Ganda (PG)</option>
                <option value="MULTIPLE_RESPONSE">Pilihan Ganda Kompleks - Pilihan Jamak (PGK-MCMA)</option>
                <option value="TRUE_FALSE">Pilihan Ganda Kompleks - Kategori (Benar/Salah)</option>
              </select>
            </div>

            <div className="form-group">
              <div style={{ fontWeight: 600, marginBottom: "8px" }}>Gambar Soal *</div>

              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                onDragOver={(e) => {
                  e.preventDefault();

                  setDragOver(true);
                }}
                onDragLeave={() => setDragOver(false)}
                onDrop={handleDrop}
                style={{
                  border: `2px dashed ${dragOver ? "#2563eb" : "#d1d5db"}`,
                  background: dragOver ? "#eff6ff" : "#f9fafb",
                  borderRadius: "10px",
                  padding: "22px 16px",
                  textAlign: "center",
                  cursor: "pointer",
                  width: "100%",
                  fontFamily: "inherit",
                }}
              >
                <div style={{ fontWeight: 600, color: "#374151", fontSize: "15px" }}>
                  Tempel screenshot (Ctrl+V), seret &amp; lepas, atau klik untuk memilih
                </div>

                <small style={{ color: "#6b7280", fontSize: "13px" }}>
                  PDF, PNG, JPG, WebP · maks {MAX_FILE_BYTES / (1024 * 1024)} MB per halaman · maks{" "}
                  {MAX_IMAGES} halaman
                </small>
              </button>

              <input
                ref={fileInputRef}
                type="file"
                accept={ALLOWED_TYPES.join(",")}
                multiple
                style={{ display: "none" }}
                onChange={(e) => {
                  addFiles(e.target.files);

                  // Reset supaya memilih file yang SAMA lagi (setelah
                  // dihapus dari daftar) tetap memicu onChange.
                  e.target.value = "";
                }}
              />

              {images.length > 0 && (
                <div style={{ display: "flex", flexWrap: "wrap", gap: "10px", marginTop: "12px" }}>
                  {images.map((image, index) => (
                    <div
                      key={image.id}
                      style={{
                        position: "relative",
                        width: "104px",
                        border: "1px solid #e5e7eb",
                        borderRadius: "8px",
                        padding: "4px",
                        background: "white",
                      }}
                    >
                      <img
                        src={image.previewUrl}
                        alt={`Gambar ${index + 1}`}
                        style={{
                          width: "100%",
                          height: "72px",
                          objectFit: "cover",
                          borderRadius: "6px",
                          display: "block",
                        }}
                      />

                      <div
                        title={image.file.name}
                        style={{
                          fontSize: "11px",
                          marginTop: "4px",
                          color: "#374151",
                          overflow: "hidden",
                          textOverflow: "ellipsis",
                          whiteSpace: "nowrap",
                        }}
                      >
                        {image.file.name}
                      </div>

                      <div style={{ fontSize: "11px", color: "#6b7280" }}>
                        {formatSize(image.file.size)}
                      </div>

                      <button
                        type="button"
                        aria-label={`Hapus ${image.file.name}`}
                        onClick={() => handleRemoveImage(image.id)}
                        style={{
                          position: "absolute",
                          top: "-8px",
                          right: "-8px",
                          width: "22px",
                          height: "22px",
                          borderRadius: "50%",
                          border: "1px solid #d1d5db",
                          background: "white",
                          cursor: "pointer",
                          lineHeight: 1,
                          padding: 0,
                        }}
                      >
                        ×
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {error && (
              <div className="form-error-message" style={{ marginBottom: "15px" }}>
                {error}
              </div>
            )}

            <div className="modal-footer">
              <button type="button" className="secondary-button" onClick={closeModal}>
                Batal
              </button>

              <button type="submit" className="primary-button" disabled={images.length === 0}>
                {images.length > 0 ? `Baca ${images.length} Gambar` : "Baca Gambar"}
              </button>
            </div>
          </form>
        )}

        {step === "processing" && (() => {
          // Gambar yang SEDANG diproses (belum tercatat selesai di
          // finishedImages) dianggap sudah berjalan sebagian, supaya
          // bar & angka %-nya tidak diam di posisi gambar sebelumnya
          // sepanjang menunggu (lihat IMAGE_SUB_PROGRESS di atas).
          const currentImageFraction =
            finishedImages < images.length ? computeImageSubProgress(imageElapsedSeconds) : 0;

          const overallFraction =
            images.length > 0 ? (finishedImages + currentImageFraction) / images.length : 0;

          const overallPercent = Math.min(99, Math.round(overallFraction * 100));

          return (
          <div>
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: "10px",
                marginBottom: "4px",
              }}
            >
              <span className="import-spinner" aria-hidden="true" />

              <span style={{ fontSize: "15px", fontWeight: 600 }}>
                {images.length > 1
                  ? `Membaca gambar ${Math.min(finishedImages + 1, images.length)} dari ${images.length}`
                  : "Membaca gambar..."}
              </span>

              <span style={{ color: "#9ca3af", fontSize: "13px", marginLeft: "auto" }}>
                {formatImportElapsed(elapsedSeconds)}
              </span>
            </div>

            {/* key={messageIndex} sengaja dipasang supaya elemen
                DI-MOUNT ULANG tiap pesan berganti -- animasi fade-in
                CSS-nya (import-status-message) jalan lagi dari awal
                setiap kali, bukan cuma sekali di awal. */}
            <p
              key={messageIndex}
              className="import-status-message"
              style={{ color: "#6b7280", fontSize: "13px", marginBottom: "12px", minHeight: "18px" }}
            >
              {IMAGE_PROCESSING_MESSAGES[messageIndex]}
            </p>

            <div className="import-progress-track" style={{ marginBottom: "10px" }}>
              <div
                className="import-progress-fill"
                style={{
                  width: `${overallPercent}%`,
                  transition: "width 0.6s ease",
                }}
              />

              {/* Potongan hijau ini menandai sisa dari gambar yang
                  SEDANG diproses saat ini (belum selesai) -- diberi
                  animasi shimmer supaya terlihat "hidup"/berjalan,
                  nyambung persis di ujung bar solid di atas. */}
              {images.length > 0 && finishedImages < images.length && (
                <div
                  className="import-progress-active"
                  style={{
                    left: `${overallPercent}%`,
                    width: `${Math.max(
                      0,
                      (1 / images.length) * 100 -
                        (overallPercent - (finishedImages / images.length) * 100),
                    )}%`,
                  }}
                />
              )}
            </div>

            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                fontSize: "13px",
                color: "#9ca3af",
                marginBottom: "16px",
              }}
            >
              <span>{overallPercent}% selesai</span>

              <span>{items.length > 0 && `${items.length} soal ditemukan`}</span>
            </div>

            <ul style={{ listStyle: "none", padding: 0, margin: "0 0 12px", fontSize: "14px" }}>
              {images.map((image, index) => (
                <li key={image.id} style={{ padding: "4px 0", color: "#374151" }}>
                  <strong>Gambar {index + 1}</strong>{" "}
                  <span style={{ color: "#6b7280" }}>({image.file.name})</span> —{" "}
                  {renderImageStatus(image)}
                </li>
              ))}
            </ul>

            <p style={{ color: "#6b7280", marginBottom: "20px", fontSize: "13px" }}>
              Jangan tutup jendela ini — soal yang sudah ditemukan tetap aman meski gambar
              berikutnya gagal.
            </p>

            <div className="modal-footer">
              <button type="button" className="secondary-button" onClick={handleCancelProcessing}>
                Batalkan &amp; Lihat Hasil Sejauh Ini
              </button>
            </div>
          </div>
          );
        })()}

        {step === "review" && (
          <div>
            {imageIssues.length > 0 && (
              <div className="form-error-message" style={{ marginBottom: "15px" }}>
                {imageIssues.map((image) => (
                  <div key={image.id}>
                    <strong>{image.file.name}:</strong> {image.message}
                  </div>
                ))}
              </div>
            )}

            {error && (
              <div className="form-error-message" style={{ marginBottom: "15px" }}>
                {error}
              </div>
            )}

            <div
              style={{
                maxHeight: "55vh",
                overflowY: "auto",
                display: "flex",
                flexDirection: "column",
                gap: "14px",
              }}
            >
              {items.map((item, itemIndex) => (
                <div
                  key={item.key}
                  style={{
                    border: "1px solid #e5e7eb",
                    borderRadius: "8px",
                    padding: "14px",
                    opacity: item.saveStatus === "saved" ? 0.6 : 1,
                  }}
                >
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "flex-start",
                      gap: "10px",
                      marginBottom: "8px",
                    }}
                  >
                    <label
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: "8px",
                        fontWeight: 600,
                      }}
                    >
                      <input
                        type="checkbox"
                        checked={item.selected}
                        onChange={() => updateItem(item.key, { selected: !item.selected })}
                        disabled={saving}
                      />
                      Soal #{itemIndex + 1}
                      <span style={{ color: "#6b7280", fontWeight: 400, fontSize: "12px" }}>
                        dari {item.sourceLabel}
                      </span>
                      {item.saveStatus === "saved" && (
                        <span style={{ color: "#16a34a", fontWeight: 400 }}>— Tersimpan</span>
                      )}
                    </label>

                    <button
                      type="button"
                      className="secondary-button"
                      style={{ padding: "4px 10px" }}
                      onClick={() => removeItem(item.key)}
                      disabled={saving}
                    >
                      Hapus
                    </button>
                  </div>

                  {item.warning && (
                    <div className="form-error-message" style={{ marginBottom: "10px" }}>
                      ⚠️ {item.warning}
                    </div>
                  )}

                  {item.saveStatus === "error" && (
                    <div className="form-error-message" style={{ marginBottom: "10px" }}>
                      {item.saveError}
                    </div>
                  )}

                  <div className="form-group">
                    <label htmlFor={`image-import-question-${item.key}`}>Pertanyaan</label>

                    <textarea
                      id={`image-import-question-${item.key}`}
                      value={item.question_text}
                      onChange={(e) => updateItem(item.key, { question_text: e.target.value })}
                      rows={3}
                      disabled={saving}
                    />
                  </div>

                  {renderImageSection(item)}

                  <OptionsEditor
                    options={item.options}
                    name={`image-import-correct-${item.key}`}
                    disabled={saving}
                    isTrueFalse={item.question_type === "TRUE_FALSE"}
                    isMultipleResponse={item.question_type === "MULTIPLE_RESPONSE"}
                    trueLabel={item.true_label}
                    falseLabel={item.false_label}
                    onTextChange={(optionIndex, value) =>
                      updateOption(item.key, optionIndex, { option_text: value })
                    }
                    onCorrectChange={(optionIndex) => setCorrectOption(item.key, optionIndex)}
                  />

                  <div className="form-group">
                    <label htmlFor={`image-import-explanation-${item.key}`}>Pembahasan (opsional)</label>

                    <textarea
                      id={`image-import-explanation-${item.key}`}
                      value={item.explanation}
                      onChange={(e) => updateItem(item.key, { explanation: e.target.value })}
                      rows={2}
                      disabled={saving}
                    />
                  </div>
                </div>
              ))}

              {items.length === 0 && (
                <p style={{ color: "#6b7280" }}>
                  Belum ada soal yang berhasil dibaca dari gambar. Kembali ke langkah upload untuk
                  mencoba gambar lain (pastikan tulisannya jelas dan tidak terpotong).
                </p>
              )}
            </div>

            <div className="modal-footer">
              <button
                type="button"
                className="secondary-button"
                onClick={handleBackToUpload}
                disabled={saving}
              >
                ← Gambar Lain
              </button>

              <button
                type="button"
                className="secondary-button"
                onClick={closeModal}
                disabled={saving}
              >
                Tutup
              </button>

              <button
                type="button"
                className="primary-button"
                onClick={handleSaveSelected}
                disabled={saving || items.filter((item) => item.selected).length === 0}
              >
                {saving
                  ? "Menyimpan..."
                  : `Simpan ${items.filter((item) => item.selected).length} Soal Terpilih`}
              </button>
            </div>
          </div>
        )}

        {cropItem && (
          <ImageCropDialog
            sourceFile={cropItem.sourceFile}
            initialBox={cropItem.image?.box || null}
            canRemove={Boolean(cropItem.image)}
            onApply={(box) => {
              setCropKey(null);

              attachCrop(cropItem.key, cropItem.sourceFile, box);
            }}
            onRemove={() => {
              removeAttachment(cropItem.key);

              setCropKey(null);
            }}
            onCancel={() => setCropKey(null)}
          />
        )}
      </div>
    </div>,
    document.body,
  );
}

export default ImportImageModal;
