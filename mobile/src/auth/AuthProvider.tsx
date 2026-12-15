import {
  createContext,
  useCallback,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import type { Session } from '@supabase/supabase-js';
import {
  claimGuestData,
  deleteMyAccount,
  exportMyData,
  getMe,
  linkAppleAuthCode,
  patchMe,
  type MeResponse,
} from '../api/client';
import { performAppleSignIn } from './appleSignIn';
import {
  clearSupabaseSession,
  getSupabaseClient,
  isSupabaseConfigured,
} from './supabase';
import AuthSheet from './AuthSheet';

export interface AuthContextValue {
  isConfigured: boolean;
  loading: boolean;
  session: Session | null;
  me: MeResponse | null;
  isSignedIn: boolean;
  signInWithApple: () => Promise<void>;
  sendEmailOtp: (email: string) => Promise<void>;
  verifyEmailOtp: (email: string, code: string) => Promise<void>;
  signOut: () => Promise<void>;
  deleteAccount: () => Promise<void>;
  downloadExport: () => Promise<Record<string, unknown>>;
  refreshMe: () => Promise<void>;
  openAuthSheet: (reason?: string) => void;
  requireAuth: (reason?: string) => Promise<boolean>;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const isConfigured = isSupabaseConfigured();
  const [loading, setLoading] = useState(isConfigured);
  const [session, setSession] = useState<Session | null>(null);
  const [me, setMe] = useState<MeResponse | null>(null);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [sheetReason, setSheetReason] = useState<string | undefined>(undefined);
  const claimedUserRef = useRef<string | null>(null);
  const pendingAuthResolver = useRef<((authed: boolean) => void) | null>(null);

  const refreshMe = useCallback(async () => {
    try {
      const data = await getMe();
      setMe(data);
    } catch {
      // Offline or unreached — keep existing cached state
    }
  }, []);

  const syncAfterSignIn = useCallback(
    async (userId: string) => {
      if (claimedUserRef.current !== userId) {
        claimedUserRef.current = userId;
        try {
          await claimGuestData();
        } catch {
          // 409 device_already_claimed or offline: safe to ignore silently
        }
      }
      await refreshMe();
      if (pendingAuthResolver.current) {
        pendingAuthResolver.current(true);
        pendingAuthResolver.current = null;
      }
      setSheetOpen(false);
    },
    [refreshMe]
  );

  useEffect(() => {
    const supabase = getSupabaseClient();
    if (!supabase) {
      setLoading(false);
      return;
    }

    let alive = true;
    supabase.auth.getSession().then(({ data }) => {
      if (!alive) return;
      setSession(data.session ?? null);
      setLoading(false);
      if (data.session?.user?.id) {
        void syncAfterSignIn(data.session.user.id);
      }
    });

    const { data: sub } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      if (!alive) return;
      setSession(nextSession ?? null);
      if (nextSession?.user?.id) {
        void syncAfterSignIn(nextSession.user.id);
      } else {
        setMe(null);
      }
    });

    return () => {
      alive = false;
      sub.subscription.unsubscribe();
    };
  }, [syncAfterSignIn]);

  const signInWithApple = useCallback(async () => {
    const res = await performAppleSignIn();
    if (res.displayName) {
      try {
        await patchMe({ display_name: res.displayName });
      } catch {
        // Non-blocking profile update
      }
    }
    if (res.authorizationCode) {
      try {
        await linkAppleAuthCode(res.authorizationCode);
      } catch {
        // Non-blocking refresh-token link
      }
    }
  }, []);

  const sendEmailOtp = useCallback(async (email: string) => {
    const supabase = getSupabaseClient();
    if (!supabase) {
      throw new Error('Accounts are not configured yet on this build.');
    }
    const clean = email.trim().toLowerCase();
    const { error } = await supabase.auth.signInWithOtp({
      email: clean,
      options: { shouldCreateUser: true },
    });
    if (error) {
      throw new Error(error.message || 'Could not send verification code.');
    }
  }, []);

  const verifyEmailOtp = useCallback(async (email: string, code: string) => {
    const supabase = getSupabaseClient();
    if (!supabase) {
      throw new Error('Accounts are not configured yet on this build.');
    }
    const cleanEmail = email.trim().toLowerCase();
    const cleanToken = code.replace(/\s+/g, '');
    const { error } = await supabase.auth.verifyOtp({
      email: cleanEmail,
      token: cleanToken,
      type: 'email',
    });
    if (error) {
      throw new Error(error.message || 'Invalid or expired verification code.');
    }
  }, []);

  const signOut = useCallback(async () => {
    claimedUserRef.current = null;
    await clearSupabaseSession();
    setSession(null);
    setMe(null);
  }, []);

  const deleteAccount = useCallback(async () => {
    await deleteMyAccount();
    claimedUserRef.current = null;
    await clearSupabaseSession();
    setSession(null);
    setMe(null);
  }, []);

  const downloadExport = useCallback(async () => {
    return await exportMyData();
  }, []);

  const openAuthSheet = useCallback((reason?: string) => {
    setSheetReason(reason);
    setSheetOpen(true);
  }, []);

  const requireAuth = useCallback(
    (reason?: string): Promise<boolean> => {
      if (session?.user) return Promise.resolve(true);
      setSheetReason(reason);
      setSheetOpen(true);
      return new Promise((resolve) => {
        pendingAuthResolver.current = resolve;
      });
    },
    [session]
  );

  const handleCloseSheet = useCallback(() => {
    setSheetOpen(false);
    if (pendingAuthResolver.current) {
      pendingAuthResolver.current(false);
      pendingAuthResolver.current = null;
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{
        isConfigured,
        loading,
        session,
        me,
        isSignedIn: Boolean(session?.user),
        signInWithApple,
        sendEmailOtp,
        verifyEmailOtp,
        signOut,
        deleteAccount,
        downloadExport,
        refreshMe,
        openAuthSheet,
        requireAuth,
      }}
    >
      {children}
      <AuthSheet
        isOpen={sheetOpen}
        reason={sheetReason}
        onClose={handleCloseSheet}
        onAppleSignIn={signInWithApple}
        onSendOtp={sendEmailOtp}
        onVerifyOtp={verifyEmailOtp}
      />
    </AuthContext.Provider>
  );
}
