import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AuthContext } from '@/context/contexts';
import { setUnauthorizedHandler } from '@/services/apiClient';
import { authService } from '@/services/authService';
import { queryClient } from '@/app/queryClient';
import { getDemoEnvConfig } from '@/utils/env';

const DEMO_PREVIEW_USER = {
  id: 'demo-preview-user',
  full_name: 'Demo User',
  first_name: 'Demo',
  last_name: 'User',
  email: 'demo@mailgenius.ai',
  is_email_verified: true,
  is_active: true,
  account_status: 'active',
  role: 'individual',
  role_label: 'Individual',
  is_staff: false,
  onboarding_completed: true,
  has_avatar: false,
  avatar_url: '',
  is_demo_preview: true,
};

const DEMO_PREVIEW_ADMIN = {
  id: 'demo-preview-admin',
  full_name: 'Demo Admin',
  first_name: 'Demo',
  last_name: 'Admin',
  email: 'admin@mailgenius.ai',
  is_email_verified: true,
  is_active: true,
  account_status: 'active',
  role: 'admin',
  role_label: 'Admin',
  is_staff: true,
  is_superuser: false,
  onboarding_completed: true,
  has_avatar: false,
  avatar_url: '',
  is_demo_preview: true,
};

/**
 * Centralized authentication provider backed by /api/v1/auth/me/ and HttpOnly JWT cookies.
 * Never persists tokens or fake session flags in localStorage or sessionStorage.
 */
