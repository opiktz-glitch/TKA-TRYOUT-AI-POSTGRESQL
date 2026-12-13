import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import toast from "react-hot-toast";
import { useAuth } from "../auth/AuthContext";
import { IconBook, IconSearch } from "../components/Icons";
import { ROLES } from "../constants/roles";
import { POJOKBERKAH_LINKS } from "../constants/pojokberkahLinks";
import { clonePublicContent, getPublicCatalog } from "../services/api";
import { formatDateTime } from "../utils/date";
import "./OrganizationManagement.css";
import "./PublicCatalogPage.css";

const FILTER_OPTIONS = [
  { value: "all", label: "Semua" },
  { value: "tryouts", label: "Paket Tryout" },
  { value: "practices", label: "Latihan Mandiri" },
];

function PublicCatalogPage() {
  const { user } = useAuth();
  const isStaff = user?.role === ROLES.ADMIN || user?.role === ROLES.GURU;

  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [contentType, setContentType] = useState("all");
  const [searchInput, setSearchInput] = useState("");
  const [appliedSearch, setAppliedSearch] = useState("");
  const [cloningKey, setCloningKey] = useState("");

  const fetchCatalog = useCallback(async (typeVal, searchVal) => {
    const res = await getPublicCatalog({
      contentType: typeVal,
      search: searchVal,
    });
    return Array.isArray(res?.items) ? res.items : [];
  }, []);

  useEffect(() => {
    let active = true;
    fetchCatalog(contentType, appliedSearch)
      .then((rows) => {
        if (active) setItems(rows);
      })
      .catch((err) => {
        if (active) toast.error(err.message || "Gagal memuat katalog publik.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [contentType, appliedSearch, fetchCatalog]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    setLoading(true);
    setAppliedSearch(searchInput.trim());
  };

  const handleResetFilters = () => {
    setLoading(true);
    setContentType("all");
    setSearchInput("");
    setAppliedSearch("");
  };

  const handleClone = async (item) => {
    const endpointType = item.content_type === "TRYOUT" ? "tryouts" : "practices";
    const key = `${endpointType}-${item.id}`;
    setCloningKey(key);
    try {
      await clonePublicContent(endpointType, item.id);
      toast.success(
        `"${item.title}" berhasil disalin ke bank organisasi Anda sebagai draft.`
      );
    } catch (err) {
      toast.error(err.message || "Gagal menyalin paket.");
    } finally {
      setCloningKey("");
    }
  };

  const hasActiveFilter = contentType !== "all" || Boolean(appliedSearch);

  const innerContent = (
    <div className="org-page">
      <div className="page-header">
        <div>
          <h1>Katalog Tryout &amp; Latihan Publik</h1>
          <p className="page-subtitle">
            Paket latihan dan tryout terbuka yang telah ditinjau untuk belajar
            mandiri atau disalin ke bank organisasi.{" "}
            <a
              className="org-inline-link"
              href={POJOKBERKAH_LINKS.helpPublicUser}
              target="_blank"
              rel="noopener noreferrer"
            >
              Panduan pengguna umum
            </a>
          </p>
        </div>
        {!user && (
          <div className="org-actions-inline">
            <Link to="/login" className="secondary-button">
              Masuk
            </Link>
            <Link to="/register" className="primary-button">
              Daftar Akun
            </Link>
          </div>
        )}
      </div>

      <section className="dashboard-card org-card">
        <div className="catalog-toolbar">
          <div className="catalog-pills" role="group" aria-label="Filter tipe paket">
            {FILTER_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                className={`catalog-pill ${contentType === opt.value ? "is-active" : ""}`}
                onClick={() => {
                  setLoading(true);
                  setContentType(opt.value);
                }}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <form onSubmit={handleSearchSubmit} className="catalog-search-form">
            <div className="catalog-search-box">
              <span className="catalog-search-icon" aria-hidden="true">
                <IconSearch size={15} />
              </span>
              <input
                type="search"
                className="catalog-search-input"
                aria-label="Cari judul paket"
                placeholder="Cari judul tryout atau latihan..."
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
              />
            </div>
            <button type="submit" className="secondary-button org-btn-sm">
              Cari
            </button>
          </form>
        </div>
      </section>

      {loading ? (
        <div className="dashboard-card org-card">Memuat katalog publik...</div>
      ) : items.length === 0 ? (
        <div className="dashboard-card org-card">
          <div className="org-empty-state">
            <span className="org-empty-icon" aria-hidden="true">
              <IconBook size={18} />
            </span>
            <p className="org-empty-title">
              {hasActiveFilter
                ? "Paket tidak ditemukan"
                : "Belum ada paket publik"}
            </p>
            <p className="org-muted">
              {hasActiveFilter
                ? "Coba ubah kata kunci pencarian atau tampilkan semua tipe paket."
                : "Paket tryout dan latihan yang diterbitkan ke katalog publik akan tampil di sini."}
            </p>
            {hasActiveFilter && (
              <button
                type="button"
                className="secondary-button org-btn-sm"
                onClick={handleResetFilters}
              >
                Reset Filter
              </button>
            )}
          </div>
        </div>
      ) : (
        <div className="catalog-grid">
          {items.map((item) => {
            const isTryout = item.content_type === "TRYOUT";
            const endpointType = isTryout ? "tryouts" : "practices";
            const key = `${endpointType}-${item.id}`;
            return (
              <article key={key} className="catalog-card">
                <div className="catalog-card-top">
                  <div className="catalog-card-head">
                    <h2 className="catalog-card-title">{item.title}</h2>
                    <span
                      className={`catalog-type-badge ${
                        isTryout ? "is-tryout" : "is-practice"
                      }`}
                    >
                      {isTryout ? "Tryout" : "Latihan"}
                    </span>
                  </div>

                  <div className="catalog-meta">
                    <span>{item.subject_name}</span>
                    <span>{item.total_questions} soal</span>
                    {item.duration_minutes && <span>{item.duration_minutes} menit</span>}
                    <span>{formatDateTime(item.created_at)}</span>
                  </div>

                  {item.description && (
                    <p className="catalog-desc">{item.description}</p>
                  )}
                </div>

                <div className="catalog-card-foot">
                  <span className="catalog-author">
                    Oleh {item.organization_name}
                  </span>

                  {isStaff ? (
                    <button
                      type="button"
                      className="primary-button org-btn-sm"
                      disabled={cloningKey === key}
                      onClick={() => handleClone(item)}
                    >
                      {cloningKey === key
                        ? "Menyalin..."
                        : "Salin ke Bank Organisasi"}
                    </button>
                  ) : user?.role === ROLES.SISWA ? (
                    <Link
                      to={isTryout ? "/student/tryouts" : "/student/practices"}
                      className="primary-button org-btn-sm"
                    >
                      Kerjakan Paket
                    </Link>
                  ) : !user ? (
                    <Link to="/register" className="secondary-button org-btn-sm">
                      Daftar untuk Mengerjakan
                    </Link>
                  ) : null}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );

  if (!user) {
    return (
      <main className="public-doc-page">
        <div className="catalog-shell">{innerContent}</div>
      </main>
    );
  }

  return innerContent;
}

export default PublicCatalogPage;
