import {
  BrowserRouter,
  Navigate,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import { I18nProvider } from "./i18n";
import { Layout } from "./components/Layout";
import { Loading } from "./components/ui";
import Login from "./pages/Login";
import Overview from "./pages/Overview";
import Models from "./pages/Models";
import Optimization from "./pages/Optimization";
import Backups from "./pages/Backups";
import LiveGate from "./pages/LiveGate";
import LiveDashboard from "./pages/LiveDashboard";
import Scoring from "./pages/Scoring";
import Logs from "./pages/Logs";
import Risk from "./pages/Risk";
import Settings from "./pages/Settings";
import Placeholder from "./pages/Placeholder";
import Strategies from "./pages/Strategies";

function RequireAuth() {
  const { status } = useAuth();
  const location = useLocation();

  if (status === "loading") return <Loading />;
  if (status === "anonymous") {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }
  return <Layout />;
}

export function AppRoutes() {
  return (
    <I18nProvider>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route element={<RequireAuth />}>
          <Route path="/overview" element={<Overview />} />
          <Route path="/strategies" element={<Strategies />} />
          <Route path="/optimization" element={<Optimization />} />
          <Route path="/models" element={<Models />} />
          <Route path="/risk" element={<Risk />} />
          <Route path="/logs" element={<Logs />} />
          <Route path="/live" element={<LiveGate />} />
          <Route path="/live-dashboard" element={<LiveDashboard />} />
          <Route path="/scoring" element={<Scoring />} />
          <Route path="/backups" element={<Backups />} />
          <Route path="/settings" element={<Settings />} />
        </Route>
        <Route path="*" element={<Navigate to="/overview" replace />} />
      </Routes>
    </I18nProvider>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </AuthProvider>
  );
}