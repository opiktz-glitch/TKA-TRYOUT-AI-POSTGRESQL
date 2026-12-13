import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import toast from "react-hot-toast";
import { useAuth } from "../auth/AuthContext";
import { ROLES } from "../constants/roles";
import {
  approveJoinRequest,
  approveOrgApplication,
  approvePublicRequest,
  createOrgInvite,
  createOrganization,
  getModerationOrgApplications,
  getMyOrganization,
  getOrgInvites,
  getOrgJoinRequests,
  getOrgMembers,
  getOrganizations,
  getPublicModerationRequests,
  joinOrganizationByCode,
  leaveOrganization,
  rejectJoinRequest,
  rejectOrgApplication,
  rejectPublicRequest,
  resetOrgMemberPassword,
  revokeOrgInvite,
  rotateMyOrganizationCode,
  rotateOrganizationCode,
  updateMyOrganization,
  updateOrgMember,
  updateOrganization,
} from "../services/api";
import {
  OrgAllOrgsPanel,
  OrgModerationPanel,
  OrgPublicModPanel,
} from "../components/organization/OrgSuperAdminPanels";
import {
  OrgInvitesPanel,
  OrgMembersPanel,
  OrgOverviewPanel,
} from "../components/organization/OrgStaffPanels";
import { OrgMembershipPanel } from "../components/organization/OrgMembershipPanel";
import { OrgActionModals } from "../components/organization/OrgActionModals";
import { formatOrgType, formatRoleLabel } from "../utils/orgLabels";
import "./OrganizationManagement.css";

