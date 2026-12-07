import { useEffect, useRef } from 'react';
import { useLocation } from 'react-router-dom';
import { cn } from '@/utils/cn';

/**
 * Independent vertical scroll container for the main workspace.
 * Resets scroll position to top when navigating across workspace routes.
 */
export default function MainContent({ children, className }) {
  const mainRef = useRef(null);
  const { pathname } = useLocation();

  useEffect(() => {
    if (mainRef.current) {
      mainRef.current.scrollTop = 0;
    }
  }, [pathname]);

  return (
    <main
      ref={mainRef}
      id="main-content"
      data-scroll-region="main"
      tabIndex={-1}
      className={cn(
        'mg-scroll-region h-full min-w-0 flex-1 overflow-x-hidden overflow-y-auto bg-[var(--color-background)] focus:outline-none',
        className,
      )}
    >
      <div
        data-main-content-shell="true"
        className="mg-page-padding mx-auto flex min-h-full w-full min-w-0 max-w-[var(--container-wide)] flex-col [&>*]:min-w-0"
      >
        {children}
      </div>
    </main>
  );
}
