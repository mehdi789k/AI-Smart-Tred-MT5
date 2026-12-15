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
import Placeholder from "./pages/Placeholder";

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
        <Route
          path="/strategies"
          element={
            <Placeholder
              title="استراتژیها"
              description="ساخت/ویرایش استراتژی، نسخهها و کد در فاز بعدی (P8-T3)."
            />
          }
        />
        <Route
          path="/models"
          element={
            <Placeholder
              title="مدلها"
              description="آموزش/ارزیابی مدلها و artifactها در فاز بعدی (P8-T4)."
            />
          }
        />
        <Route
          path="/risk"
          element={
            <Placeholder
              title="ریسک"
              description="وضعیت ریسک، ریزش دستی و گیت زنده در فاز بعدی (P8-T4)."
            />
          }
        />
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