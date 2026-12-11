import SectionFrame from "@/components/section-frame";

const PAGES = {
  "/account/security": { title: "Password and security", text: "Change your password. Other devices are signed out when you do", workspace: false },
};

export default function AccountLayout({ children }: { children: React.ReactNode }) {
  return <SectionFrame pages={PAGES}>{children}</SectionFrame>;
}
