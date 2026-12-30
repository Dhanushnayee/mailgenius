import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { UserProfileContext } from '@/context/contexts';
import { useAuth } from '@/hooks/useAuth';
import { useTheme } from '@/hooks/useTheme';
import { profileService } from '@/services/profileService';

const VALID_THEMES = new Set(['light', 'dark', 'system']);

/**
 * Loads and synchronizes the authenticated user's profile and preferences from PostgreSQL.
 * Automatically clears user-specific state when signing out or when a session expires.
 */
export function UserProfileProvider({ children, skipAutoLoad = false }) {
  const { isAuthenticated, isEmailVerified, user, updateAuthUser } = useAuth();
  const { setTheme } = useTheme();

  const [profile, setProfile] = useState(null);
  const [preferences, setPreferences] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [hasLoaded, setHasLoaded] = useState(false);
  const [error, setError] = useState(null);

  const loadedUserIdRef = useRef(null);
  const userId = user?.id || null;

  const syncThemeFromPreferences = useCallback(
    (nextPrefs) => {
      const nextTheme = nextPrefs?.theme;
      if (nextTheme && VALID_THEMES.has(nextTheme)) {
        setTheme(nextTheme);
      }
    },
    [setTheme],
  );

  const applyServerUser = useCallback(
    (nextUser) => {
      if (nextUser) {
        updateAuthUser(nextUser);
      }
    },
    [updateAuthUser],
  );

  const loadProfileData = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [profileRes, prefsRes] = await Promise.all([
        profileService.getProfile(),
        profileService.getPreferences(),
      ]);
      const nextProfile = profileRes?.data?.profile ?? null;
      const nextUser = profileRes?.data?.user ?? null;
      const nextPrefs = prefsRes?.data?.preferences ?? null;

      setProfile(nextProfile);
      setPreferences(nextPrefs);
      setHasLoaded(true);

      if (nextUser) {
        applyServerUser(nextUser);
      }
      if (nextPrefs) {
        syncThemeFromPreferences(nextPrefs);
      }
      return { profile: nextProfile, preferences: nextPrefs, user: nextUser };
    } catch (err) {
      setError(err?.message || 'Unable to load your profile and preferences.');
      setHasLoaded(true);
      return null;
    } finally {
      setIsLoading(false);
    }
  }, [applyServerUser, syncThemeFromPreferences]);

  // Load after authentication; clear immediately on sign-out or session expiration.
  useEffect(() => {
    if (!isAuthenticated || !isEmailVerified || !userId) {
      loadedUserIdRef.current = null;
      setProfile(null);
      setPreferences(null);
      setError(null);
      setIsLoading(false);
      setHasLoaded(false);
      return;
    }

    if (user?.is_demo_preview) {
      loadedUserIdRef.current = userId;
      setProfile({
        id: 'demo-preview-profile',
        user_id: userId,
        full_name: user.full_name || 'Demo User',
        email: user.email || 'demo@mailgenius.ai',
        timezone: 'UTC',
        preferred_language: 'en',
        job_title: 'Product Specialist',
        company: 'MailGenius AI Demo',
        profile_completion_percentage: 80,
        onboarding_completed: true,
      });
      setPreferences({
        default_email_tone: 'professional',
        default_email_length: 'medium',
        formality_preference: 'balanced',
        writing_style: 'clear',
        preferred_writing_language: 'en',
        interface_language: 'en',
        theme: 'light',
        timezone: 'UTC',
        email_notifications: true,
        security_alerts: true,
        product_updates: false,
        weekly_summary: true,
        ai_usage_alerts: true,
      });
      setError(null);
      setIsLoading(false);
      setHasLoaded(true);
      return;
    }

    if (skipAutoLoad || loadedUserIdRef.current === userId) {
      return;
    }

    loadedUserIdRef.current = userId;
    loadProfileData();
  }, [isAuthenticated, isEmailVerified, userId, user, skipAutoLoad, loadProfileData]);

  const updateProfile = useCallback(
    async (payload) => {
      const res = await profileService.updateProfile(payload);
      const nextProfile = res?.data?.profile ?? null;
      const nextUser = res?.data?.user ?? null;
      if (nextProfile) {
        setProfile(nextProfile);
        if (payload?.timezone) {
          setPreferences((prev) => (prev ? { ...prev, timezone: nextProfile.timezone } : prev));
        }
      }
      applyServerUser(nextUser);
      return res;
    },
    [applyServerUser],
  );

  const uploadAvatar = useCallback(
    async (file) => {
      const res = await profileService.uploadAvatar(file);
      const nextProfile = res?.data?.profile ?? null;
      const nextUser = res?.data?.user ?? null;
      if (nextProfile) {
        setProfile(nextProfile);
      }
      applyServerUser(nextUser);
      return res;
    },
    [applyServerUser],
  );

  const removeAvatar = useCallback(async () => {
    const res = await profileService.removeAvatar();
    const nextProfile = res?.data?.profile ?? null;
    const nextUser = res?.data?.user ?? null;
    if (nextProfile) {
      setProfile(nextProfile);
    }
    applyServerUser(nextUser);
    return res;
  }, [applyServerUser]);

  const updatePreferences = useCallback(
    async (payload) => {
      const res = await profileService.updatePreferences(payload);
      const nextPrefs = res?.data?.preferences ?? null;
      if (nextPrefs) {
        setPreferences(nextPrefs);
        syncThemeFromPreferences(nextPrefs);
        if (payload?.timezone) {
          setProfile((prev) => (prev ? { ...prev, timezone: nextPrefs.timezone } : prev));
        }
      }
      return res;
    },
    [syncThemeFromPreferences],
  );

  const syncFromBundle = useCallback(
    ({ profile: nextProfile, preferences: nextPrefs, user: nextUser }) => {
      if (nextProfile) {
        setProfile(nextProfile);
      }
      if (nextPrefs) {
        setPreferences(nextPrefs);
        syncThemeFromPreferences(nextPrefs);
      }
      if (nextUser) {
        applyServerUser(nextUser);
      }
      setHasLoaded(true);
    },
    [applyServerUser, syncThemeFromPreferences],
  );

  const value = useMemo(
    () => ({
      profile,
      preferences,
      isLoading,
      hasLoaded,
      error,
      reloadProfileData: loadProfileData,
      updateProfile,
      uploadAvatar,
      removeAvatar,
      updatePreferences,
      syncFromBundle,
    }),
    [
      profile,
      preferences,
      isLoading,
      hasLoaded,
      error,
      loadProfileData,
      updateProfile,
      uploadAvatar,
      removeAvatar,
      updatePreferences,
      syncFromBundle,
    ],
  );

  return <UserProfileContext.Provider value={value}>{children}</UserProfileContext.Provider>;
}
