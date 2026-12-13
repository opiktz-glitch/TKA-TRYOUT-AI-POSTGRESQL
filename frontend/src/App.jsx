import { BrowserRouter, Routes, Route, Navigate, useLocation } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import { UIProvider } from "./context/UIContext";
import { ROLES } from "./constants/roles";
import { getSafeNextPath } from "./utils/safeNext";

// App.css HARUS diimpor sebelum halaman/komponen: file CSS milik komponen
// (mis. components/TryoutWizard.css, ScoreTable.css, settings/settings.css)
// dimuat setelahnya, jadi urutan cascade-nya sama seperti saat CSS-nya
// masih berada di paling bawah App.css.
import "./App.css";

import { lazy, Suspense } from "react";

import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";

// Code Splitting via React.lazy untuk optimasi load time halaman sekunder
const MasterData = lazy(() => import("./pages/MasterData"));
const AdminScores = lazy(() => import("./pages/AdminScores"));
const AdminReport = lazy(() => import("./pages/AdminReport"));
const AdminSettings = lazy(() => import("./pages/AdminSettings"));


const ChangePassword = lazy(() => import("./pages/ChangePassword"));
const SubjectManagement = lazy(() => import("./pages/SubjectManagement"));
const QuestionManagement = lazy(() => import("./pages/QuestionManagement"));
const TryoutManagement = lazy(() => import("./pages/TryoutManagement"));
const TeacherScores = lazy(() => import("./pages/TeacherScores"));
const TeacherReport = lazy(() => import("./pages/TeacherReport"));
const TeacherStudents = lazy(() => import("./pages/TeacherStudents"));
const TeacherProfile = lazy(() => import("./pages/TeacherProfile"));
const StudentTryoutList = lazy(() => import("./pages/StudentTryoutList"));
const StudentHistory = lazy(() => import("./pages/StudentHistory"));
const StudentProfile = lazy(() => import("./pages/StudentProfile"));
const StudentTryoutAttempt = lazy(() => import("./pages/StudentTryoutAttempt"));
const PracticeManagement = lazy(() => import("./pages/PracticeManagement"));
const StudentPractices = lazy(() => import("./pages/StudentPractices"));
const StudentPracticeAttempt = lazy(() => import("./pages/StudentPracticeAttempt"));
const DemoViewerPage = lazy(() => import("./pages/DemoViewerPage"));
const RegisterPage = lazy(() => import("./pages/RegisterPage"));
const ForgotPasswordPage = lazy(() => import("./pages/ForgotPasswordPage"));
const ResetPasswordPage = lazy(() => import("./pages/ResetPasswordPage"));
const VerifyEmailPage = lazy(() => import("./pages/VerifyEmailPage"));
const HelpPage = lazy(() =>
  import("./pages/PublicInfoPages").then((m) => ({ default: m.HelpPage }))
);
const TermsPage = lazy(() =>
  import("./pages/PublicInfoPages").then((m) => ({ default: m.TermsPage }))
);
const PrivacyPage = lazy(() =>
  import("./pages/PublicInfoPages").then((m) => ({ default: m.PrivacyPage }))
);
const OrgApplyPage = lazy(() => import("./pages/OrgApplyPage"));
const AcceptInvitePage = lazy(() => import("./pages/AcceptInvitePage"));
const OrganizationManagement = lazy(() =>
  import("./pages/OrganizationManagement")
);
const ClassManagement = lazy(() => import("./pages/ClassManagement"));
const PublicCatalogPage = lazy(() => import("./pages/PublicCatalogPage"));

import Layout from "./components/Layout";



