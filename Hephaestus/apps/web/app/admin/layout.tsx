import SectionFrame from "@/components/section-frame";

const PAGES = {
  "/admin/members": { title: "Members", text: "Who can use this workspace and what each person can do" },
  "/admin/roles": { title: "Roles and permissions", text: "What each role can do in this workspace" },
  "/admin/products": { title: "Products", text: "Which Hephaestus products this deployment shows", workspace: false },
};

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return <SectionFrame pages={PAGES}>{children}</SectionFrame>;
}
