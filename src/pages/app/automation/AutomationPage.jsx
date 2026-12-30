import FollowUpsPage from '@/pages/app/followups/FollowUpsPage';
import AutomationsPage from '@/pages/app/automation/AutomationsPage';

/**
 * Wrapper preserving existing Phase 07 router entrypoints for /app/follow-ups and /app/automation.
 */
export default function AutomationPage({ section = 'follow-ups' }) {
  if (section === 'automation') {
    return <AutomationsPage />;
  }
  return <FollowUpsPage />;
}
