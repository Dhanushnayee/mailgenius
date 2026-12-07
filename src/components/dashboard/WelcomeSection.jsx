import { PenLine, User } from 'lucide-react';
import PageHeader from '@/components/layout/PageHeader';
import { Button } from '@/components/ui';

function getTimeGreeting(date) {
  const hour = date.getHours();
  if (hour < 12) {
    return 'Good morning';
  }
  if (hour < 18) {
    return 'Good afternoon';
  }
  return 'Good evening';
}

function formatCurrentDate(date, timeZone) {
  try {
    return new Intl.DateTimeFormat('en-US', {
      weekday: 'long',
      month: 'long',
      day: 'numeric',
      year: 'numeric',
      ...(timeZone ? { timeZone } : {}),
    }).format(date);
  } catch {
    return new Intl.DateTimeFormat('en-US', {
      weekday: 'long',
      month: 'long',
      day: 'numeric',
      year: 'numeric',
    }).format(date);
  }
}

/**
 * Dashboard Welcome Section displaying personalized greeting with actual user name,
 * formatted current date, workspace summary, and primary Compose Email CTA.
 */
export default function WelcomeSection({ userSummary, profile, user }) {
  const now = new Date();
  const greetingPrefix = getTimeGreeting(now);
  const firstName =
    userSummary?.first_name ||
    profile?.first_name ||
    user?.first_name ||
    (userSummary?.full_name || profile?.full_name || user?.full_name || '')
      .trim()
      .split(/\s+/)[0] ||
    '';

  const title = firstName ? `${greetingPrefix}, ${firstName}` : 'Welcome to MailGenius AI';
  const timeZone = userSummary?.timezone || profile?.timezone || undefined;
  const formattedDate = formatCurrentDate(now, timeZone);
  const roleLabel = userSummary?.role_label || profile?.role_label || user?.role_label || '';
  const completionPct =
    typeof userSummary?.profile_completion_percentage === 'number'
      ? userSummary.profile_completion_percentage
      : profile?.profile_completion_percentage;

  return (
    <PageHeader
      breadcrumbs={[{ label: 'Overview' }, { label: 'Dashboard' }]}
      title={title}
      description="Your centralized MailGenius AI workspace for email composition, AI writing assistants, reusable templates, Gmail management, and automation."
      meta={
        <div className="flex flex-wrap items-center gap-2 text-xs text-[var(--color-text-muted)]">
          <span>{formattedDate}</span>
          {roleLabel && (
            <>
              <span aria-hidden="true">·</span>
              <span>{roleLabel}</span>
            </>
          )}
          {typeof completionPct === 'number' && (
            <>
              <span aria-hidden="true">·</span>
              <span className="tabular-nums">Profile {completionPct}% complete</span>
            </>
          )}
        </div>
      }
      actions={
        <>
          <Button
            variant="outline"
            size="md"
            leftIcon={<User className="h-4 w-4" strokeWidth={1.75} />}
            to="/app/profile"
          >
            My Profile
          </Button>
          <Button
            variant="primary"
            size="md"
            leftIcon={<PenLine className="h-4 w-4" strokeWidth={1.85} />}
            to="/app/email/compose"
          >
            Compose Email
          </Button>
        </>
      }
    />
  );
}
