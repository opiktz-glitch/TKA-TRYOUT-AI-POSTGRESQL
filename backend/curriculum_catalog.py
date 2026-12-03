from __future__ import annotations

import json

FASE_KELAS_MAP = {
    "Fase A": "Kelas 1-2",
    "Fase B": "Kelas 3-4",
    "Fase C": "Kelas 5-6",
}

VALID_KELAS = (
    "Kelas 1",
    "Kelas 2",
    "Kelas 3",
    "Kelas 4",
    "Kelas 5",
    "Kelas 6",
    "Kelas 1-2",
    "Kelas 3-4",
    "Kelas 5-6",
)

CURRICULUM_CATALOG: list[dict] = [
    {
        "aliases": ("ipas", "ipa", "ilmu pengetahuan alam"),
        "subject": "Ilmu Pengetahuan Alam dan Sosial (IPAS)",
        "elemen": [
            {
                "materi": "Makhluk Hidup dan Lingkungannya",
                "topics": [
                    ("Anggota Tubuh & Panca Indra", "Fase A", "Kelas 1-2"),
                    ("Bagian Tumbuhan & Fotosintesis", "Fase B", "Kelas 3-4"),
                    ("Daur Hidup & Metamorfosis", "Fase B", "Kelas 3-4"),
                    ("Sistem Organ Tubuh Manusia", "Fase C", "Kelas 5-6"),
                    ("Ekosistem & Rantai Makanan", "Fase C", "Kelas 5-6"),
                    ("Perkembangbiakan Makhluk Hidup", "Fase C", "Kelas 5-6"),
                ],
            },
            {
                "materi": "Zat dan Sifatnya",
                "topics": [
                    ("Wujud Benda & Karakteristiknya", "Fase B", "Kelas 3-4"),
                    ("Perubahan Wujud Zat", "Fase B", "Kelas 3-4"),
                ],
            },
            {
                "materi": "Energi dan Perubahannya",
                "topics": [
                    ("Bentuk Energi & Perubahannya", "Fase B", "Kelas 3-4"),
                    ("Gaya dan Pengaruhnya", "Fase B", "Kelas 3-4"),
                    ("Rangkaian Listrik & Sifat Magnet", "Fase C", "Kelas 5-6"),
                    ("Energi Terbarukan & Konservasi", "Fase C", "Kelas 5-6"),
                ],
            },
            {
                "materi": "Bumi dan Antariksa",
                "topics": [
                    ("Bentang Alam & Kenampakan Bumi", "Fase B", "Kelas 3-4"),
                    ("Daur Air (Siklus Hidrologi)", "Fase B", "Kelas 3-4"),
                    ("Sistem Tata Surya & Karakteristik Planet", "Fase C", "Kelas 5-6"),
                    ("Pergerakan Bumi dan Bulan", "Fase C", "Kelas 5-6"),
                ],
            },
        ],
    },
    {
        "aliases": ("matematika", "mtk", "math"),
        "subject": "Matematika",
        "elemen": [
            {
                "materi": "Elemen Bilangan",
                "topics": [
                    ("Bilangan Cacah & Nilai Tempat", "Fase A", "Kelas 1-2"),
                    ("Penjumlahan & Pengurangan Dasar", "Fase A", "Kelas 1-2"),
                    ("Perkalian & Pembagian Dasar", "Fase B", "Kelas 3-4"),
                    ("Bilangan Cacah Besar", "Fase B", "Kelas 3-4"),
                    ("Faktor, Kelipatan, KPK & FPB", "Fase B", "Kelas 3-4"),
                    ("Bentuk & Jenis Pecahan", "Fase B", "Kelas 3-4"),
                    ("Operasi Pecahan & Desimal", "Fase C", "Kelas 5-6"),
                    ("Pangkat & Akar Pangkat", "Fase C", "Kelas 5-6"),
                ],
            },
            {
                "materi": "Elemen Aljabar",
                "topics": [
                    ("Pola Gambar & Pola Bilangan", "Fase A", "Kelas 1-2"),
                    ("Kalimat Matematika & Variabel", "Fase B", "Kelas 3-4"),
                    ("Rasio, Perbandingan & Skala", "Fase C", "Kelas 5-6"),
                ],
            },
            {
                "materi": "Elemen Pengukuran",
                "topics": [
                    ("Satuan Panjang, Berat & Waktu", "Fase A", "Kelas 1-2"),
                    ("Keliling & Luas Bangun Datar", "Fase B", "Kelas 3-4"),
                    ("Luas Bangun Gabungan & Diarsir", "Fase C", "Kelas 5-6"),
                    ("Volume Bangun Ruang", "Fase C", "Kelas 5-6"),
                    ("Luas Permukaan Bangun Ruang", "Fase C", "Kelas 5-6"),
                    ("Kecepatan dan Debit", "Fase C", "Kelas 5-6"),
                ],
            },
            {
                "materi": "Elemen Geometri",
                "topics": [
                    ("Bangun Datar & Ruang Sederhana", "Fase A", "Kelas 1-2"),
                    ("Sifat & Unsur Bangun Datar", "Fase B", "Kelas 3-4"),
                    ("Sudut dan Hubungan Antargaris", "Fase B", "Kelas 3-4"),
                    ("Sifat Bangun Ruang & Jaring-jaring", "Fase C", "Kelas 5-6"),
                    ("Simetri, Pencerminan & Pengubinan", "Fase B", "Kelas 3-4"),
                    ("Sistem Koordinat Kartesius", "Fase C", "Kelas 5-6"),
                ],
            },
            {
                "materi": "Elemen Analisis Data & Peluang",
                "topics": [
                    ("Pengumpulan & Pencatatan Data", "Fase A", "Kelas 1-2"),
                    ("Penyajian Diagram Batang & Garis", "Fase B", "Kelas 3-4"),
                    ("Statistik Dasar (Mean, Median, Modus)", "Fase C", "Kelas 5-6"),
                ],
            },
        ],
    },
    {
        "aliases": ("bahasa indonesia", "b. indonesia", "bindo", "indonesia"),
        "subject": "Bahasa Indonesia",
        "elemen": [
            {
                "materi": "Elemen Menyimak",
                "topics": [
                    ("Instruksi Lisan & Cerita Fabel", "Fase A", "Kelas 1-2"),
                    ("Ide Pokok & Informasi Teks Lisan", "Fase B", "Kelas 3-4"),
                    ("Analisis Kritis & Fakta vs Opini Lisan", "Fase C", "Kelas 5-6"),
                ],
            },
            {
                "materi": "Elemen Membaca dan Memirsa",
                "topics": [
                    ("Membaca Permulaan & Teks Visual", "Fase A", "Kelas 1-2"),
                    ("Kosakata Kontekstual & Sinonim/Antonim", "Fase B", "Kelas 3-4"),
                    ("Unsur Intrinsik Cerita Fiksi", "Fase B", "Kelas 3-4"),
                    ("Membaca Pemahaman Kritis & Ide Pokok", "Fase C", "Kelas 5-6"),
                ],
            },
            {
                "materi": "Elemen Berbicara dan Mempresentasikan",
                "topics": [
                    ("Menceritakan Pengalaman Diri", "Fase A", "Kelas 1-2"),
                    ("Musyawarah & Presentasi Sederhana", "Fase B", "Kelas 3-4"),
                    ("Teknik Wawancara & Pidato Resmi", "Fase C", "Kelas 5-6"),
                ],
            },
            {
                "materi": "Elemen Menulis",
                "topics": [
                    ("Menulis Permulaan & Tanda Baca Dasar", "Fase A", "Kelas 1-2"),
                    ("Menulis Teks Narasi & Deskripsi", "Fase B", "Kelas 3-4"),
                    ("Menulis Teks Prosedur & Formulir", "Fase B", "Kelas 3-4"),
                    ("Teks Eksplanasi Ilmiah & Surat Resmi", "Fase C", "Kelas 5-6"),
                    ("Penerapan Ejaan (EYD V) & Meringkas", "Fase C", "Kelas 5-6"),
                ],
            },
        ],
    },
]


