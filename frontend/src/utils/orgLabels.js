export const ORG_TYPE_LABELS = {
  SCHOOL: "Sekolah / Lembaga",
  INDIVIDUAL: "Mandiri / Bimbel",
  PLATFORM: "Umum Platform",
};

export const CONTENT_TYPE_LABELS = {
  TRYOUT: "Paket Tryout",
  PRACTICE: "Latihan Mandiri",
};

export const ROLE_LABELS = {
  ADMIN: "Admin",
  GURU: "Guru",
  SISWA: "Siswa",
};

export function formatOrgType(orgType) {
  return ORG_TYPE_LABELS[orgType] || orgType || "-";
}

export function formatContentType(contentType) {
  return CONTENT_TYPE_LABELS[contentType] || contentType || "-";
}

export function formatRoleLabel(role) {
  return ROLE_LABELS[role] || role || "-";
}
