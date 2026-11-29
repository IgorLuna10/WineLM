import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import Scan from '../screens/Scan';

describe('Scan Screen Component', () => {
  it('renders header, title, front hero slot, back row, and disabled button', () => {
    render(
      <MemoryRouter>
        <Scan />
      </MemoryRouter>
    );

    // Header Wordmark
    expect(screen.getByText('WineLM')).toBeInTheDocument();

    // Page Heading & Subtitle
    expect(screen.getByRole('heading', { name: /Scan a bottle/i })).toBeInTheDocument();
    expect(
      screen.getByText(/Photograph the front label. Add the back for a more accurate result./i)
    ).toBeInTheDocument();

    // Front slot
    expect(screen.getByRole('button', { name: /Add front label photo/i })).toBeInTheDocument();
    expect(screen.getByText('Front label')).toBeInTheDocument();
    expect(screen.getByText(/Tap to take or choose a photo/i)).toBeInTheDocument();

    // Back slot row
    expect(screen.getByRole('button', { name: /Add back label photo/i })).toBeInTheDocument();
    expect(screen.getByText('Back label')).toBeInTheDocument();
    expect(screen.getByText(/Optional · improves accuracy/i)).toBeInTheDocument();

    // Submit button disabled by default
    const submitBtn = screen.getByRole('button', { name: /Identify this wine/i });
    expect(submitBtn).toBeInTheDocument();
    expect(submitBtn).toBeDisabled();

    // Privacy footer
    expect(screen.getByText(/Your photo is only used to read the label./i)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Privacy policy/i })).toBeInTheDocument();
  });
});
