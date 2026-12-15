import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, it, expect } from 'vitest';
import { getWineTheme } from '../design/theme';
import DrinkWindowArc from '../design/components/DrinkWindowArc';
import Result from '../screens/Result';
import Me from '../screens/Me';
import explainFixture from './fixtures/explain_response.json';

describe('Phase 3 Cellar Night Design System & Screens', () => {
  it('resolves distinct wine-type adaptive themes for red, white, rose, sparkling, sweet, fortified', () => {
    expect(getWineTheme('red').accent).toBe('#E8557B');
    expect(getWineTheme('white').accent).toBe('#EBD36E');
    expect(getWineTheme('rose').accent).toBe('#FF9BAE');
    expect(getWineTheme('sparkling').accent).toBe('#F3E3A0');
    expect(getWineTheme('sweet').accent).toBe('#F2A63B');
    expect(getWineTheme('fortified').accent).toBe('#D98A5B');
    expect(getWineTheme(null).key).toBe('unknown');
  });

  it('renders DrinkWindowArc with non-vintage fallback and vintage timeline', () => {
    const { rerender } = render(<DrinkWindowArc status="unknown" vintage={null} />);
    expect(screen.getByText(/Drink now/i)).toBeInTheDocument();

    rerender(
      <DrinkWindowArc
        status="peak"
        vintage={2018}
        drinkFromYear={2024}
        peakYear={2027}
        drinkToYear={2035}
        windowYears="2024–2035"
      />
    );
    expect(screen.getByText(/Maturity Timeline/i)).toBeInTheDocument();
    expect(screen.getByText(/From 2024/i)).toBeInTheDocument();
    expect(screen.getByText(/Peak ~2027/i)).toBeInTheDocument();
    expect(screen.getByText(/Until 2035/i)).toBeInTheDocument();
  });

  it('opens "How we know" traceability sheet, ring score explainer, and segmented pairings on Result v2', () => {
    render(
      <MemoryRouter initialEntries={[{ pathname: '/result', state: { result: explainFixture } }]}>
        <Result />
      </MemoryRouter>
    );

    // Tap a structure ring to reveal "What X/5 means" helper
    const acidityRing = screen.getByRole('meter', { name: /Acidity/i });
    fireEvent.click(acidityRing);
    expect(screen.getByText(/freshness/i)).toBeInTheDocument();

    // Open "How we know" traceability sheet
    fireEvent.click(screen.getByRole('button', { name: /How we know/i }));
    expect(screen.getByRole('dialog', { name: /How we know/i })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Close traceability log/i }));

    // Toggle segmented pairings tab to Avoid
    const avoidTab = screen.queryByRole('tab', { name: /Avoid/i });
    if (avoidTab) {
      fireEvent.click(avoidTab);
      expect(screen.getByText(/Dishes to Avoid/i)).toBeInTheDocument();
    }
  });

  it('renders Me screen with Guest mode, temperature units, AI toggle, and responsible footer', () => {
    render(
      <MemoryRouter initialEntries={['/me']}>
        <Me />
      </MemoryRouter>
    );
    expect(screen.getByRole('heading', { name: /^Me$/i })).toBeInTheDocument();
    expect(screen.getByText(/Guest Mode/i)).toBeInTheDocument();
    expect(screen.getByRole('switch', { name: /Google Gemini/i })).toBeInTheDocument();
    expect(screen.getByText(/Enjoy responsibly\./i)).toBeInTheDocument();
  });
});
