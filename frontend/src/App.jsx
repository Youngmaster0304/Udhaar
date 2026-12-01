import { Link, NavLink, Route, Routes, useLocation } from "react-router-dom";
import Home from "./pages/Home.jsx";
import Customers from "./pages/Customers.jsx";
import Reminders from "./pages/Reminders.jsx";
import Settings from "./pages/Settings.jsx";
import TestLab from "./pages/TestLab.jsx";

function NotFound() {
  return (
    <div className="flex min-h-[70vh] flex-col items-center justify-center px-6 text-center">
      <img src="/icon.svg" alt="" className="mb-4 h-14 w-14 rounded-2xl" />
      <h1 className="text-2xl font-black">Page nahi mila</h1>
      <p className="mt-1 text-sm text-ink/60">This screen does not exist.</p>
      <Link to="/" className="mt-5 inline-flex min-h-[48px] items-center rounded-2xl bg-leaf px-5 font-black text-white">
        Back to Udhaar
      </Link>
    </div>
  );
}

const nav = [
  { to: "/", label: "Bolo", hi: "बोलो" },
  { to: "/customers", label: "Log", hi: "खाते" },
  { to: "/reminders", label: "Yaad", hi: "याद" },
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
          <Route path="/reminders" element={<Reminders />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="/test" element={<TestLab />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </main>

      {!hideNav && (
        <nav className="fixed bottom-0 left-1/2 z-30 w-full max-w-md -translate-x-1/2 border-t border-ink/10 bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur">
          <div className="grid grid-cols-4">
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
