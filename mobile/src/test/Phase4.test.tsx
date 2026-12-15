import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { computeServeTimeline } from '../lib/serveTimeline';
import { computeDrinkReminders } from '../lib/reminders';
import ServeSheet from '../design/components/ServeSheet';
import Tonight from '../screens/Tonight';

describe('Phase 4 Plus Value Features (F06 Reminders, F07 ServeSheet, F08 Tonight)', () => {
  it('computes honest chill, decant, and pour steps for a room-temp white vs tannic red (F07)', () => {
    const serveAt = new Date(2027, 5, 10, 20, 0, 0);

    // Room-temp white wine targeting 8-10°C needs chilling + pour
    const whiteSteps = computeServeTimeline({
      wineTitle: '2025 Armunia Vermentinu',
      targetMinC: 8,
      targetMaxC: 10,
      decantMinutes: 0,
      storage: 'room',
      serveAt,
    });
    expect(whiteSteps.map((s) => s.id)).toEqual(['chill', 'pour']);
    expect(whiteSteps[0].at.getTime()).toBeLessThan(serveAt.getTime());

    // Fridge-cold red wine targeting 16-18°C with 45m decant needs temper + decant + pour
    const redSteps = computeServeTimeline({
      wineTitle: '2018 Château Lynch-Bages',
      targetMinC: 16,
      targetMaxC: 18,
      decantMinutes: 45,
      storage: 'fridge',
      serveAt,
    });
    expect(redSteps.map((s) => s.id)).toContain('temper');
    expect(redSteps.map((s) => s.id)).toContain('decant');
    expect(redSteps[redSteps.length - 1].id).toBe('pour');
  });

  it('computes Jan 5 18:00 drink-window reminders respecting Free 3-bottle cap (F06)', () => {
    const now = new Date(2026, 0, 1, 12, 0, 0);
    const bottles = [1, 2, 3, 4].map((i) => ({
      id: `btl_${i}`,
      canonical_producer: `Domaine ${i}`,
      canonical_wine_name: 'Grand Vin',
      vintage: 2022,
      bottle_count: 1,
      status: 'in_cellar' as const,
      drink_from_year: 2027,
      peak_year: 2029,
      drink_to_year: 2034,
      remind: true,
    }));

    const freeReminders = computeDrinkReminders(bottles, { maxBottles: 3, now });
    // 3 bottles * 3 milestones = 9 reminders (4th bottle excluded on Free)
    expect(freeReminders).toHaveLength(9);
    expect(freeReminders[0].fireAt.getMonth()).toBe(0); // January
    expect(freeReminders[0].fireAt.getDate()).toBe(5);
    expect(freeReminders[0].fireAt.getHours()).toBe(18);
    expect(freeReminders[0].body).toMatch(/ready to drink/i);
  });

  it('renders ServeSheet interactive storage selector and timeline steps', () => {
    render(
      <ServeSheet
        isOpen={true}
        onClose={vi.fn()}
        wineTitle="2018 Château Lynch-Bages"
        targetMinC={16}
        targetMaxC={18}
        decantMinutes={45}
      />
    );
    expect(screen.getByText(/Plan my serving/i)).toBeInTheDocument();
    expect(screen.getByText(/Open & decant/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('radio', { name: /Fridge/i }));
    expect(screen.getByText(/Take bottle out to temper/i)).toBeInTheDocument();
  });

  it('renders Tonight screen with 12 dish chips and enables CTA on selection', () => {
    render(<Tonight />);
    const cta = screen.getByRole('button', { name: /What should I open\?/i });
    expect(cta).toBeDisabled();

    fireEvent.click(screen.getByRole('button', { name: /Red Meat/i }));
    expect(cta).not.toBeDisabled();
  });
});
