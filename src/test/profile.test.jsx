import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Navigate, Route, Routes } from 'react-router-dom';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { AuthProvider } from '@/context/AuthContext';
import { UserProfileProvider } from '@/context/UserProfileContext';
import { ToastProvider } from '@/context/ToastContext';
import { ThemeProvider } from '@/context/ThemeContext';
import { SidebarProvider } from '@/context/SidebarContext';
import ProtectedRoute from '@/components/auth/ProtectedRoute';
import Navbar from '@/components/layout/AppShell/Navbar';
import AvatarUploader from '@/components/profile/AvatarUploader';
import OnboardingWizardPage from '@/pages/app/OnboardingWizardPage';
import ProfileOverviewPage from '@/pages/app/ProfileOverviewPage';
import ProfileEditPage from '@/pages/app/ProfileEditPage';
import SettingsLayout from '@/pages/app/settings/SettingsLayout';
import AccountSettingsPage from '@/pages/app/settings/AccountSettingsPage';
import WritingPreferencesPage from '@/pages/app/settings/WritingPreferencesPage';
import ApplicationPreferencesPage from '@/pages/app/settings/ApplicationPreferencesPage';
import NotificationPreferencesPage from '@/pages/app/settings/NotificationPreferencesPage';
import SecuritySettingsPage from '@/pages/app/settings/SecuritySettingsPage';
import PrivacyDataPage from '@/pages/app/settings/PrivacyDataPage';
import { authService } from '@/services/authService';
import { profileService } from '@/services/profileService';

vi.mock('@/services/authService', () => ({
  authService: {
    fetchCsrf: vi.fn(),
    register: vi.fn(),
    verifyEmail: vi.fn(),
    resendOtp: vi.fn(),
    login: vi.fn(),
    getCurrentUser: vi.fn(),
    refresh: vi.fn(),
    logout: vi.fn(),
    requestPasswordReset: vi.fn(),
    confirmPasswordReset: vi.fn(),
  },
}));

vi.mock('@/services/profileService', () => ({
  resolveAvatarUrl: (path) => (path ? `http://localhost:8000${path.startsWith('/') ? path : `/${path}`}` : ''),
  profileService: {
    getProfile: vi.fn(),
    updateProfile: vi.fn(),
    uploadAvatar: vi.fn(),
    removeAvatar: vi.fn(),
    getOnboarding: vi.fn(),
    saveOnboardingProgress: vi.fn(),
    completeOnboarding: vi.fn(),
    getPreferences: vi.fn(),
    updatePreferences: vi.fn(),
    changePassword: vi.fn(),
    requestEmailChange: vi.fn(),
    confirmEmailChange: vi.fn(),
    getAccountExport: vi.fn(),
    downloadAccountExport: vi.fn(),
    requestAccountDeletion: vi.fn(),
    confirmAccountDeletion: vi.fn(),
  },
}));

const BASE_USER = {
  id: 'user-101',
  full_name: 'Elena Vance',
  first_name: 'Elena',
  last_name: 'Vance',
  email: 'elena@example.com',
  is_email_verified: true,
  is_active: true,
  account_status: 'active',
  role: 'individual',
  role_label: 'Individual',
  onboarding_completed: true,
  has_avatar: true,
  avatar_url: '/api/v1/profile/avatar/?v=1700000001',
  date_joined: '2026-01-15T10:00:00Z',
};

