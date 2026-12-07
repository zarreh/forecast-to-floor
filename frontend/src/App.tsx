import { ChatPanel } from "@/components/chat/ChatPanel";
import { ChatProvider } from "@/components/chat/runtime";
import { Sidebar } from "@/components/layout/Sidebar";
import { Header } from "@/components/layout/Header";
import { ToastProvider } from "@/components/ui/toast";
import { RouterProvider, useRouter } from "@/lib/router";
import { ThemeProvider } from "@/lib/theme";
import { DataPage } from "@/pages/Data";
import { ForecastPage } from "@/pages/Forecast";
import { ModelLabPage } from "@/pages/ModelLab";
import { OverviewPage } from "@/pages/Overview";
import { StaffingPage } from "@/pages/Staffing";

function Page() {
  const { route } = useRouter();
  switch (route) {
    case "/forecast":
      return <ForecastPage />;
    case "/models":
      return <ModelLabPage />;
    case "/staffing":
      return <StaffingPage />;
    case "/data":
      return <DataPage />;
    default:
      return <OverviewPage />;
  }
}

function Shell() {
  return (
    <div className="flex h-dvh flex-col overflow-hidden">
      <Header />
      <div className="flex min-h-0 flex-1">
        <Sidebar />
        <main id="main" className="bg-background min-w-0 flex-1 overflow-y-auto">
          <Page />
        </main>
        <ChatPanel />
      </div>
    </div>
  );
}

export function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <RouterProvider>
          <ChatProvider>
            <Shell />
          </ChatProvider>
        </RouterProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}
