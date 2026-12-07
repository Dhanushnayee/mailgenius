import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  CreditCard,
  HelpCircle,
  LogOut,
  Monitor,
  Moon,
  Settings,
  Shield,
  SlidersHorizontal,
  Sun,
  User,
} from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import { useTheme } from '@/hooks/useTheme';
import { useToast } from '@/hooks/useToast';
import { useOptionalUserProfile } from '@/hooks/useUserProfile';
import { resolveAvatarUrl } from '@/services/profileService';
import { getUserInitials } from '@/utils/authValidation';
import {
  Avatar,
  Dropdown,
  DropdownItem,
  DropdownLabel,
  DropdownSeparator,
} from '@/components/ui';

/**
 * Authenticated workspace User Menu dropdown displaying real profile data,
 * theme selection, account navigation, and backend-verified logout.
 */
export default function UserMenu() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const { theme, setTheme } = useTheme();
  const { showToast } = useToast();
  const userProfile = useOptionalUserProfile();
  const [loggingOut, setLoggingOut] = useState(false);

  const profile = userProfile?.profile ?? null;
  const displayName = profile?.full_name || user?.full_name || user?.email || 'Account';
  const userEmail = profile?.email || user?.email || '';
  const roleLabel = profile?.role_label || user?.role_label || '';
  const userInitials = getUserInitials(profile || user);
  const avatarSrc = resolveAvatarUrl(profile?.avatar_url || user?.avatar_url || '');

  const handleLogout = async () => {
    if (loggingOut) {
      return;
    }
    setLoggingOut(true);
    try {
      await logout();
      showToast({
        title: 'Signed out',
        description: 'Your session has been ended securely.',
        variant: 'info',
        duration: 2800,
      });
      navigate('/login', { replace: true });
    } finally {
      setLoggingOut(false);
    }
  };

  const handleThemeSelect = (nextTheme) => {
    setTheme(nextTheme);
    if (userProfile?.preferences && typeof userProfile.updatePreferences === 'function') {
      userProfile.updatePreferences({ theme: nextTheme }).catch(() => {
        // Local theme preference remains applied if background sync fails.
      });
    }
    showToast({
      title: `Theme set to ${nextTheme}`,
      description: userProfile?.preferences
        ? 'Synced to your application preferences.'
        : 'Saved locally as a display preference.',
      variant: 'info',
      duration: 2400,
    });
  };

  return (
    <Dropdown
      label="Workspace account menu"
      widthClass="w-64"
      trigger={({ triggerProps }) => (
        <button
          type="button"
          aria-label="Open workspace account menu"
          className="ml-0.5 inline-flex h-9 items-center gap-2 rounded-[var(--radius-md)] px-1.5 transition-colors hover:bg-[var(--color-surface-hover)]"
          {...triggerProps}
        >
          <Avatar src={avatarSrc} initials={userInitials} size="sm" alt={displayName} />
          <span className="hidden max-w-[136px] truncate text-[13px] font-medium text-[var(--color-text-primary)] sm:inline">
            {displayName}
          </span>
        </button>
      )}
    >
      {({ close }) => (
        <>
          <div className="px-2.5 py-2">
            <p className="truncate text-[13px] font-semibold text-[var(--color-text-primary)]">
              {displayName}
            </p>
            {userEmail && (
              <p className="truncate text-xs text-[var(--color-text-muted)]">{userEmail}</p>
            )}
            {roleLabel && (
              <p className="mt-0.5 truncate text-[11px] text-[var(--color-text-muted)]">
                {roleLabel}
              </p>
            )}
          </div>
          <DropdownSeparator />
          <DropdownItem
            to="/app/profile"
            icon={<User className="h-4 w-4" strokeWidth={1.75} />}
            onClose={close}
          >
            My Profile
          </DropdownItem>
          <DropdownItem
            to="/app/preferences"
            icon={<SlidersHorizontal className="h-4 w-4" strokeWidth={1.75} />}
            onClose={close}
          >
            Preferences
          </DropdownItem>
          <DropdownItem
            to="/app/settings/account"
            icon={<Settings className="h-4 w-4" strokeWidth={1.75} />}
            onClose={close}
          >
            Account Settings
          </DropdownItem>
          <DropdownItem
            to="/app/billing"
            icon={<CreditCard className="h-4 w-4" strokeWidth={1.75} />}
            onClose={close}
          >
            Billing &amp; Plans
          </DropdownItem>
          {(user?.role === 'admin' || user?.is_staff) && (
            <DropdownItem
              to="/admin"
              icon={<Shield className="h-4 w-4" strokeWidth={1.75} />}
              onClose={close}
            >
              Admin Console
            </DropdownItem>
          )}
          <DropdownItem
            to="/app/help"
            icon={<HelpCircle className="h-4 w-4" strokeWidth={1.75} />}
            onClose={close}
          >
            Help &amp; Support
          </DropdownItem>
          <DropdownSeparator />
          <DropdownLabel>Theme</DropdownLabel>
          <div className="grid grid-cols-3 gap-1 px-1.5 pb-1">
            {[
              { value: 'light', label: 'Light', Icon: Sun },
              { value: 'dark', label: 'Dark', Icon: Moon },
              { value: 'system', label: 'Auto', Icon: Monitor },
            ].map(({ value, label, Icon }) => {
              const active = theme === value;
              return (
                <button
                  key={value}
                  type="button"
                  onClick={() => handleThemeSelect(value)}
                  aria-pressed={active}
                  className={[
                    'inline-flex items-center justify-center gap-1 rounded-[var(--radius-sm)] px-2 py-1.5 text-xs font-medium transition-colors',
                    active
                      ? 'bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                      : 'text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]',
                  ].join(' ')}
                >
                  <Icon className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
                  <span>{label}</span>
                </button>
              );
            })}
          </div>
          <DropdownSeparator />
          <DropdownItem
            danger
            disabled={loggingOut}
            icon={<LogOut className="h-4 w-4" strokeWidth={1.75} />}
            onClick={handleLogout}
            onClose={close}
          >
            {loggingOut ? 'Signing out...' : 'Sign out'}
          </DropdownItem>
        </>
      )}
    </Dropdown>
  );
}