const BASE_PROFILE = {
  id: 'prof-101',
  user_id: 'user-101',
  full_name: 'Elena Vance',
  first_name: 'Elena',
  last_name: 'Vance',
  email: 'elena@example.com',
  is_email_verified: true,
  account_status: 'active',
  date_joined: '2026-01-15T10:00:00Z',
  role: 'individual',
  role_label: 'Individual',
  has_avatar: true,
  avatar_url: '/api/v1/profile/avatar/?v=1700000001',
  avatar_content_type: 'image/png',
  avatar_size_bytes: 24576,
  avatar_updated_at: '2026-02-01T12:00:00Z',
  phone_number: '+1 415 555 0140',
  country: 'United States',
  state: 'California',
  city: 'San Francisco',
  timezone: 'America/Los_Angeles',
  preferred_language: 'en',
  bio: 'Staff product engineer focused on clear written communication.',
  job_title: 'Staff Engineer',
  company: 'Horizon AI',
  industry: 'technology',
  experience_level: 'senior',
  employment_status: 'employed',
  education_level: 'masters',
  use_cases: ['office_communication', 'client_outreach'],
  other_use_case: '',
  profile_completion_percentage: 93,
  missing_fields: ['other_use_case'],
  onboarding_completed: true,
  onboarding_completed_at: '2026-01-15T10:15:00Z',
  onboarding_current_step: 6,
  onboarding_skipped_steps: [],
  pending_email_change: null,
  version: 2,
  created_at: '2026-01-15T10:00:00Z',
  updated_at: '2026-02-01T12:00:00Z',
};

const BASE_PREFERENCES = {
  id: 'pref-101',
  default_email_tone: 'professional',
  custom_tone_description: '',
  default_email_length: 'medium',
  preferred_writing_language: 'en',
  formality_preference: 'balanced',
  writing_style: 'clear',
  signature_behavior: 'include_default',
  default_signature_text: 'Best,\nElena',
  theme: 'light',
  interface_language: 'en',
  timezone: 'America/Los_Angeles',
  date_format: 'MMM DD, YYYY',
  time_format: '12h',
  email_notifications: true,
  product_updates: false,
  security_notifications: true,
  usage_alerts: true,
  scheduled_email_reminders: true,
  follow_up_reminders: true,
  version: 1,
  created_at: '2026-01-15T10:00:00Z',
  updated_at: '2026-02-01T12:00:00Z',
};

function mockAuthenticatedSession({
  user = BASE_USER,
  profile = BASE_PROFILE,
  preferences = BASE_PREFERENCES,
} = {}) {
  authService.getCurrentUser.mockResolvedValue({
    success: true,
    data: { user },
  });
  profileService.getProfile.mockResolvedValue({
    success: true,
    data: { profile, user },
  });
  profileService.getPreferences.mockResolvedValue({
    success: true,
    data: { preferences },
  });
}

function renderWithAppProviders(ui, { initialEntries = ['/app/profile'] } = {}) {
  return render(
    <ThemeProvider>
      <SidebarProvider>
        <ToastProvider>
          <AuthProvider skipInitialCheck={false}>
            <UserProfileProvider>
              <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
            </UserProfileProvider>
          </AuthProvider>
        </ToastProvider>
      </SidebarProvider>
    </ThemeProvider>,
  );
}

