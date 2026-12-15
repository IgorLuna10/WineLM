import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import QuotaPill from '../billing/QuotaPill';
import UpgradeSheet from '../billing/UpgradeSheet';
import Paywall from '../billing/Paywall';

describe('Phase 2 Billing UI (QuotaPill, UpgradeSheet, Paywall)', () => {
  it('renders Guest, Free, and Plus QuotaPill states accurately', () => {
    const onTap = vi.fn();
    const { rerender } = render(<QuotaPill plan="guest" used={1} limit={3} remaining={2} onTap={onTap} />);
    expect(screen.getByText(/2 free scans left\. Sign in for 10 every month\./i)).toBeInTheDocument();

    rerender(<QuotaPill plan="free" used={3} limit={10} remaining={7} onTap={onTap} />);
    expect(screen.getByText(/7 of 10 scans left/i)).toBeInTheDocument();

    rerender(<QuotaPill plan="plus" onTap={onTap} />);
    expect(screen.getByText(/WineLM Plus/i)).toBeInTheDocument();
  });

  it('renders UpgradeSheet with reset date and upgrade CTA', () => {
    const onClose = vi.fn();
    const onUpgrade = vi.fn();
    render(
      <UpgradeSheet
        info={{
          source: 'quota_scan',
          title: "You've used your 10 free scans",
          body: 'Plus lets you scan freely.',
          resetsAt: '2027-01-01T00:00:00Z',
        }}
        onClose={onClose}
        onUpgrade={onUpgrade}
      />
    );
    expect(screen.getByText(/You've used your 10 free scans/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Try Plus free for 7 days/i }));
    expect(onUpgrade).toHaveBeenCalledWith('quota_scan');
  });

  it('renders compliant Paywall with immediate close button, Restore, Terms, Privacy, and trial CTA', async () => {
    const onClose = vi.fn();
    render(
      <Paywall
        isOpen={true}
        source="quota_scan"
        isPlus={false}
        isSignedIn={true}
        onRequireSignIn={vi.fn().mockResolvedValue(true)}
        onSynced={vi.fn().mockResolvedValue(undefined)}
        onClose={onClose}
      />
    );

    // Close button immediately visible (no dark patterns)
    expect(screen.getByRole('button', { name: /Close paywall/i })).toBeInTheDocument();
    expect(screen.getByText(/Know every bottle\. Drink it at its best\./i)).toBeInTheDocument();

    // Annual selected by default with trial CTA
    await waitFor(() =>
      expect(screen.getByRole('button', { name: /Start free trial/i })).toBeInTheDocument()
    );

    // Mandatory App Store 3.1.2 footer links
    expect(screen.getByRole('button', { name: /Restore purchases/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Terms/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Privacy/i })).toBeInTheDocument();

    // Switching to Monthly changes CTA from "Start free trial" to "Continue"
    fireEvent.click(screen.getByRole('radio', { name: /Monthly/i }));
    expect(screen.getByRole('button', { name: /^Continue$/i })).toBeInTheDocument();
  });
});