function OrganizationManagement() {
  const { user, refreshUser } = useAuth();
  const isSuper = Boolean(user?.is_super_admin);
  const isAdmin = user?.role === ROLES.ADMIN;
  const isStaff = isAdmin || user?.role === ROLES.GURU;

  const defaultTab = isSuper ? "moderation" : isStaff ? "overview" : "membership";
  const [activeTab, setActiveTab] = useState(defaultTab);

  const [myOrg, setMyOrg] = useState(null);
  const [joinRequests, setJoinRequests] = useState([]);
  const [invites, setInvites] = useState([]);
  const [members, setMembers] = useState([]);
  const [allOrgs, setAllOrgs] = useState([]);
  const [orgApps, setOrgApps] = useState([]);
  const [publicReqs, setPublicReqs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busyKey, setBusyKey] = useState("");

  const [joinCodeInput, setJoinCodeInput] = useState("");
  const [inviteRole, setInviteRole] = useState(ROLES.SISWA);
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteMaxUses, setInviteMaxUses] = useState(1);
  const [latestInviteUrl, setLatestInviteUrl] = useState("");
  const [newOrgName, setNewOrgName] = useState("");
  const [newOrgType, setNewOrgType] = useState("SCHOOL");

  const [rejectModal, setRejectModal] = useState(null);
  const [quotaModalOrg, setQuotaModalOrg] = useState(null);
  const [resetPwdMember, setResetPwdMember] = useState(null);
  const [confirmModal, setConfirmModal] = useState(null);

  const fetchAllOrgState = useCallback(async () => {
    const orgData = await getMyOrganization();
    const nextState = {
      myOrg: orgData,
      joinRequests: [],
      invites: [],
      members: [],
      allOrgs: [],
      orgApps: [],
      publicReqs: [],
    };

    if (isStaff) {
      const jr = await getOrgJoinRequests("PENDING");
      nextState.joinRequests = Array.isArray(jr) ? jr : [];
    }
    if (isAdmin) {
      const [invRows, memRows] = await Promise.all([
        getOrgInvites(),
        getOrgMembers(),
      ]);
      nextState.invites = Array.isArray(invRows) ? invRows : [];
      nextState.members = Array.isArray(memRows) ? memRows : [];
    }
    if (isSuper) {
      const [orgs, apps, pubReqs] = await Promise.all([
        getOrganizations(),
        getModerationOrgApplications("PENDING"),
        getPublicModerationRequests("PENDING"),
      ]);
      nextState.allOrgs = Array.isArray(orgs) ? orgs : [];
      nextState.orgApps = Array.isArray(apps) ? apps : [];
      nextState.publicReqs = Array.isArray(pubReqs) ? pubReqs : [];
    }
    return nextState;
  }, [isAdmin, isStaff, isSuper]);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const next = await fetchAllOrgState();
      setMyOrg(next.myOrg);
      setJoinRequests(next.joinRequests);
      setInvites(next.invites);
      setMembers(next.members);
      setAllOrgs(next.allOrgs);
      setOrgApps(next.orgApps);
      setPublicReqs(next.publicReqs);
    } catch (err) {
      toast.error(err.message || "Gagal memuat data organisasi.");
    } finally {
      setLoading(false);
    }
  }, [fetchAllOrgState]);

  useEffect(() => {
    let active = true;
    fetchAllOrgState()
      .then((next) => {
        if (!active) return;
        setMyOrg(next.myOrg);
        setJoinRequests(next.joinRequests);
        setInvites(next.invites);
        setMembers(next.members);
        setAllOrgs(next.allOrgs);
        setOrgApps(next.orgApps);
        setPublicReqs(next.publicReqs);
      })
      .catch((err) => {
        if (active) toast.error(err.message || "Gagal memuat data organisasi.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [fetchAllOrgState]);

  const runAction = async (key, action, fallbackError) => {
    if (busyKey) return;
    setBusyKey(key);
    try {
      await action();
    } catch (err) {
      toast.error(err.message || fallbackError);
    } finally {
      setBusyKey("");
    }
  };

  const handleJoinByCode = (e) => {
    e.preventDefault();
    if (!joinCodeInput.trim()) return;
    runAction(
      "join-code",
      async () => {
        const joinRes = await joinOrganizationByCode(joinCodeInput.trim());
        toast.success(
          joinRes?.status === "JOINED"
            ? `Berhasil bergabung ke ${joinRes.organization_name}.`
            : `Permintaan gabung ke ${joinRes.organization_name} telah dikirim.`
        );
        setJoinCodeInput("");
        await refreshUser();
        await loadData();
      },
      "Kode gabung tidak valid."
    );
  };

  const handleCreateInvite = (e) => {
    e.preventDefault();
    runAction(
      "create-invite",
      async () => {
        const inviteRes = await createOrgInvite({
          role: inviteRole,
          invited_email: inviteEmail.trim() || null,
          max_uses: inviteRole === ROLES.GURU ? 1 : Number(inviteMaxUses) || 1,
        });
        setLatestInviteUrl(inviteRes?.invite_url || "");
        setInviteEmail("");
        toast.success("Undangan berhasil dibuat.");
        await loadData();
      },
      "Gagal membuat undangan."
    );
  };

  const handleCreateOrgSuper = (e) => {
    e.preventDefault();
    if (newOrgName.trim().length < 2) return;
    runAction(
      "create-org",
      async () => {
        await createOrganization({ name: newOrgName.trim(), org_type: newOrgType });
        toast.success("Organisasi baru berhasil dibuat.");
        setNewOrgName("");
        await loadData();
      },
      "Gagal membuat organisasi."
    );
  };

  const handleSubmitReject = (reason, resetInput) => {
    if (!rejectModal || reason.length < 3) {
      toast.error("Alasan penolakan minimal 3 karakter.");
      return;
    }
    runAction(
      "submit-reject",
      async () => {
        if (rejectModal.kind === "org_app") {
          await rejectOrgApplication(rejectModal.id, reason);
          toast.success("Pengajuan organisasi ditolak.");
        } else {
          await rejectPublicRequest(rejectModal.id, reason);
          toast.success("Pengajuan konten publik ditolak.");
        }
        resetInput();
        setRejectModal(null);
        await loadData();
      },
      "Gagal mengirim penolakan."
    );
  };

  const handleSubmitQuota = (rawLimit) => {
    const parsed = Number(rawLimit);
    if (!quotaModalOrg || !Number.isInteger(parsed) || parsed < 0) {
      toast.error("Masukkan angka bulat minimal 0.");
      return;
    }
    runAction(
      "update-quota",
      async () => {
        await updateOrganization(quotaModalOrg.id, { ai_daily_limit: parsed });
        toast.success("Kuota AI harian diperbarui.");
        setQuotaModalOrg(null);
        await loadData();
      },
      "Gagal memperbarui kuota AI."
    );
  };

  const handleSubmitResetPwd = (password, resetInput) => {
    if (!resetPwdMember || password.length < 8) {
      toast.error("Kata sandi sementara minimal 8 karakter.");
      return;
    }
    runAction(
      "reset-pwd",
      async () => {
        await resetOrgMemberPassword(resetPwdMember.id, password);
        toast.success("Kata sandi anggota berhasil direset.");
        resetInput();
        setResetPwdMember(null);
      },
      "Gagal mereset kata sandi."
    );
  };

  return (
    <div className="org-page">
      <div className="page-header">
        <div>
          <h1>Organisasi &amp; Keanggotaan</h1>
          <p className="page-subtitle">
            {myOrg
              ? `Organisasi aktif: ${myOrg.name} (${formatOrgType(myOrg.org_type)})`
              : "Kelola organisasi, keanggotaan, kode gabung, dan undangan."}
          </p>
        </div>
        {myOrg?.org_type === "PLATFORM" && !isSuper && (
          <Link to="/daftar-organisasi" className="primary-button">
            Daftarkan Sekolah / Lembaga
          </Link>
        )}
      </div>

      <div className="org-tabs" role="tablist">
        {isSuper && (
          <button
            type="button"
            className={`org-tab-btn ${activeTab === "moderation" ? "active" : ""}`}
            onClick={() => setActiveTab("moderation")}
          >
            Antrean Pengajuan ({orgApps.length})
          </button>
        )}
        {isSuper && (
          <button
            type="button"
            className={`org-tab-btn ${activeTab === "all_orgs" ? "active" : ""}`}
            onClick={() => setActiveTab("all_orgs")}
          >
            Semua Organisasi ({allOrgs.length})
          </button>
        )}
        {isSuper && (
          <button
            type="button"
            className={`org-tab-btn ${activeTab === "public_mod" ? "active" : ""}`}
            onClick={() => setActiveTab("public_mod")}
          >
            Moderasi Konten ({publicReqs.length})
          </button>
        )}
        {isStaff && (
          <button
            type="button"
            className={`org-tab-btn ${activeTab === "overview" ? "active" : ""}`}
            onClick={() => setActiveTab("overview")}
          >
            Pengaturan &amp; Gabung ({joinRequests.length})
          </button>
        )}
        {isAdmin && (
          <button
            type="button"
            className={`org-tab-btn ${activeTab === "invites" ? "active" : ""}`}
            onClick={() => setActiveTab("invites")}
          >
            Undangan ({invites.length})
          </button>
        )}
        {isAdmin && (
          <button
            type="button"
            className={`org-tab-btn ${activeTab === "members" ? "active" : ""}`}
            onClick={() => setActiveTab("members")}
          >
            Anggota ({members.length})
          </button>
        )}
        {!isSuper && (
          <button
            type="button"
            className={`org-tab-btn ${activeTab === "membership" ? "active" : ""}`}
            onClick={() => setActiveTab("membership")}
          >
            Status Keanggotaan
          </button>
        )}
      </div>

      {loading ? (
        <div className="dashboard-card org-card">Memuat data organisasi...</div>
      ) : (
        <>
          {activeTab === "moderation" && isSuper && (
            <OrgModerationPanel
              orgApps={orgApps}
              busyKey={busyKey}
              onApproveApp={(appRow) =>
                runAction(
                  `approve-app-${appRow.id}`,
                  async () => {
                    await approveOrgApplication(appRow.id);
                    toast.success(
                      `Organisasi ${appRow.org_name} disetujui dan diaktifkan.`
                    );
                    await loadData();
                  },
                  "Gagal menyetujui pengajuan."
                )
              }
              onOpenRejectApp={(appRow) =>
                setRejectModal({
                  kind: "org_app",
                  id: appRow.id,
                  title: "Tolak Pengajuan Organisasi",
                  subtitle: appRow.org_name,
                })
              }
            />
          )}

          {activeTab === "all_orgs" && isSuper && (
            <OrgAllOrgsPanel
              allOrgs={allOrgs}
              newOrgName={newOrgName}
              newOrgType={newOrgType}
              busyKey={busyKey}
              onNewOrgNameChange={setNewOrgName}
              onNewOrgTypeChange={setNewOrgType}
              onCreateOrg={handleCreateOrgSuper}
              onOpenQuotaModal={setQuotaModalOrg}
              onToggleOrgActive={(org) =>
                runAction(
                  `toggle-org-${org.id}`,
                  async () => {
                    await updateOrganization(org.id, { is_active: !org.is_active });
                    toast.success("Status organisasi diperbarui.");
                    await loadData();
                  },
                  "Gagal mengubah status organisasi."
                )
              }
              onRotateOrgCode={(org) =>
                runAction(
                  `rotate-org-${org.id}`,
                  async () => {
                    await rotateOrganizationCode(org.id);
                    toast.success("Kode gabung organisasi dirotasi.");
                    await loadData();
                  },
                  "Gagal merotasi kode gabung."
                )
              }
            />
          )}

          {activeTab === "public_mod" && isSuper && (
            <OrgPublicModPanel
              publicReqs={publicReqs}
              busyKey={busyKey}
              onApprovePublicReq={(pr) =>
                runAction(
                  `approve-pub-${pr.id}`,
                  async () => {
                    await approvePublicRequest(pr.id);
                    toast.success("Konten disetujui tampil di katalog publik.");
                    await loadData();
                  },
                  "Gagal menyetujui konten publik."
                )
              }
              onOpenRejectPublicReq={(pr) =>
                setRejectModal({
                  kind: "public_content",
                  id: pr.id,
                  title: "Tolak Pengajuan Konten Publik",
                  subtitle: pr.title,
                })
              }
            />
          )}

          {activeTab === "overview" && isStaff && myOrg && (
            <OrgOverviewPanel
              myOrg={myOrg}
              isAdmin={isAdmin}
              joinRequests={joinRequests}
              busyKey={busyKey}
              onRequestRotateCode={() =>
                setConfirmModal({
                  title: "Rotasi Kode Gabung",
                  message:
                    "Kode gabung lama tidak akan berlaku lagi setelah dirotasi.",
                  confirmLabel: "Ya, Rotasi Kode",
                  onConfirm: () =>
                    runAction(
                      "rotate-my-code",
                      async () => {
                        const updated = await rotateMyOrganizationCode();
                        setMyOrg(updated);
                        setConfirmModal(null);
                        toast.success("Kode gabung diperbarui.");
                      },
                      "Gagal merotasi kode gabung."
                    ),
                })
              }
              onChangeJoinPolicy={(policy) =>
                runAction(
                  "join-policy",
                  async () => {
                    const updated = await updateMyOrganization({
                      join_policy: policy,
                    });
                    setMyOrg(updated);
                    toast.success("Kebijakan gabung diperbarui.");
                  },
                  "Gagal memperbarui kebijakan gabung."
                )
              }
              onApproveJoinRequest={(reqId) =>
                runAction(
                  `approve-jr-${reqId}`,
                  async () => {
                    await approveJoinRequest(reqId);
                    toast.success("Permintaan gabung disetujui.");
                    await loadData();
                  },
                  "Gagal menyetujui permintaan gabung."
                )
              }
              onRejectJoinRequest={(reqId) =>
                runAction(
                  `reject-jr-${reqId}`,
                  async () => {
                    await rejectJoinRequest(reqId);
                    toast.success("Permintaan gabung ditolak.");
                    await loadData();
                  },
                  "Gagal menolak permintaan gabung."
                )
              }
            />
          )}

          {activeTab === "invites" && isAdmin && (
            <OrgInvitesPanel
              invites={invites}
              inviteRole={inviteRole}
              inviteEmail={inviteEmail}
              inviteMaxUses={inviteMaxUses}
              latestInviteUrl={latestInviteUrl}
              busyKey={busyKey}
              onInviteRoleChange={setInviteRole}
              onInviteEmailChange={setInviteEmail}
              onInviteMaxUsesChange={setInviteMaxUses}
              onCreateInvite={handleCreateInvite}
              onRevokeInvite={(invId) =>
                runAction(
                  `revoke-inv-${invId}`,
                  async () => {
                    await revokeOrgInvite(invId);
                    toast.success("Undangan dicabut.");
                    await loadData();
                  },
                  "Gagal mencabut undangan."
                )
              }
            />
          )}

          {activeTab === "members" && isAdmin && (
            <OrgMembersPanel
              members={members}
              busyKey={busyKey}
              onChangeMemberRole={(member, role) =>
                runAction(
                  `role-${member.id}`,
                  async () => {
                    await updateOrgMember(member.id, { role });
                    toast.success(
                      `Peran ${member.full_name || member.username} diubah menjadi ${formatRoleLabel(role)}.`
                    );
                    await loadData();
                  },
                  "Gagal mengubah peran."
                )
              }
              onToggleMemberActive={(member) =>
                runAction(
                  `toggle-member-${member.id}`,
                  async () => {
                    await updateOrgMember(member.id, {
                      is_active: !member.is_active,
                    });
                    toast.success("Status anggota diperbarui.");
                    await loadData();
                  },
                  "Gagal mengubah status anggota."
                )
              }
              onOpenResetPwdModal={setResetPwdMember}
            />
          )}

          {activeTab === "membership" && !isSuper && myOrg && (
            <OrgMembershipPanel
              myOrg={myOrg}
              joinCodeInput={joinCodeInput}
              busyKey={busyKey}
              onJoinCodeChange={setJoinCodeInput}
              onJoinByCode={handleJoinByCode}
              onRequestLeaveOrg={() =>
                setConfirmModal({
                  title: "Keluar dari Organisasi",
                  message:
                    "Anda akan keluar dari organisasi ini dan kembali menjadi peserta umum Platform.",
                  confirmLabel: "Ya, Keluar",
                  onConfirm: () =>
                    runAction(
                      "leave-org",
                      async () => {
                        await leaveOrganization();
                        setConfirmModal(null);
                        toast.success("Anda telah kembali ke akun umum Platform.");
                        await refreshUser();
                        await loadData();
                      },
                      "Gagal keluar organisasi."
                    ),
                })
              }
            />
          )}
        </>
      )}

      <OrgActionModals
        rejectModal={rejectModal}
        quotaModalOrg={quotaModalOrg}
        resetPwdMember={resetPwdMember}
        confirmModal={confirmModal}
        busyKey={busyKey}
        onCloseReject={() => setRejectModal(null)}
        onSubmitReject={handleSubmitReject}
        onCloseQuota={() => setQuotaModalOrg(null)}
        onSubmitQuota={handleSubmitQuota}
        onCloseResetPwd={() => setResetPwdMember(null)}
        onSubmitResetPwd={handleSubmitResetPwd}
        onCloseConfirm={() => setConfirmModal(null)}
        onSubmitConfirm={() => confirmModal?.onConfirm?.()}
      />
    </div>
  );
}

export default OrganizationManagement;
