import { NavLink, Route, Routes, useLocation } from "react-router-dom";
import Home from "./pages/Home.jsx";
import Customers from "./pages/Customers.jsx";
import Settings from "./pages/Settings.jsx";
import TestLab from "./pages/TestLab.jsx";

const nav = [
  { to: "/", label: "Bolo", hi: "बोलो" },
  { to: "/customers", label: "Log", hi: "खाते" },
  { to: "/settings", label: "Settings", hi: "सेटिंग" },
];

export default function App() {
  const location = useLocation();
  const hideNav = location.pathname === "/test";

  return (
    <div className="mx-auto min-h-screen w-full max-w-md bg-cream shadow-xl">
      <main className={hideNav ? "pb-6" : "pb-24"}>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/customers" element={<Customers />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="/test" element={<TestLab />} />
        </Routes>
      </main>

      {!hideNav && (
        <nav className="fixed bottom-0 left-1/2 z-30 w-full max-w-md -translate-x-1/2 border-t border-ink/10 bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur">
          <div className="grid grid-cols-3">
            {nav.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `flex min-h-[60px] flex-col items-center justify-center gap-0.5 text-xs font-semibold ${
                    isActive ? "text-leaf" : "text-ink/60"
                  }`
                }
              >
                <span className="text-base leading-none">{item.hi}</span>
                <span>{item.label}</span>
              </NavLink>
            ))}
          </div>
        </nav>
      )}
    </div>
  );
}
