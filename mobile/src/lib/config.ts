export const PRIVACY_URL: string =
  import.meta.env.VITE_PRIVACY_URL ?? 'https://winelm-api.onrender.com/privacy';

export const TERMS_URL: string =
  import.meta.env.VITE_TERMS_URL ?? 'https://winelm-api.onrender.com/support';

export const SUPABASE_URL: string =
  (import.meta.env.VITE_SUPABASE_URL ?? '').trim();

export const SUPABASE_ANON_KEY: string =
  (import.meta.env.VITE_SUPABASE_ANON_KEY ?? '').trim();

export const REVENUECAT_IOS_KEY: string =
  (import.meta.env.VITE_REVENUECAT_IOS_KEY ?? '').trim();
