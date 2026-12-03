import { useSearchParams } from "react-router-dom";
import UserManagement from "./UserManagement";
import SubjectManagement from "./SubjectManagement";
import StudentManagement from "./StudentManagement";
import TeacherManagement from "./TeacherManagement";
import "../components/settings/settings.css";

const TABS = [
  { key: "users", label: "Kelola User" },
  { key: "subjects", label: "Mata Pelajaran" },
  { key: "students", label: "Data Siswa" },
  { key: "teachers", label: "Data Guru" },
];

function MasterData() {
  const [searchParams, setSearchParams] = useSearchParams();
  const tabParam = searchParams.get("tab");
  const activeTab = TABS.some((tab) => tab.key === tabParam) ? tabParam : "users";

  function handleTabChange(tabKey) {
    setSearchParams(tabKey === "users" ? {} : { tab: tabKey });
  }

  return (
    <>
      <div className="page-header">
        <div>
          <h1>Data Master</h1>
          <p>Kelola akun pengguna, mata pelajaran, data siswa, dan data guru dalam satu tempat</p>
        </div>
      </div>

      <div className="settings-tabs-sticky">
        <div className="settings-tabs" role="tablist" aria-label="Menu Data Master">
          {TABS.map((tab) => {
            const isActive = activeTab === tab.key;

            return (
              <button
                key={tab.key}
                type="button"
                role="tab"
                aria-selected={isActive}
                className={`settings-tab${isActive ? " is-active" : ""}`}
                onClick={() => handleTabChange(tab.key)}
              >
                {tab.label}
              </button>
            );
          })}
        </div>
      </div>

      <div role="tabpanel">
        {activeTab === "users" && <UserManagement />}
        {activeTab === "subjects" && <SubjectManagement />}
        {activeTab === "students" && <StudentManagement />}
        {activeTab === "teachers" && <TeacherManagement />}
      </div>
    </>
  );
}

export default MasterData;