export function AuthProvider({ children, skipInitialCheck = false }) {
  const [user, setUser] = useState(null);
  const [status, setStatus] = useState(skipInitialCheck ? 'unauthenticated' : 'loading');
  const [pendingVerificationEmail, setPendingVerificationEmail] = useState('');
  const [sessionError, setSessionError] = useState('');
  const authEpochRef = useRef(0);
  const lastLoginAtRef = useRef(0);

  const clearSessionError = useCallback(() => {
    setSessionError('');
  }, []);

  const clearSessionState = useCallback(() => {
    setUser(null);
    setStatus('unauthenticated');
  }, []);

  const clearLocalSession = useCallback(() => {
    authEpochRef.current += 1;
    lastLoginAtRef.current = 0;
    setUser(null);
    setStatus('unauthenticated');
    setPendingVerificationEmail('');
    setSessionError('');
    queryClient.clear();
  }, []);

  const updateAuthUser = useCallback((nextUserOrUpdater) => {
    setUser((prev) => {
      if (typeof nextUserOrUpdater === 'function') {
        return nextUserOrUpdater(prev);
      }
      if (!nextUserOrUpdater) {
        return prev;
      }
      return prev ? { ...prev, ...nextUserOrUpdater } : nextUserOrUpdater;
    });
  }, []);

  const refreshCurrentUser = useCallback(async () => {
    try {
      const payload = await authService.getCurrentUser();
      const nextUser = payload?.data?.user ?? null;
      if (nextUser) {
        setUser(nextUser);
        setStatus('authenticated');
        if (nextUser.is_email_verified) {
          setPendingVerificationEmail('');
        }
        return nextUser;
      }
      clearSessionState();
      return null;
    } catch {
      clearSessionState();
      return null;
    }
  }, [clearSessionState]);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      authEpochRef.current += 1;
      if (lastLoginAtRef.current > 0 && Date.now() - lastLoginAtRef.current < 10000) {
        setSessionError(
          'Your browser did not persist cross-site session cookies. Allow third-party cookies for this site or deploy the frontend and API on the same site.',
        );
      }
      lastLoginAtRef.current = 0;
      setUser(null);
      setStatus('unauthenticated');
      queryClient.clear();
    });
    return () => setUnauthorizedHandler(null);
  }, []);

  useEffect(() => {
    if (skipInitialCheck) {
      return undefined;
    }
    let active = true;
    const checkEpoch = authEpochRef.current;
    (async () => {
      try {
        const payload = await authService.getCurrentUser();
        if (!active || authEpochRef.current !== checkEpoch) {
          return;
        }
        const nextUser = payload?.data?.user ?? null;
        if (nextUser) {
          setUser(nextUser);
          setStatus('authenticated');
        } else {
          setUser(null);
          setStatus('unauthenticated');
        }
      } catch {
        if (!active || authEpochRef.current !== checkEpoch) {
          return;
        }
        setUser(null);
        setStatus('unauthenticated');
      }
    })();

    return () => {
      active = false;
    };
  }, [skipInitialCheck]);

  const register = useCallback(async (formValues) => {
    const payload = await authService.register(formValues);
    const createdEmail = payload?.data?.user?.email || formValues.email;
    if (createdEmail) {
      setPendingVerificationEmail(String(createdEmail).trim().toLowerCase());
    }
    // User remains unauthenticated until email OTP verification succeeds.
    return payload;
  }, []);

  const verifyEmail = useCallback(async ({ email, otp }) => {
    const payload = await authService.verifyEmail({ email, otp });
    const verifiedUser = payload?.data?.user ?? null;
    if (verifiedUser) {
      authEpochRef.current += 1;
      lastLoginAtRef.current = Date.now();
      setSessionError('');
      setUser(verifiedUser);
      setStatus('authenticated');
      setPendingVerificationEmail('');
    }
    return payload;
  }, []);

  const resendOtp = useCallback(async ({ email }) => {
    return authService.resendOtp({ email });
  }, []);

  const login = useCallback(async ({ email, password, rememberMe = false }) => {
    try {
      const payload = await authService.login({ email, password, rememberMe });
      const authenticatedUser = payload?.data?.user ?? null;
      if (!authenticatedUser) {
        throw {
          status: 502,
          code: 'INVALID_AUTH_RESPONSE',
          message:
            'Authentication did not return a valid user session. Verify that /api/v1 routes to the Django backend.',
        };
      }
      authEpochRef.current += 1;
      lastLoginAtRef.current = Date.now();
      setSessionError('');
      setUser(authenticatedUser);
      setStatus('authenticated');
      setPendingVerificationEmail('');
      return payload;
    } catch (err) {
      if (err?.code === 'EMAIL_NOT_VERIFIED') {
        const unverifiedEmail = err?.errors?.email || email;
        if (unverifiedEmail) {
          setPendingVerificationEmail(String(unverifiedEmail).trim().toLowerCase());
        }
      }
      throw err;
    }
  }, []);

  const demoLogin = useCallback(async (options = {}) => {
    const isAdminDemo = options?.accountType === 'admin';
    try {
      const payload = isAdminDemo
        ? await authService.demoLogin({ accountType: 'admin' })
        : await authService.demoLogin();
      const authenticatedUser = payload?.data?.user ?? null;
      if (!authenticatedUser) {
        throw {
          status: 502,
          code: 'INVALID_AUTH_RESPONSE',
          message:
            'Demo authentication did not return a valid session user. Verify that /api/v1 routes to the Django backend.',
        };
      }
      authEpochRef.current += 1;
      lastLoginAtRef.current = Date.now();
      setSessionError('');
      setUser(authenticatedUser);
      setStatus('authenticated');
      setPendingVerificationEmail('');
      return payload;
    } catch (err) {
      const isNetworkUnreachable = err?.status === 0 || err?.status === undefined;
      if (isNetworkUnreachable && getDemoEnvConfig().allowOfflinePreview) {
        const previewUser = isAdminDemo ? DEMO_PREVIEW_ADMIN : DEMO_PREVIEW_USER;
        authEpochRef.current += 1;
        lastLoginAtRef.current = 0;
        setSessionError('');
        setUser(previewUser);
        setStatus('authenticated');
        setPendingVerificationEmail('');
        return {
          success: true,
          message: isAdminDemo
            ? 'Signed in to local preview demo admin session.'
            : 'Signed in to local preview demo session.',
          data: {
            user: previewUser,
            preview_mode: true,
            demo_account_type: isAdminDemo ? 'admin' : 'user',
          },
        };
      }
      throw err;
    }
  }, []);

  const logout = useCallback(async () => {
    authEpochRef.current += 1;
    lastLoginAtRef.current = 0;
    try {
      await authService.logout();
    } catch {
      // Clear local auth state even if the backend session was already expired or unreachable.
    } finally {
      setUser(null);
      setStatus('unauthenticated');
      setPendingVerificationEmail('');
      setSessionError('');
      queryClient.clear();
    }
  }, []);

  const requestPasswordReset = useCallback(async ({ email }) => {
    return authService.requestPasswordReset({ email });
  }, []);

  const confirmPasswordReset = useCallback(
    async ({ email, token, newPassword, confirmPassword }) => {
      const payload = await authService.confirmPasswordReset({
        email,
        token,
        newPassword,
        confirmPassword,
      });
      authEpochRef.current += 1;
      lastLoginAtRef.current = 0;
      setUser(null);
      setStatus('unauthenticated');
      setSessionError('');
      return payload;
    },
    [],
  );

  const value = useMemo(
    () => ({
      user,
      status,
      isLoading: status === 'loading',
      isAuthenticated: status === 'authenticated' && Boolean(user),
      isEmailVerified: Boolean(user?.is_email_verified),
      isSuspended: Boolean(
        user &&
          (user.is_active === false ||
            user.account_status === 'suspended' ||
            Boolean(user.suspended_at)),
      ),
      pendingVerificationEmail,
      setPendingVerificationEmail,
      sessionError,
      clearSessionError,
      refreshCurrentUser,
      updateAuthUser,
      clearLocalSession,
      register,
      verifyEmail,
      resendOtp,
      login,
      demoLogin,
      logout,
      requestPasswordReset,
      confirmPasswordReset,
    }),
    [
      user,
      status,
      pendingVerificationEmail,
      sessionError,
      clearSessionError,
      refreshCurrentUser,
      updateAuthUser,
      clearLocalSession,
      register,
      verifyEmail,
      resendOtp,
      login,
      demoLogin,
      logout,
      requestPasswordReset,
      confirmPasswordReset,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
