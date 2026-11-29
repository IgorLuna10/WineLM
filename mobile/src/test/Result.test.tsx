import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import Result from '../screens/Result';
import explainFixture from './fixtures/explain_response.json';

describe('Result Screen Component', () => {
  it('renders wine fact sheet from pipeline payload', () => {
    render(
      <MemoryRouter initialEntries={[{ pathname: '/result', state: { result: explainFixture } }]}>
        <Result />
      </MemoryRouter>
    );

    // Headline
    expect(
      screen.getByRole('heading', { name: /2018 Château Lynch-Bages/i })
    ).toBeInTheDocument();

    // Appellation and vintage
    expect(screen.getByText(/Vintage 2018/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Pauillac/i)[0]).toBeInTheDocument();

    // Serving Guide
    expect(screen.getByText(/Serving & Drinking Guide/i)).toBeInTheDocument();
    expect(screen.getByText(/16–18°C/i)).toBeInTheDocument();

    // Glassware label and value are both present and separated
    expect(screen.getByText('Glassware')).toBeInTheDocument();
    expect(screen.getByText('Bordeaux glass')).toBeInTheDocument();

    // Grapes
    expect(screen.getByText('Cabernet Sauvignon')).toBeInTheDocument();
    expect(screen.getByText('Merlot')).toBeInTheDocument();

    // Structure profile
    expect(screen.getByText('Acidity')).toBeInTheDocument();
    expect(screen.getByText('Tannins')).toBeInTheDocument();
    expect(screen.getByText('Body')).toBeInTheDocument();
  });

  it('renders long glassware descriptions cleanly without hiding the Glassware label', () => {
    const longGlassPayload = {
      ...explainFixture,
      drinking_guide: {
        ...explainFixture.drinking_guide,
        glass_type:
          'Tulip-shaped glass or white wine glass (preferable over flat coupe) to preserve effervescence and bouquet',
      },
    };

    render(
      <MemoryRouter initialEntries={[{ pathname: '/result', state: { result: longGlassPayload } }]}>
        <Result />
      </MemoryRouter>
    );

    const glasswareLabel = screen.getByText('Glassware');
    expect(glasswareLabel).toBeInTheDocument();
    expect(
      screen.getByText(/Tulip-shaped glass/i)
    ).toBeInTheDocument();
  });

  it('renders friendly fallback for unidentified wine', () => {
    const unidentifiedPayload = {
      summary: {
        headline: 'Unidentified Wine',
        tier: 'unidentified',
        tier_explanation: 'Label illegible',
      },
      capture_advice: {
        needs_second_photo: true,
        user_prompt_message: 'Please take a clearer shot in better lighting.',
      },
      drinking_guide: null,
      tasting_notes: null,
      food_pairings: null,
      uncertainties: ['Producer unreadable'],
    };

    render(
      <MemoryRouter initialEntries={[{ pathname: '/result', state: { result: unidentifiedPayload } }]}>
        <Result />
      </MemoryRouter>
    );

    expect(screen.getByText(/Bottle not recognized/i)).toBeInTheDocument();
    expect(
      screen.getByText(/Please take a clearer shot in better lighting/i)
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: /Take another photo/i })
    ).toBeInTheDocument();
  });
});