describe('Phase 6 User Profiles, Onboarding, Preferences & Account Frontend Tests', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.localStorage.clear();
    if (!window.URL.createObjectURL) {
      window.URL.createObjectURL = vi.fn(() => 'blob:mock-avatar-preview');
    } else {
      vi.spyOn(window.URL, 'createObjectURL').mockReturnValue('blob:mock-avatar-preview');
    }
    if (!window.URL.revokeObjectURL) {
      window.URL.revokeObjectURL = vi.fn();
    } else {
      vi.spyOn(window.URL, 'revokeObjectURL').mockImplementation(() => {});
    }
  });

  it('redirects verified user with incomplete onboarding to /app/onboarding without looping', async () => {
    const newUser = { ...BASE_USER, onboarding_completed: false };
    const newProfile = {
      ...BASE_PROFILE,
      onboarding_completed: false,
      onboarding_current_step: 1,
    };
    mockAuthenticatedSession({ user: newUser, profile: newProfile });
    profileService.getOnboarding.mockResolvedValue({
      success: true,
      data: {
        onboarding_completed: false,
        current_step: 1,
        total_steps: 6,
        skipped_steps: [],
        user: newUser,
        profile: newProfile,
        preferences: BASE_PREFERENCES,
      },
    });

    renderWithAppProviders(
      <Routes>
        <Route
          path="/app/dashboard"
          element={
            <ProtectedRoute>
              <div>Private Dashboard</div>
            </ProtectedRoute>
          }
        />
        <Route
          path="/app/onboarding"
          element={
            <ProtectedRoute>
              <OnboardingWizardPage />
            </ProtectedRoute>
          }
        />
      </Routes>,
      { initialEntries: ['/app/dashboard'] },
    );

    expect(await screen.findByRole('button', { name: /get started/i })).toBeInTheDocument();
    expect(screen.queryByText('Private Dashboard')).not.toBeInTheDocument();
  });

  it('navigates onboarding wizard steps, skips optional step, and completes setup', async () => {
    const user = userEvent.setup();
    const newUser = { ...BASE_USER, onboarding_completed: false };
    const newProfile = {
      ...BASE_PROFILE,
      onboarding_completed: false,
      onboarding_current_step: 1,
      skipped_steps: [],
    };
    mockAuthenticatedSession({ user: newUser, profile: newProfile });
    profileService.getOnboarding.mockResolvedValue({
      success: true,
      data: {
        onboarding_completed: false,
        current_step: 1,
        total_steps: 6,
        skipped_steps: [],
        user: newUser,
        profile: newProfile,
        preferences: BASE_PREFERENCES,
      },
    });
    profileService.saveOnboardingProgress.mockImplementation(async (payload) => ({
      success: true,
      data: {
        onboarding_completed: false,
        current_step: payload.current_step ?? 2,
        total_steps: 6,
        skipped_steps: payload.skipped_steps ?? [],
        user: newUser,
        profile: { ...newProfile, ...(payload.profile || {}) },
        preferences: { ...BASE_PREFERENCES, ...(payload.preferences || {}) },
      },
    }));
    profileService.completeOnboarding.mockResolvedValue({
      success: true,
      data: {
        onboarding_completed: true,
        current_step: 6,
        total_steps: 6,
        skipped_steps: [3, 4, 5],
        user: { ...BASE_USER, onboarding_completed: true },
        profile: { ...BASE_PROFILE, onboarding_completed: true },
        preferences: BASE_PREFERENCES,
      },
    });

    renderWithAppProviders(
      <Routes>
        <Route path="/app/onboarding" element={<OnboardingWizardPage />} />
        <Route path="/app/dashboard" element={<div>Dashboard Reached</div>} />
      </Routes>,
      { initialEntries: ['/app/onboarding'] },
    );

    // Step 1 -> Step 2
    await user.click(await screen.findByRole('button', { name: /get started/i }));
    const nameInput = await screen.findByLabelText(/full name/i);
    expect(nameInput).toHaveValue('Elena Vance');

    // Validation on blank full name
    await user.clear(nameInput);
    await user.click(screen.getByRole('button', { name: /save & continue/i }));
    expect(await screen.findByText(/full name is required/i)).toBeInTheDocument();

    await user.type(nameInput, 'Elena Vance');
    await user.click(screen.getByRole('button', { name: /save & continue/i }));

    // Step 3 (optional) -> Skip
    await user.click(await screen.findByRole('button', { name: /skip for now/i }));
    // Step 4 (optional) -> Skip
    await user.click(await screen.findByRole('button', { name: /skip for now/i }));
    // Step 5 (optional) -> Skip
    await user.click(await screen.findByRole('button', { name: /skip for now/i }));

    // Step 6 -> Complete setup
    await user.click(await screen.findByRole('button', { name: /complete setup/i }));
    expect(await screen.findByText('Dashboard Reached')).toBeInTheDocument();
    expect(profileService.completeOnboarding).toHaveBeenCalledTimes(1);
  });

  it('renders profile overview data, Navbar avatar, and error retry state', async () => {
    const user = userEvent.setup();
    authService.getCurrentUser.mockResolvedValue({ success: true, data: { user: BASE_USER } });
    profileService.getProfile
      .mockRejectedValueOnce({ status: 500, message: 'Temporary profile failure' })
      .mockResolvedValue({ success: true, data: { profile: BASE_PROFILE, user: BASE_USER } });
    profileService.getPreferences.mockResolvedValue({
      success: true,
      data: { preferences: BASE_PREFERENCES },
    });

    renderWithAppProviders(
      <Routes>
        <Route
          path="/app/profile"
          element={
            <>
              <Navbar />
              <ProfileOverviewPage />
            </>
          }
        />
      </Routes>,
      { initialEntries: ['/app/profile'] },
    );

    expect(await screen.findByText(/unable to load your profile/i)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /try again/i }));

    expect(await screen.findByRole('heading', { name: /profile overview/i })).toBeInTheDocument();
    expect(screen.getByText('Horizon AI')).toBeInTheDocument();
    expect(screen.getByText(/93%/)).toBeInTheDocument();

    const navbarAvatar = screen.getAllByRole('img', { name: /elena vance/i })[0];
    expect(navbarAvatar).toHaveAttribute(
      'src',
      'http://localhost:8000/api/v1/profile/avatar/?v=1700000001',
    );
  });

  it('edits profile with inline validation, saves updates, and handles 409 concurrency conflicts', async () => {
    const user = userEvent.setup();
    mockAuthenticatedSession();
    profileService.updateProfile
      .mockRejectedValueOnce({
        status: 409,
        code: 'VERSION_CONFLICT',
        message: 'Profile was updated in another tab.',
      })
      .mockResolvedValueOnce({
        success: true,
        data: {
          profile: { ...BASE_PROFILE, city: 'Seattle', version: 3 },
          user: BASE_USER,
        },
      });

    renderWithAppProviders(
      <Routes>
        <Route path="/app/profile/edit" element={<ProfileEditPage />} />
      </Routes>,
      { initialEntries: ['/app/profile/edit'] },
    );

    const cityInput = await screen.findByDisplayValue('San Francisco');
    const phoneInput = screen.getByLabelText(/phone number/i);

    // Invalid phone blocked before API call
    await user.clear(phoneInput);
    await user.type(phoneInput, '12');
    await user.click(screen.getByRole('button', { name: /save changes/i }));
    expect(profileService.updateProfile).not.toHaveBeenCalled();

    // Fix phone & trigger 409 conflict
    await user.clear(phoneInput);
    await user.type(phoneInput, '+1 415 555 0140');
    await user.clear(cityInput);
    await user.type(cityInput, 'Seattle');
    await user.click(screen.getByRole('button', { name: /save changes/i }));

    expect(await screen.findByText(/updated in another tab/i)).toBeInTheDocument();

    // Second save succeeds
    await user.click(screen.getByRole('button', { name: /save changes/i }));
    await waitFor(() => {
      expect(profileService.updateProfile).toHaveBeenCalledTimes(2);
    });
  });

  it('validates avatar files, previews valid selection, uploads, and confirms removal', async () => {
    const user = userEvent.setup({ applyAccept: false });
    const onUpload = vi.fn().mockResolvedValue(undefined);
    const onRemove = vi.fn().mockResolvedValue(undefined);

    render(
      <AvatarUploader
        displayName="Elena Vance"
        initials="EV"
        avatarUrl="/api/v1/profile/avatar/?v=1"
        hasAvatar
        avatarSizeBytes={12000}
        onUpload={onUpload}
        onRemove={onRemove}
      />,
    );

    const fileInput = screen.getByLabelText(/choose profile picture file/i);

    // Invalid SVG rejected client-side
    const badSvg = new File(['<svg></svg>'], 'bad.svg', { type: 'image/svg+xml' });
    await user.upload(fileInput, badSvg);
    expect(screen.getByText(/unsupported file format/i)).toBeInTheDocument();
    expect(onUpload).not.toHaveBeenCalled();

    // Valid PNG shows local preview and uploads on save
    const goodPng = new File([new Uint8Array([137, 80, 78, 71])], 'headshot.png', {
      type: 'image/png',
    });
    await user.upload(fileInput, goodPng);
    expect(screen.getByText('Preview')).toBeInTheDocument();
    expect(screen.getByText(/ready to save: headshot\.png/i)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /save photo/i }));
    await waitFor(() => {
      expect(onUpload).toHaveBeenCalledWith(goodPng);
    });

    // Removal opens confirmation dialog before calling onRemove
    await user.click(screen.getByRole('button', { name: /^remove$/i }));
    expect(await screen.findByText(/remove profile picture\?/i)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /remove photo/i }));
    await waitFor(() => {
      expect(onRemove).toHaveBeenCalledTimes(1);
    });
  });

  it('navigates nested SettingsLayout routes and saves writing, application, and notification preferences', async () => {
    const user = userEvent.setup();
    mockAuthenticatedSession();
    profileService.updatePreferences.mockImplementation(async (payload) => ({
      success: true,
      data: { preferences: { ...BASE_PREFERENCES, ...payload, version: 2 } },
    }));

    renderWithAppProviders(
      <Routes>
        <Route path="/app/settings" element={<SettingsLayout />}>
          <Route index element={<Navigate to="/app/settings/account" replace />} />
          <Route path="account" element={<AccountSettingsPage />} />
          <Route path="writing" element={<WritingPreferencesPage />} />
          <Route path="application" element={<ApplicationPreferencesPage />} />
          <Route path="notifications" element={<NotificationPreferencesPage />} />
          <Route path="security" element={<SecuritySettingsPage />} />
          <Route path="privacy" element={<PrivacyDataPage />} />
        </Route>
      </Routes>,
      { initialEntries: ['/app/settings'] },
    );

    // Defaults to Account settings
    expect(await screen.findByLabelText(/new email address/i)).toBeInTheDocument();

    // Switch to AI Writing Preferences
    await user.click(screen.getByRole('link', { name: /ai writing/i }));
    const sigBox = await screen.findByLabelText(/default email signature/i);
    await user.clear(sigBox);
    await user.type(sigBox, 'Warm regards,\nElena');
    await user.click(screen.getByRole('button', { name: /save preferences/i }));
    await waitFor(() => {
      expect(profileService.updatePreferences).toHaveBeenCalledWith(
        expect.objectContaining({ default_signature_text: 'Warm regards,\nElena' }),
      );
    });

    // Switch to Application Preferences
    await user.click(screen.getByRole('link', { name: /application/i }));
    expect(await screen.findByLabelText(/interface language/i)).toBeInTheDocument();

    // Switch to Notifications & toggle a setting
    await user.click(screen.getByRole('link', { name: /notifications/i }));
    const switches = await screen.findAllByRole('switch');
    await user.click(switches[1]);
    await user.click(screen.getByRole('button', { name: /save settings/i }));
    await waitFor(() => {
      expect(profileService.updatePreferences).toHaveBeenCalledTimes(2);
    });
  });

  it('handles password change, data export preview/download, and two-step account deletion', async () => {
    const user = userEvent.setup();
    mockAuthenticatedSession();
    profileService.changePassword.mockResolvedValueOnce({
      success: true,
      data: { password_changed: true, revoked_sessions: 1, session_kept: true },
    });
    profileService.getAccountExport.mockResolvedValueOnce({
      success: true,
      data: {
        export: {
          exported_at: '2026-03-01T00:00:00Z',
          account: { email: 'elena@example.com' },
        },
      },
    });
    profileService.downloadAccountExport.mockResolvedValueOnce({
      filename: 'mailgenius-account-export-20260301.json',
    });
    profileService.requestAccountDeletion.mockResolvedValueOnce({
      success: true,
      data: {
        confirmation_token: 'tok_1234567890abcdef123456',
        required_phrase: 'DELETE MY ACCOUNT',
        expires_at: '2026-03-01T00:15:00Z',
        grace_period_days: 30,
      },
    });
    profileService.confirmAccountDeletion.mockResolvedValueOnce({
      success: true,
      data: { deleted: true },
    });

    renderWithAppProviders(
      <Routes>
        <Route path="/login" element={<div>Login After Delete</div>} />
        <Route path="/app/settings" element={<SettingsLayout />}>
          <Route path="security" element={<SecuritySettingsPage />} />
          <Route path="privacy" element={<PrivacyDataPage />} />
        </Route>
      </Routes>,
      { initialEntries: ['/app/settings/security'] },
    );

    // Change password
    await user.type(await screen.findByLabelText(/current password/i), 'OldStrong!Pass2026');
    await user.type(screen.getByLabelText(/^new password/i), 'NewStrong!Pass2027');
    await user.type(screen.getByLabelText(/confirm new password/i), 'NewStrong!Pass2027');
    await user.click(screen.getByRole('button', { name: /update password/i }));
    expect(await screen.findByText(/password updated securely/i)).toBeInTheDocument();

    // Navigate to Privacy & Data
    await user.click(screen.getByRole('link', { name: /privacy/i }));
    await user.click(await screen.findByRole('button', { name: /inspect exported json/i }));
    expect(await screen.findByText(/"exported_at": "2026-03-01T00:00:00Z"/)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /download json export/i }));
    await waitFor(() => {
      expect(profileService.downloadAccountExport).toHaveBeenCalledTimes(1);
    });

    // Two-step account deletion
    await user.type(
      screen.getByLabelText(/confirm your current password to begin/i),
      'NewStrong!Pass2027',
    );
    await user.click(screen.getByRole('button', { name: /request account deletion/i }));

    const reenterPw = await screen.findByLabelText(/re-enter current password/i);
    const phraseInput = screen.getByPlaceholderText(/DELETE MY ACCOUNT/i);
    await user.type(reenterPw, 'NewStrong!Pass2027');
    await user.type(phraseInput, 'DELETE MY ACCOUNT');
    await user.click(screen.getByRole('button', { name: /confirm permanent deletion/i }));

    expect(await screen.findByText('Login After Delete')).toBeInTheDocument();
    expect(profileService.confirmAccountDeletion).toHaveBeenCalledWith({
      currentPassword: 'NewStrong!Pass2027',
      confirmationToken: 'tok_1234567890abcdef123456',
      confirmationPhrase: 'DELETE MY ACCOUNT',
    });
  });

  it('requests and confirms verified email change on Account settings', async () => {
    const user = userEvent.setup();
    mockAuthenticatedSession();
    profileService.requestEmailChange.mockResolvedValueOnce({
      success: true,
      data: {
        pending_email: 'elena.new@example.com',
        expires_at: '2026-03-01T00:15:00Z',
        cooldown_seconds: 60,
      },
    });
    profileService.confirmEmailChange.mockResolvedValueOnce({
      success: true,
      data: {
        user: { ...BASE_USER, email: 'elena.new@example.com' },
        profile: { ...BASE_PROFILE, email: 'elena.new@example.com', pending_email_change: null },
      },
    });

    renderWithAppProviders(
      <Routes>
        <Route path="/app/settings/account" element={<AccountSettingsPage />} />
      </Routes>,
      { initialEntries: ['/app/settings/account'] },
    );

    await user.type(await screen.findByLabelText(/new email address/i), 'elena.new@example.com');
    await user.type(screen.getByLabelText(/current password/i), 'Valid!Password2026');
    await user.click(screen.getByRole('button', { name: /send verification code/i }));

    const otpInput = await screen.findByLabelText(/6-digit verification code/i);
    await user.type(otpInput, '482910');
    await user.click(screen.getByRole('button', { name: /confirm new email/i }));

    await waitFor(() => {
      expect(profileService.confirmEmailChange).toHaveBeenCalledWith({ otp: '482910' });
    });
  });
});
