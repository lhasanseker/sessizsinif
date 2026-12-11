import { Link, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { EmptyState } from "./components/ui";
import ChangeLogPage from "./pages/ChangeLogPage";
import DashboardPage from "./pages/DashboardPage";
import EquipmentPage from "./pages/EquipmentPage";
import FloorPlanPage from "./pages/FloorPlanPage";
import MaintenancePage from "./pages/MaintenancePage";
import NotificationsPage from "./pages/NotificationsPage";
import ScenariosPage from "./pages/ScenariosPage";
import SchedulePage from "./pages/SchedulePage";

export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/floor-plan" element={<FloorPlanPage />} />
        <Route path="/schedule" element={<SchedulePage />} />
        <Route path="/maintenance" element={<MaintenancePage />} />
        <Route path="/equipment" element={<EquipmentPage />} />
        <Route path="/notifications" element={<NotificationsPage />} />
        <Route path="/changelog" element={<ChangeLogPage />} />
        <Route path="/scenarios" element={<ScenariosPage />} />
        <Route
          path="*"
          element={
            <EmptyState
              title="Sayfa bulunamadı"
              text="Aradığınız sayfa mevcut değil."
              icon={<Link to="/" className="text-indigo-600 underline">Gösterge paneline dön</Link>}
            />
          }
        />
      </Routes>
    </Layout>
  );
}
