import { Navigate, Route, Routes } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { useAuth } from "./auth/AuthContext";
import AppLayout from "./layouts/AppLayout";
import Login from "./pages/Login";
import Overview from "./pages/Overview";
import Applications from "./pages/Applications";
import Incidents from "./pages/Incidents";
import IncidentDetail from "./pages/IncidentDetail";

export default function App() {
  const { authenticated, restoring } = useAuth();

  if (restoring) {
    return (
      <div className="flex h-full items-center justify-center text-slate-400">
        <Loader2 className="h-6 w-6 animate-spin" />
      </div>
    );
  }
  if (!authenticated) return <Login />;

  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<Overview />} />
        <Route path="applications" element={<Applications />} />
        <Route path="incidents" element={<Incidents />} />
        <Route path="incidents/:incidentId" element={<IncidentDetail />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
