import { redirect } from "next/navigation";
import { createClient } from "@/lib/supabase/server";
import AppShell from "./app-shell";

export default async function AppPage() {
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    redirect("/login");
  }

  return <AppShell email={user.email ?? user.id} />;
}