def find_subject_catalog(subject_name: str | None) -> dict | None:
    if not subject_name:
        return None
    normalized = subject_name.strip().lower()
    for entry in CURRICULUM_CATALOG:
        if any(alias in normalized for alias in entry["aliases"]):
            return entry
    return None


def _normalize_fase(raw_fase: str | None) -> str | None:
    if not raw_fase:
        return None
    text = raw_fase.strip().lower()
    if "a" in text and "fase" in text or text == "a":
        return "Fase A"
    if "b" in text and "fase" in text or text == "b":
        return "Fase B"
    if "c" in text and "fase" in text or text == "c":
        return "Fase C"
    return raw_fase.strip()[:20] or None


def _normalize_kelas(raw_kelas: str | None, fallback_fase: str | None) -> str | None:
    if raw_kelas:
        cleaned = raw_kelas.strip()
        for valid in VALID_KELAS:
            if valid.lower() == cleaned.lower():
                return valid
        for digit in ("1", "2", "3", "4", "5", "6"):
            if cleaned == digit or f"kelas {digit}" in cleaned.lower() or f"kls {digit}" in cleaned.lower():
                return f"Kelas {digit}"
        return cleaned[:30] or None
    if fallback_fase in FASE_KELAS_MAP:
        return FASE_KELAS_MAP[fallback_fase]
    return None


