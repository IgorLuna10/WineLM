import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import Onboarding from '../screens/Onboarding';
import AuthSheet from '../auth/AuthSheet';

describe('Phase 1 Onboarding consent_v2 (18+ & Google Gemini AI disclosure)', () => {
  it('requires both legal drinking age and Gemini AI consent before enabling continue', async () => {
    const onDone = vi.fn();
    render(<Onboarding onDone={onDone} />);

    const btn = screen.getByRole('button', { name: /Agree & continue/i });
    expect(btn).toBeDisabled();

    // Discloses Google Gemini explicitly per Apple Guideline 5.1.2(i)
    expect(screen.getAllByText(/Google Gemini/i).length).toBeGreaterThan(0);

    const ageBox = screen.getByLabelText(/legal drinking age/i);
    const aiBox = screen.getByLabelText(/send my label photos to Google Gemini/i);

    fireEvent.click(ageBox);
    expect(btn).toBeDisabled();

    fireEvent.click(aiBox);
    expect(btn).not.toBeDisabled();

    fireEvent.click(btn);
    await waitFor(() => expect(onDone).toHaveBeenCalledTimes(1));
  });
});

describe('Phase 1 AuthSheet (Sign in with Apple + Email OTP)', () => {
  it('walks through email OTP flow and submits 6-digit code', async () => {
    const onClose = vi.fn();
    const onAppleSignIn = vi.fn().mockResolvedValue(undefined);
    const onSendOtp = vi.fn().mockResolvedValue(undefined);
    const onVerifyOtp = vi.fn().mockResolvedValue(undefined);

    render(
      <AuthSheet
        isOpen={true}
        onClose={onClose}
        onAppleSignIn={onAppleSignIn}
        onSendOtp={onSendOtp}
        onVerifyOtp={onVerifyOtp}
      />
    );

    expect(screen.getByRole('button', { name: /Continue with Apple/i })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Continue with email/i }));

    fireEvent.change(screen.getByPlaceholderText(/you@example\.com/i), {
      target: { value: 'sommelier@winelm.app' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Send code/i }));

    await waitFor(() => expect(onSendOtp).toHaveBeenCalledWith('sommelier@winelm.app'));

    const codeInput = await screen.findByLabelText(/6-digit verification code/i);
    fireEvent.change(codeInput, { target: { value: '123456' } });
    fireEvent.click(screen.getByRole('button', { name: /Verify & sign in/i }));

    await waitFor(() =>
      expect(onVerifyOtp).toHaveBeenCalledWith('sommelier@winelm.app', '123456')
    );
    expect(onClose).toHaveBeenCalled();
  });
});
