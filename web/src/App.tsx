import {
  BrowserRouter,
  Navigate,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import { Layout } from "./components/Layout";
import { Loading } from "./components/ui";
import Login from "./pages/Login";
import Overview from "./pages/Overview";
import Models from "./pages/Models";
import Optimization from "./pages/Optimization";
import Risk from "./pages/Risk";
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
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<RequireAuth />}>
        <Route path="/overview" element={<Overview />} />
        <Route path="/strategies" element={<Strategies />} />
        <Route path="/optimization" element={<Optimization />} />
        <Route path="/models" element={<Models />} />
        <Route path="/risk" element={<Risk />} />
        <Route
          path="/logs"
          element={
            <Placeholder
              title="لاگها"
              description="viewer لاگ سیگنال/ترید/خطا و بکاپ در فاز بعدی (P8-T5)."
            />
          }
        />
      </Route>
      <Route path="*" element={<Navigate to="/overview" replace />} />
    </Routes>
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