def _fase_from_kelas(kelas: str | None) -> str | None:
    if not kelas:
        return None
    if any(k in kelas for k in ("1", "2")):
        return "Fase A"
    if any(k in kelas for k in ("3", "4")):
        return "Fase B"
    if any(k in kelas for k in ("5", "6")):
        return "Fase C"
    return None


def normalize_curriculum_tags(
    subject_name: str | None,
    materi: str | None,
    sub_materi: str | None,
    fase: str | None,
    kelas: str | None,
) -> dict[str, str | None]:
    catalog = find_subject_catalog(subject_name)
    norm_fase = _normalize_fase(fase)
    norm_kelas = _normalize_kelas(kelas, norm_fase)
    if not norm_fase and norm_kelas:
        norm_fase = _fase_from_kelas(norm_kelas)

    clean_materi = (materi or "").strip()[:150] or None
    clean_sub = (sub_materi or "").strip()[:150] or None

    if catalog:
        # Snap to exact official entry if found
        all_topics = [
            (el["materi"], sub_topik, top_fase, top_kelas)
            for el in catalog["elemen"]
            for sub_topik, top_fase, top_kelas in el["topics"]
        ]
        matched_topic = None
        if clean_sub:
            sub_lower = clean_sub.lower()
            for row in all_topics:
                if row[1].lower() == sub_lower or sub_lower in row[1].lower() or row[1].lower() in sub_lower:
                    matched_topic = row
                    break
        if matched_topic:
            clean_materi = matched_topic[0]
            clean_sub = matched_topic[1]
            norm_fase = matched_topic[2]
            if not norm_kelas:
                norm_kelas = matched_topic[3]
        elif clean_materi:
            mat_lower = clean_materi.lower()
            for el in catalog["elemen"]:
                if el["materi"].lower() == mat_lower or mat_lower in el["materi"].lower():
                    clean_materi = el["materi"]
                    break

    return {
        "materi": clean_materi,
        "sub_materi": clean_sub,
        "fase": norm_fase,
        "kelas": norm_kelas or FASE_KELAS_MAP.get(norm_fase or "", None),
    }


def _format_catalog_reference(subject_names: set[str | None]) -> str:
    matched_catalogs = []
    seen_subjects = set()
    for name in subject_names:
        cat = find_subject_catalog(name)
        if cat and cat["subject"] not in seen_subjects:
            seen_subjects.add(cat["subject"])
            matched_catalogs.append(cat)

    if not matched_catalogs:
        matched_catalogs = CURRICULUM_CATALOG

    lines = []
    for cat in matched_catalogs:
        lines.append(f"Mata Pelajaran: {cat['subject']}")
        for el in cat["elemen"]:
            topics_str = "; ".join(
                f"{sub} ({fase}, {kelas})" for sub, fase, kelas in el["topics"]
            )
            lines.append(f"  - Materi '{el['materi']}': {topics_str}")
    return "\n".join(lines)


def normalize_difficulty(raw_value: str | None) -> str | None:
    val = (raw_value or "").strip().upper()
    mapping = {
        "EASY": "EASY",
        "MUDAH": "EASY",
        "MEDIUM": "MEDIUM",
        "SEDANG": "MEDIUM",
        "HARD": "HARD",
        "SULIT": "HARD",
    }
    return mapping.get(val)


