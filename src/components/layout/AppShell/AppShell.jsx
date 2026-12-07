import { Outlet } from 'react-router-dom';
import Navbar from './Navbar';
import Sidebar from './Sidebar';
import MainContent from './MainContent';

/**
 * Centralized authenticated application layout for all /app/* workspace pages.
 * Full-height persistent left Sidebar and MainContent scroll completely independently
 * while keeping the single 56px Top Navbar stationary at the top of the workspace column.
 */
export default function AppShell({ children = null }) {
  return (
    <div className="flex h-dvh w-full overflow-hidden bg-[var(--color-background)] text-[var(--color-text-primary)]">
      <a href="#main-content" className="mg-skip-link">
        Skip to main content
      </a>

      <Sidebar />

      <div className="flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
        <Navbar />
        <MainContent>{children || <Outlet />}</MainContent>
      </div>
    </div>
  );
}