// =====================================================
// PROTECTED ROUTE
// Melindungi halaman yang membutuhkan login
// sekaligus membatasi akses berdasarkan role.
// =====================================================
function ProtectedRoute({ children, allowedRoles = [] }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  // Masih mengecek token / user
  if (loading) {
    return (
      <div className="loading-screen">
        Loading...
      </div>
    );
  }

  // Belum login
  if (!user) {
    const nextTarget = `${location.pathname}${location.search}${location.hash}`;
    const loginUrl =
      nextTarget && nextTarget !== "/" && nextTarget !== "/login"
        ? `/login?next=${encodeURIComponent(nextTarget)}`
        : "/login";
    return <Navigate to={loginUrl} replace />;
  }

  // Jika role dibatasi dan user tidak termasuk
  if (
    allowedRoles.length > 0 &&
    !allowedRoles.includes(user.role)
  ) {
    return (
      <Navigate
        to={user.role === ROLES.DEMO_VIEWER ? "/demo/dashboard" : "/dashboard"}
        replace
      />
    );
  }

  return children;
}


// =====================================================
// ROUTES
// =====================================================
function AppRoutes() {
  const { user } = useAuth();
  const location = useLocation();
  const homePath =
    user?.role === ROLES.DEMO_VIEWER ? "/demo/dashboard" : "/dashboard";
  const postLoginPath = getSafeNextPath(
    new URLSearchParams(location.search).get("next"),
    homePath
  );

  return (
    <Routes>
      <Route
        path="/register"
        element={user ? <Navigate to={postLoginPath} replace /> : <RegisterPage />}
      />
      <Route path="/lupa-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/verifikasi-email" element={<VerifyEmailPage />} />
      <Route path="/terima-undangan" element={<AcceptInvitePage />} />
      <Route path="/bantuan" element={<HelpPage />} />
      <Route path="/katalog" element={user ? <Navigate to="/app/katalog" replace /> : <PublicCatalogPage />} />
      <Route path="/syarat" element={<TermsPage />} />
      <Route path="/privasi" element={<PrivacyPage />} />

      {/* =================================================
          LOGIN
          Jika sudah login → Dashboard
          ================================================= */}
      <Route
        path="/login"
        element={
          user
            ? <Navigate to={postLoginPath} replace />
            : <Login />
        }
      />






      {/* =================================================
          BANK SOAL
          ADMIN + GURU
          ================================================= */}
      <Route
        path="/questions"
        element={
          <ProtectedRoute
            allowedRoles={[ROLES.ADMIN, ROLES.GURU]}
          >
            <QuestionManagement />
          </ProtectedRoute>
        }
      />


      {/* =================================================
          PAKET TRYOUT
          ADMIN + GURU
          ================================================= */}
      <Route
        path="/tryouts"
        element={
          <ProtectedRoute
            allowedRoles={[ROLES.ADMIN, ROLES.GURU]}
          >
            <TryoutManagement />
          </ProtectedRoute>
        }
      />

      {/* =================================================
          STUDENT TRYOUT ATTEMPT (pengerjaan soal)
          Hanya SISWA
          ================================================= */}
      <Route
        path="/student/attempt/:attemptId"
        element={
          <ProtectedRoute allowedRoles={[ROLES.SISWA]}>
            <StudentTryoutAttempt />
          </ProtectedRoute>
        }
      />


      {/* =================================================
          HALAMAN DENGAN LAYOUT BERSAMA (Sidebar + Header)
          Layout dipasang SEKALI sebagai route induk, jadi Sidebar &
          Header tidak di-mount ulang tiap pindah halaman antar route
          di grup ini. Halaman di dalamnya cukup me-render kontennya
          (jangan bungkus lagi dengan app-layout/Sidebar/Header).
          Pembatasan role tetap di ProtectedRoute masing-masing halaman.
          Halaman lain BELUM dimigrasi -- masih render layout sendiri.
          ================================================= */}
      <Route
        element={
          <ProtectedRoute>
            <Layout />
          </ProtectedRoute>
        }
      >

        <Route
          path="/demo/:module"
          element={
            <ProtectedRoute allowedRoles={[ROLES.DEMO_VIEWER]}>
              <DemoViewerPage />
            </ProtectedRoute>
          }
        />

        <Route
          path="/practices"
          element={
            <ProtectedRoute allowedRoles={[ROLES.ADMIN, ROLES.GURU]}>
              <PracticeManagement />
            </ProtectedRoute>
          }
        />

        <Route
          path="/student/practices"
          element={
            <ProtectedRoute allowedRoles={[ROLES.SISWA]}>
              <StudentPractices />
            </ProtectedRoute>
          }
        />

        <Route
          path="/student/practice-attempts/:attemptId"
          element={
            <ProtectedRoute allowedRoles={[ROLES.SISWA]}>
              <StudentPracticeAttempt />
            </ProtectedRoute>
          }
        />

        <Route
          path="/organisasi"
          element={
            <ProtectedRoute allowedRoles={[ROLES.ADMIN, ROLES.GURU, ROLES.SISWA]}>
              <OrganizationManagement />
            </ProtectedRoute>
          }
        />

        <Route
          path="/kelas"
          element={
            <ProtectedRoute allowedRoles={[ROLES.ADMIN, ROLES.GURU]}>
              <ClassManagement />
            </ProtectedRoute>
          }
        />

        <Route
          path="/app/katalog"
          element={
            <ProtectedRoute allowedRoles={[ROLES.ADMIN, ROLES.GURU, ROLES.SISWA]}>
              <PublicCatalogPage />
            </ProtectedRoute>
          }
        />

        <Route
          path="/daftar-organisasi"
          element={
            <ProtectedRoute allowedRoles={[ROLES.ADMIN, ROLES.GURU, ROLES.SISWA]}>
              <OrgApplyPage />
            </ProtectedRoute>
          }
        />

        {/* =================================================
            CHANGE PASSWORD
            Semua user yang sudah login
            ================================================= */}
        <Route
          path="/change-password"
          element={
            <ProtectedRoute allowedRoles={[ROLES.ADMIN, ROLES.GURU, ROLES.SISWA]}>
              <ChangePassword />
            </ProtectedRoute>
          }
        />

        {/* =================================================
            PESERTA (data siswa, read-only untuk guru)
            ADMIN + GURU
            ================================================= */}
        <Route
          path="/teacher/students"
          element={
            <ProtectedRoute
              allowedRoles={[ROLES.ADMIN, ROLES.GURU]}
            >
              <TeacherStudents />
            </ProtectedRoute>
          }
        />

        {/* =================================================
            NILAI (rekap skor tryout milik guru)
            ADMIN + GURU
            ================================================= */}
        <Route
          path="/teacher/scores"
          element={
            <ProtectedRoute
              allowedRoles={[ROLES.ADMIN, ROLES.GURU]}
            >
              <TeacherScores />
            </ProtectedRoute>
          }
        />

        {/* =================================================
            LAPORAN (analitik per tryout milik guru)
            ADMIN + GURU
            ================================================= */}
        <Route
          path="/teacher/reports"
          element={
            <ProtectedRoute
              allowedRoles={[ROLES.ADMIN, ROLES.GURU]}
            >
              <TeacherReport />
            </ProtectedRoute>
          }
        />

        {/* =================================================
            PENGATURAN (profil akun guru)
            Hanya GURU
            ================================================= */}
        <Route
          path="/teacher/profile"
          element={
            <ProtectedRoute allowedRoles={[ROLES.GURU]}>
              <TeacherProfile />
            </ProtectedRoute>
          }
        />

        {/* =================================================
            NILAI (rekap skor seluruh tryout)
            Hanya ADMIN
            ================================================= */}
        <Route
          path="/admin/scores"
          element={
            <ProtectedRoute allowedRoles={[ROLES.ADMIN]}>
              <AdminScores />
            </ProtectedRoute>
          }
        />

        {/* =================================================
            LAPORAN (analitik seluruh sistem)
            Hanya ADMIN
            ================================================= */}
        <Route
          path="/admin/reports"
          element={
            <ProtectedRoute allowedRoles={[ROLES.ADMIN]}>
              <AdminReport />
            </ProtectedRoute>
          }
        />

        {/* =================================================
            PROFIL SISWA
            Hanya SISWA
            ================================================= */}
        <Route
          path="/student/profile"
          element={
            <ProtectedRoute allowedRoles={[ROLES.SISWA]}>
              <StudentProfile />
            </ProtectedRoute>
          }
        />

        {/* =================================================
            STUDENT TRYOUT LIST
            Hanya SISWA
            ================================================= */}
        <Route
          path="/student/tryouts"
          element={
            <ProtectedRoute allowedRoles={[ROLES.SISWA]}>
              <StudentTryoutList />
            </ProtectedRoute>
          }
        />

        {/* =================================================
            MATA PELAJARAN
            ADMIN + GURU
            ================================================= */}
        <Route
          path="/subjects"
          element={
            <ProtectedRoute
              allowedRoles={[ROLES.ADMIN, ROLES.GURU]}
            >

              {user?.role === ROLES.ADMIN ? <Navigate to="/master?tab=subjects" replace /> : <SubjectManagement />}
            </ProtectedRoute>
          }
        />

        {/* =================================================
            DATA MASTER (User, Mapel, Siswa, Guru) — hanya ADMIN
            ================================================= */}
        <Route path="/master" element={<ProtectedRoute allowedRoles={[ROLES.ADMIN]}><MasterData /></ProtectedRoute>} />

        {/* =================================================
            PENGATURAN (profil akun admin)
            Hanya ADMIN
            ================================================= */}
        <Route
          path="/admin/settings"
          element={
            <ProtectedRoute allowedRoles={[ROLES.ADMIN]}>
              <AdminSettings />
            </ProtectedRoute>
          }
        />

        {/* =================================================
            USER MANAGEMENT
            Hanya ADMIN
            ================================================= */}
        <Route
          path="/users"
          element={
            <ProtectedRoute allowedRoles={[ROLES.ADMIN]}>
              <Navigate to="/master?tab=users" replace />
            </ProtectedRoute>
          }
        />

        {/* =================================================
            RIWAYAT & HASIL TRYOUT
            Hanya SISWA
            ================================================= */}
        <Route
          path="/student/history"
          element={
            <ProtectedRoute allowedRoles={[ROLES.SISWA]}>
              <StudentHistory />
            </ProtectedRoute>
          }
        />

        {/* =================================================
            DATA SISWA
            Hanya ADMIN
            ================================================= */}
        <Route
          path="/students"
          element={
            <ProtectedRoute allowedRoles={[ROLES.ADMIN]}>
              <Navigate to="/master?tab=students" replace />
            </ProtectedRoute>
          }
        />

        {/* =================================================
            DATA GURU
            Hanya ADMIN
            ================================================= */}
        <Route
          path="/teachers"
          element={
            <ProtectedRoute allowedRoles={[ROLES.ADMIN]}>
              <Navigate to="/master?tab=teachers" replace />
            </ProtectedRoute>
          }
        />

        {/* =================================================
            DASHBOARD
            Semua role yang sudah login boleh masuk
            ================================================= */}
        <Route
          path="/dashboard"
          element={
            <ProtectedRoute>
              {user?.role === ROLES.DEMO_VIEWER
                ? <Navigate to="/demo/dashboard" replace />
                : <Dashboard />}
            </ProtectedRoute>
          }
        />

      </Route>


      {/* =================================================
          ROOT
          ================================================= */}
      <Route
        path="/"
        element={
          <Navigate
            to={user ? homePath : "/login"}
            replace
          />
        }
      />


      {/* =================================================
          HALAMAN TIDAK DITEMUKAN
          ================================================= */}
      <Route
        path="*"
        element={
          <Navigate
            to={user ? homePath : "/login"}
            replace
          />
        }
      />

    </Routes>
  );
}


import { Toaster } from "react-hot-toast";

// =====================================================
// APP
// =====================================================
function App() {
  return (
    <BrowserRouter>

      <AuthProvider>

        <UIProvider>

          <Toaster
            position="top-center"
            toastOptions={{
              duration: 3000,
              style: {
                background: '#333',
                color: '#fff',
                fontSize: '14px',
                borderRadius: '8px',
                padding: '12px 16px',
              },
            }}
          />
          <Suspense fallback={<div className="loading-screen">Memuat halaman...</div>}>
            <AppRoutes />
          </Suspense>

        </UIProvider>

      </AuthProvider>

    </BrowserRouter>
  );
}


export default App;