def build_difficulty_reclassify_prompt(items: list[dict]) -> str:
    question_blocks = []
    for item in items:
        q_text = (item.get("question_text") or "").strip()[:700]
        question_blocks.append(
            json.dumps(
                {
                    "question_id": item["id"],
                    "subject": item.get("subject_name") or "Umum",
                    "kelas": item.get("kelas") or "-",
                    "fase": item.get("fase") or "-",
                    "question_text": q_text,
                },
                ensure_ascii=False,
            )
        )

    questions_json = "[\n  " + ",\n  ".join(question_blocks) + "\n]"

    return f"""Anda adalah ahli evaluasi pendidikan SD Kurikulum Merdeka (Fase A: Kelas 1-2, Fase B: Kelas 3-4, Fase C: Kelas 5-6).
Tugas Anda: tentukan `difficulty` setiap soal di bawah secara proporsional terhadap `kelas` dan `fase` soal menggunakan rubrik Taksonomi Bloom:
- "EASY": C1-C2 (mengingat/memahami langsung), 1 langkah penyelesaian, konsep tunggal.
- "MEDIUM": C3 (penerapan), 2 langkah penyelesaian atau soal cerita sederhana.
- "HARD": C4-C6 (penalaran/HOTS), multi-langkah, menggabungkan konsep, atau pengecoh kuat.

Daftar Soal:
{questions_json}

Jawab HANYA dengan JSON valid tanpa markdown dengan format persis:
{{"items": [{{"question_id": 123, "difficulty": "MEDIUM"}}]}}"""


def build_auto_tag_prompt(items: list[dict]) -> str:
    subject_names = {item.get("subject_name") for item in items}
    catalog_ref = _format_catalog_reference(subject_names)

    question_blocks = []
    for item in items:
        q_text = (item.get("question_text") or "").strip()[:700]
        subj = item.get("subject_name") or "Umum"
        question_blocks.append(
            json.dumps(
                {
                    "question_id": item["id"],
                    "subject": subj,
                    "question_text": q_text,
                },
                ensure_ascii=False,
            )
        )

    questions_json = "[\n  " + ",\n  ".join(question_blocks) + "\n]"

    return f"""Anda adalah ahli kurikulum SD Kurikulum Merdeka (Fase A: Kelas 1-2, Fase B: Kelas 3-4, Fase C: Kelas 5-6).
Tugas Anda: klasifikasikan setiap soal di bawah ke dalam `materi`, `sub_materi`, `fase`, `kelas`, dan `difficulty`.

Referensi Kisi-Kisi Resmi:
{catalog_ref}

Aturan Penting:
1. Jika mata pelajaran cocok dengan Referensi Kisi-Kisi Resmi di atas, WAJIB pilih `materi` dan `sub_materi` PERSIS sesuai nama di referensi tersebut.
2. Jika mata pelajaran di luar referensi (mis. PPKn, PAI, PJOK), isi `materi` dan `sub_materi` secara ringkas dan akurat dalam bahasa Indonesia baku.
3. Untuk `fase`, isi tepat salah satu dari: "Fase A", "Fase B", atau "Fase C".
4. Untuk `kelas`, pilih kelas paling tepat ("Kelas 1", "Kelas 2", "Kelas 3", "Kelas 4", "Kelas 5", atau "Kelas 6"; gunakan "Kelas 1-2"/"Kelas 3-4"/"Kelas 5-6" hanya jika sulit dibedakan).
5. Untuk `difficulty`, nilai secara proporsional terhadap `kelas`/`fase` soal menggunakan rubrik Taksonomi Bloom:
   - "EASY": C1-C2 (mengingat/memahami langsung), 1 langkah penyelesaian, konsep tunggal.
   - "MEDIUM": C3 (penerapan), 2 langkah penyelesaian atau soal cerita sederhana.
   - "HARD": C4-C6 (penalaran/HOTS), multi-langkah, menggabungkan konsep, atau pengecoh kuat.

Daftar Soal:
{questions_json}

Jawab HANYA dengan JSON valid tanpa markdown dengan format persis:
{{"items": [{{"question_id": 123, "materi": "...", "sub_materi": "...", "fase": "Fase C", "kelas": "Kelas 6", "difficulty": "MEDIUM"}}]}}"""


def format_curriculum_instruction(subject_name: str | None = None) -> str:
    catalog_ref = _format_catalog_reference({subject_name} if subject_name else set())
    return (
        "Metadata Kurikulum (wajib isi di JSON): sertakan field "
        '"materi", "sub_materi", "fase" ("Fase A"/"Fase B"/"Fase C"), '
        'dan "kelas" ("Kelas 1" s.d. "Kelas 6"). '
        "Jika mata pelajaran cocok dengan referensi berikut, pilih nama materi & sub_materi PERSIS sesuai daftar:\n"
        + catalog_ref
    )
