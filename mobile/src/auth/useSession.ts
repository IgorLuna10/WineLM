import { useContext } from 'react';
import { AuthContext, type AuthContextValue } from './AuthProvider';

const FALLBACK_AUTH: AuthContextValue = {
  isConfigured: false,
  loading: false,
  session: null,
  me: null,
  isSignedIn: false,
  signInWithApple: async () => {},
  sendEmailOtp: async () => {},
  verifyEmailOtp: async () => {},
  signOut: async () => {},
  deleteAccount: async () => {},
  downloadExport: async () => ({}),
  refreshMe: async () => {},
  openAuthSheet: () => {},
  requireAuth: async () => false,
};

export function useSession(): AuthContextValue {
  return useContext(AuthContext) ?? FALLBACK_AUTH;
}
