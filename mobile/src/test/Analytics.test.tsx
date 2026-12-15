import { describe, expect, it, vi, beforeEach } from 'vitest';
import {
  getAnonymousInstallId,
  sanitizeAnalyticsPayload,
  trackEvent,
} from '../lib/analytics';

describe('Phase 5 Analytics (TelemetryDeck privacy-first wrapper)', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it('creates and persists a stable anonymous install ID', () => {
    const id1 = getAnonymousInstallId();
    const id2 = getAnonymousInstallId();
    expect(id1).toBeTruthy();
    expect(id1).toBe(id2);
  });

  it('strips blocked PII keys from event payloads', () => {
    const clean = sanitizeAnalyticsPayload({
      tier: 'identified_wine',
      photos: 2,
      email: 'secret@example.com',
      user_id: 'uid-123',
      token: 'jwt-abc',
      display_name: 'Igor',
    });
    expect(clean).toEqual({ tier: 'identified_wine', photos: '2' });
  });

  it('no-ops cleanly when TelemetryDeck App ID is unset', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch');
    const sent = await trackEvent('app_open', {}, '');
    expect(sent).toBe(false);
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it('posts anonymous signal when App ID is configured', async () => {
    const fetchSpy = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(new Response(null, { status: 200 }));

    const sent = await trackEvent(
      'scan_success',
      { tier: 'identified_wine', email: 'drop@me.com' },
      'TD-APP-123',
    );
    expect(sent).toBe(true);
    expect(fetchSpy).toHaveBeenCalledTimes(1);

    const [, init] = fetchSpy.mock.calls[0];
    const parsed = JSON.parse(String(init?.body));
    expect(parsed[0].appID).toBe('TD-APP-123');
    expect(parsed[0].type).toBe('scan_success');
    expect(parsed[0].payload).toEqual({ tier: 'identified_wine' });
    expect(parsed[0].clientUser).toBe(getAnonymousInstallId());
  });
});
