import { useState } from "react";
import toast from "react-hot-toast";
import { useAuth } from "../auth/AuthContext";
import { ROLES } from "../constants/roles";
import { POJOKBERKAH_LINKS } from "../constants/pojokberkahLinks";
import { resendVerification } from "../services/api";

function EmailVerificationBanner() {
  const { user } = useAuth();
  const [sending, setSending] = useState(false);

  if (
    !user ||
    !user.email ||
    user.email_verified_at ||
    user.role === ROLES.DEMO_VIEWER
  ) {
    return null;
  }

  const handleResend = async () => {
    setSending(true);
    try {
      const res = await resendVerification(user.email);
      toast.success(res?.message || "Tautan verifikasi baru telah dikirim ke email Anda.");
    } catch (err) {
      toast.error(err.message || "Gagal mengirim ulang email verifikasi.");
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="email-verify-banner" role="status">
      <div className="email-verify-banner-text">
        <strong>Email belum diverifikasi ({user.email}).</strong> Verifikasi email
        diperlukan sebelum memulai tryout atau latihan.{" "}
        <a
          href={POJOKBERKAH_LINKS.helpVerifyEmail}
          target="_blank"
          rel="noopener noreferrer"
        >
          Panduan verifikasi
        </a>
      </div>
      <button
        type="button"
        className="email-verify-banner-btn"
        onClick={handleResend}
        disabled={sending}
      >
        {sending ? "Mengirim..." : "Kirim Ulang Verifikasi"}
      </button>
    </div>
  );
}

export default EmailVerificationBanner;
