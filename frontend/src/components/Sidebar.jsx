import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { ROLES } from "../constants/roles";
import { useUI } from "../context/UIContext";
import { NavLink } from "react-router-dom";

import {
  IconHome,
  IconUsers,
  IconBook,
  IconNotebook,
  IconClipboard,
  IconTarget,
  IconGraduationCap,
  IconBarChart,
  IconTrendingUp,
  IconSettings,
  IconLogOut,
  IconUser,
  IconChevronDown,
} from "./Icons";


function Sidebar() {

  const {
    user,
    logout
  } = useAuth();

  const {
    mobileMenuOpen,
    closeMobileMenu,
    sidebarCollapsed,
    toggleSidebarCollapsed,
  } = useUI();


  const role = user?.role;
  const wasMobileMenuOpen = useRef(mobileMenuOpen);

  useLayoutEffect(() => {
    if (!mobileMenuOpen && wasMobileMenuOpen.current) {
      document.getElementById("mobile-menu-toggle")?.focus();
    }

    wasMobileMenuOpen.current = mobileMenuOpen;
  }, [mobileMenuOpen]);

  useEffect(() => {
    if (!mobileMenuOpen) {
      return undefined;
    }

    function handleMenuKeyDown(event) {
      if (event.key === "Escape") {
        closeMobileMenu();
      }
    }

    document.addEventListener("keydown", handleMenuKeyDown);
    return () => document.removeEventListener("keydown", handleMenuKeyDown);
  }, [mobileMenuOpen, closeMobileMenu]);


  // =====================================================
  // CLASS MENU
  // NavLink otomatis memberikan status aktif
  // berdasarkan URL yang sedang dibuka.
  // =====================================================
  const menuClass = ({ isActive }) =>
    `menu-item${isActive ? " active" : ""}`;


  // =====================================================
  // TOOLTIP MENGAMBANG (saat sidebar diciutkan)
  //
  // Tidak dibuat lewat CSS ::after murni -- ke-clip oleh
  // .sidebar-menu yang overflow-y:auto (lihat catatan di
  // App.css). Jadi posisinya dihitung di sini lalu dirender
  // sebagai satu elemen terpisah (position:fixed) sebagai anak
  // langsung <aside>, di luar .sidebar-menu yang meng-clip.
  //
  // label dibaca dari atribut data-tooltip yang ditaruh di tiap
  // NavLink/button di bawah -- SAMA persis dengan teks label
  // menu yang biasa tampil.
  // =====================================================

  const [tooltip, setTooltip] = useState(null);


  function handleTooltipEnter(event) {

    if (!sidebarCollapsed) {
      return;
    }

    const label = event.currentTarget.dataset.tooltip;

    if (!label) {
      return;
    }

    const rect = event.currentTarget.getBoundingClientRect();

    setTooltip({
      label,
      top: rect.top + rect.height / 2,
      // Menempel pas di sebelah kanan item yang di-hover (bukan
      // angka tetap) -- supaya tetap presisi walau lebar sidebar
      // atau padding-nya suatu saat berubah.
      left: rect.right + 6,
    });
  }


  function handleTooltipLeave() {
    setTooltip(null);
  }


  return (
    <>

      {/* =================================================
          OVERLAY — cuma render saat drawer mobile terbuka.
          Tap di luar area sidebar (di bagian gelap ini) akan
          menutup menu, mirip pola drawer pada umumnya.
          ================================================= */}

      {mobileMenuOpen && (
        <button
          type="button"
          className="sidebar-overlay"
          aria-label="Tutup menu"
          onClick={closeMobileMenu}
        />
      )}

      <aside
        id="app-sidebar"
        className={`sidebar${mobileMenuOpen ? " sidebar-mobile-open" : ""}`}
      >

      {/* =================================================
          TOGGLE COLLAPSE (desktop saja -- disembunyikan di
          mobile lewat CSS, karena di layar sempit sidebar
          sudah pakai mode drawer terpisah, bukan collapse-ke-
          ikon).
          ================================================= */}

      <button
        type="button"
        className="sidebar-collapse-toggle"
        onClick={toggleSidebarCollapsed}
        aria-label={sidebarCollapsed ? "Perluas menu" : "Ciutkan menu"}
        aria-expanded={!sidebarCollapsed}
      >
        <IconChevronDown size={14} />
      </button>


      {/* =================================================
          LOGO
          ================================================= */}

      <div className="sidebar-logo">

        <div className="logo-icon" aria-hidden="true">
          <IconGraduationCap size={18} />
        </div>

        <div className="logo-text">

          <div className="logo-title">
            TKA Tryout
          </div>

          <div className="logo-subtitle">
            Tryout &amp; Latihan
          </div>

        </div>

      </div>


      {/* =================================================
          MENU
          ================================================= */}

      <nav className="sidebar-menu">


        {/* =================================================
            UTAMA
            ================================================= */}

        <div className="menu-section">
          UTAMA
        </div>


        {/* Dashboard */}

        <NavLink
          id="sidebar-dashboard-link"
          to={role === ROLES.DEMO_VIEWER ? "/demo/dashboard" : "/dashboard"}
          onClick={closeMobileMenu}
          className={menuClass}
          data-tooltip="Dashboard"
          onMouseEnter={handleTooltipEnter}
          onMouseLeave={handleTooltipLeave}
        >

          <span className="menu-icon">
            <IconHome />
          </span>

          <span>
            Dashboard
          </span>

        </NavLink>


        {/* =================================================
            ADMIN
            ================================================= */}

        {role === ROLES.ADMIN && (

          <>


            <div className="menu-section">
              ADMINISTRASI
            </div>


            {/* Data Master */}

            <NavLink
              to="/master"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Data Master"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >

              <span className="menu-icon">
                <IconUsers />
              </span>

              <span>
                Data Master
              </span>

            </NavLink>


            {/* Kelas & Penugasan */}

            <NavLink
              to="/kelas"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Kelas & Penugasan"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >
              <span className="menu-icon">
                <IconGraduationCap />
              </span>
              <span>Kelas &amp; Penugasan</span>
            </NavLink>


            {/* Bank Soal */}

            <NavLink
              to="/questions"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Bank Soal"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >

              <span className="menu-icon">
                <IconNotebook />
              </span>

              <span>
                Bank Soal
              </span>

            </NavLink>


            {/* Paket Tryout */}

            <NavLink
              to="/tryouts"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Paket Tryout"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >

              <span className="menu-icon">
                <IconClipboard />
              </span>

              <span>
                Paket Tryout
              </span>

            </NavLink>

            <NavLink
              to="/practices"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Latihan Siswa"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >
              <span className="menu-icon">
                <IconTarget />
              </span>
              <span>Latihan Siswa</span>
            </NavLink>


            {/* Katalog Publik */}

            <NavLink
              to="/app/katalog"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Katalog Publik"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >
              <span className="menu-icon">
                <IconBook />
              </span>
              <span>Katalog Publik</span>
            </NavLink>


            {/* Nilai */}

            <NavLink
              to="/admin/scores"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Nilai"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >

              <span className="menu-icon">
                <IconBarChart />
              </span>

              <span>
                Nilai
              </span>

            </NavLink>


            {/* Laporan */}

            <NavLink
              to="/admin/reports"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Laporan"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >

              <span className="menu-icon">
                <IconTrendingUp />
              </span>

              <span>
                Laporan
              </span>

            </NavLink>


            {/* =================================================
                SISTEM
                ================================================= */}

            <div className="menu-section">
              SISTEM
            </div>


            {/* Organisasi */}

            <NavLink
              to="/organisasi"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Organisasi"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >
              <span className="menu-icon">
                <IconUsers />
              </span>
              <span>Organisasi</span>
            </NavLink>


            {/* Pengaturan */}

            <NavLink
              to="/admin/settings"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Pengaturan"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >

              <span className="menu-icon">
                <IconSettings />
              </span>

              <span>
                Pengaturan
              </span>

            </NavLink>


          </>

        )}

        {role === ROLES.DEMO_VIEWER && (
          <>
            <div className="menu-section">MODE DEMO</div>
            {[
              ["/demo/dashboard", "Dashboard", IconHome],
              ["/demo/questions", "Bank Soal", IconNotebook],
              ["/demo/tryouts", "Paket Tryout", IconClipboard],
              ["/demo/students", "Data Siswa", IconGraduationCap],
              ["/demo/teachers", "Data Guru", IconUser],
              ["/demo/scores", "Nilai", IconBarChart],
              ["/demo/reports", "Laporan", IconTrendingUp],
              ["/demo/practices", "Latihan Siswa", IconTarget],
            ].map(([path, label, Icon]) => (
              <NavLink
                key={path}
                to={path}
                onClick={closeMobileMenu}
                className={menuClass}
                data-tooltip={label}
                onMouseEnter={handleTooltipEnter}
                onMouseLeave={handleTooltipLeave}
              >
                <span className="menu-icon"><Icon /></span>
                <span>{label}</span>
              </NavLink>
            ))}
          </>
        )}


        {/* =================================================
            GURU
            ================================================= */}

        {role === ROLES.GURU && (

          <>


            <div className="menu-section">
              AKADEMIK
            </div>


            {/* Mata Pelajaran */}

            <NavLink
              to="/subjects"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Mata Pelajaran"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >

              <span className="menu-icon">
                <IconBook />
              </span>

              <span>
                Mata Pelajaran
              </span>

            </NavLink>


            {/* Bank Soal */}

            <NavLink
              to="/questions"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Bank Soal"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >

              <span className="menu-icon">
                <IconNotebook />
              </span>

              <span>
                Bank Soal
              </span>

            </NavLink>


            {/* Paket Tryout */}

            <NavLink
              to="/tryouts"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Paket Tryout"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >

              <span className="menu-icon">
                <IconClipboard />
              </span>

              <span>
                Paket Tryout
              </span>

            </NavLink>

            <NavLink
              to="/practices"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Latihan Siswa"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >
              <span className="menu-icon">
                <IconTarget />
              </span>
              <span>Latihan Siswa</span>
            </NavLink>


            {/* Katalog Publik */}

            <NavLink
              to="/app/katalog"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Katalog Publik"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >
              <span className="menu-icon">
                <IconBook />
              </span>
              <span>Katalog Publik</span>
            </NavLink>


            {/* Kelas & Penugasan */}

            <NavLink
              to="/kelas"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Kelas & Penugasan"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >
              <span className="menu-icon">
                <IconGraduationCap />
              </span>
              <span>Kelas &amp; Penugasan</span>
            </NavLink>


            {/* Peserta */}

            <NavLink
              to="/teacher/students"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Peserta"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >

              <span className="menu-icon">
                <IconGraduationCap />
              </span>

              <span>
                Peserta
              </span>

            </NavLink>


            {/* Nilai */}

            <NavLink
              to="/teacher/scores"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Nilai"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >

              <span className="menu-icon">
                <IconBarChart />
              </span>

              <span>
                Nilai
              </span>

            </NavLink>


            {/* Laporan */}

            <NavLink
              to="/teacher/reports"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Laporan"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >

              <span className="menu-icon">
                <IconTrendingUp />
              </span>

              <span>
                Laporan
              </span>

            </NavLink>


            {/* =================================================
                AKUN
                ================================================= */}

            <div className="menu-section">
              AKUN
            </div>


            {/* Organisasi */}

            <NavLink
              to="/organisasi"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Organisasi"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >
              <span className="menu-icon">
                <IconUsers />
              </span>
              <span>Organisasi</span>
            </NavLink>


            {/* Profil */}

            <NavLink
              to="/teacher/profile"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Profil"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >

              <span className="menu-icon">
                <IconUser />
              </span>

              <span>
                Profil
              </span>

            </NavLink>


          </>

        )}


        {/* =================================================
            SISWA
            ================================================= */}

        {role === ROLES.SISWA && (

          <>


            <div className="menu-section">
              PEMBELAJARAN
            </div>


            {/* Daftar Tryout */}

            <NavLink
              to="/student/tryouts"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Daftar Tryout"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >
              <span className="menu-icon">
                <IconClipboard size={19} />
              </span>
              <span>
                Daftar Tryout
              </span>
            </NavLink>

            <NavLink
              to="/student/practices"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Latihan"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >
              <span className="menu-icon">
                <IconTarget size={19} />
              </span>
              <span>Latihan</span>
            </NavLink>


            {/* Katalog Publik */}

            <NavLink
              to="/app/katalog"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Katalog Publik"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >
              <span className="menu-icon">
                <IconBook />
              </span>
              <span>Katalog Publik</span>
            </NavLink>
            
            
            {/* Riwayat & Hasil Tryout */}

            <NavLink
              to="/student/history"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Riwayat & Hasil"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >

              <span className="menu-icon">
                <IconBarChart />
              </span>

              <span>
                Riwayat &amp; Hasil
              </span>

            </NavLink>


            {/* =================================================
                AKUN
                ================================================= */}

            <div className="menu-section">
              AKUN
            </div>


            {/* Organisasi */}

            <NavLink
              to="/organisasi"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Organisasi"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >
              <span className="menu-icon">
                <IconUsers />
              </span>
              <span>Organisasi</span>
            </NavLink>


            {/* Profil */}

            <NavLink
              to="/student/profile"
              onClick={closeMobileMenu}
              className={menuClass}
              data-tooltip="Profil"
              onMouseEnter={handleTooltipEnter}
              onMouseLeave={handleTooltipLeave}
            >

              <span className="menu-icon">
                <IconUser />
              </span>

              <span>
                Profil
              </span>

            </NavLink>


          </>

        )}

      </nav>


      {/* =================================================
          USER + LOGOUT
          ================================================= */}

      <div className="sidebar-bottom">


        <div className="sidebar-user">


          <div className="user-avatar">

            {user?.full_name
              ?.charAt(0)
              ?.toUpperCase()}

          </div>


          <div className="sidebar-user-info">

            <div className="sidebar-user-name">

              {user?.full_name}

            </div>


            <div className="sidebar-user-role">

                {user?.role === ROLES.DEMO_VIEWER ? "Demo — hanya melihat" : user?.role}

            </div>

          </div>


        </div>


        {/* Logout */}

        <button
          type="button"
          className="sidebar-logout"
          data-tooltip="Logout"
          onMouseEnter={handleTooltipEnter}
          onMouseLeave={handleTooltipLeave}
          onClick={() => {
            closeMobileMenu();
            logout();
          }}
        >

          <span style={{ display: "flex" }}>
            <IconLogOut size={16} />
          </span>

          <span className="sidebar-logout-text">
            Logout
          </span>

        </button>


      </div>


      {/* Tooltip mengambang -- lihat catatan di handleTooltipEnter
          di atas kenapa ini dirender di sini (bukan lewat CSS
          ::after di tiap item). */}

      {sidebarCollapsed && tooltip && (
        <div
          className="sidebar-floating-tooltip"
          style={{ top: tooltip.top, left: tooltip.left }}
        >
          {tooltip.label}
        </div>
      )}


    </aside>

    </>
  );
}


export default Sidebar;
