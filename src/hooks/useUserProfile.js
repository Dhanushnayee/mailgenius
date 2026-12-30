import { useContext } from 'react';
import { UserProfileContext } from '@/context/contexts';

export function useUserProfile() {
  const ctx = useContext(UserProfileContext);
  if (!ctx) {
    throw new Error('useUserProfile must be used inside UserProfileProvider');
  }
  return ctx;
}

export function useOptionalUserProfile() {
  return useContext(UserProfileContext);
}
